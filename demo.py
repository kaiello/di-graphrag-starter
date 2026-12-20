"""Local operator CLI. Database access and ranking remain in isolated containers."""
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
import subprocess
import sys
import time

from retrieval.assets import asset

COMPOSE = ["podman", "compose", "-p", "di_retrieval_v1", "-f", "compose.retrieval.yaml"]


def run(service, *args, capture=False):
    result = subprocess.run([*COMPOSE, "run", "--rm", "-T", service, *args], check=True,
                            stdout=subprocess.PIPE if capture else None)
    if capture:
        return json.loads(result.stdout)


def setup(*, reuse=False):
    if not reuse:
        for name in ("model.onnx", "tokenizer.json"):
            asset(name, download=True)
    subprocess.run(["podman", "build", "-f", "Containerfile.retrieval",
                    "-t", "localhost/di-retrieval:v1", "."], check=True)
    subprocess.run([*COMPOSE, "up", "-d", "db"], check=True)
    for _ in range(20):
        check = subprocess.run([*COMPOSE, "exec", "-T", "db", "pg_isready", "-U", "postgres"],
                               capture_output=True)
        if check.returncode == 0:
            break
        time.sleep(1)
    else:
        raise SystemExit("Project database did not become ready")
    run("ingest")
    run("project")
    if reuse:
        run("index", "python", "-m", "retrieval", "reuse")
    else:
        run("index")
    run("ingest", "python", "-m", "retrieval", "initialize")


def web():
    from retrieval.web import PUBLIC_PORT
    existing = subprocess.run(["podman", "ps", "-aq",
                               "--filter", "label=com.docker.compose.project=di_retrieval_v1",
                               "--filter", "label=com.docker.compose.service=web"],
                              check=True, stdout=subprocess.PIPE)
    refresh = ["--force-recreate"] if existing.stdout.strip() else []
    subprocess.run([*COMPOSE, "up", "-d", *refresh, "web"], check=True)
    for _ in range(12):
        conn = HTTPConnection("127.0.0.1", PUBLIC_PORT, timeout=1)
        try:
            conn.request("GET", "/")
            if conn.getresponse().status == 200:
                print(f"Open http://127.0.0.1:{PUBLIC_PORT}/")
                return
        except (OSError, HTTPException):
            pass
        finally:
            conn.close()
        time.sleep(0.5)
    raise SystemExit("Local page unavailable. Check the web service and port 8765.")


def query(*args):
    return run("query", *args, capture=True)


def main(args):
    if Path.cwd() != Path(__file__).resolve().parent:
        raise SystemExit("Run inside the repository root")
    match args:
        case ["setup"]:
            setup()
        case ["setup", "--reuse"]:
            setup(reuse=True)
        case ["web"]:
            web()
        case ["check-app"]:
            from app_acceptance import check_published
            check_published()
            run("ingest", "python", "app_acceptance.py")
        case ["check"]:
            run("ingest", "python", "acceptance.py")
        case ["publish", edition, generation]:
            run("ingest", "python", "-m", "retrieval", "publish", edition, generation)
        case ["eval-nlq"]:
            run("ingest", "python", "nlq_eval.py")
        case ["nlq" | "search" | "source", *_]:
            print(json.dumps(query(*args), indent=2))
        case ["ask", expected]:
            import answer
            print(json.dumps(answer.ask(query, answer.runtime, expected), indent=2))
        case ["gate"] | ["app-gate"]:
            import answer
            answer.gate(query, application=args[0] == "app-gate")
        case _:
            raise SystemExit("Use setup [--reuse], web, check-app, check, publish, nlq, eval-nlq, search, source, ask, app-gate or gate. See README.md.")


if __name__ == "__main__":
    main(sys.argv[1:])
