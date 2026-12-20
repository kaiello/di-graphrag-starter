"""Local operator CLI. Database access and ranking remain in isolated containers."""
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


def setup():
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
    for name in ("ingest", "project", "index"):
        run(name)
    run("ingest", "python", "-m", "retrieval", "initialize")


def query(*args):
    return run("query", *args, capture=True)


def main(args):
    if Path.cwd() != Path(__file__).resolve().parent:
        raise SystemExit("Run inside the repository root")
    match args:
        case ["setup"]:
            setup()
        case ["check"]:
            run("ingest", "python", "acceptance.py")
        case ["publish", edition, generation]:
            run("ingest", "python", "-m", "retrieval", "publish", edition, generation)
        case ["search" | "source", *_]:
            print(json.dumps(query(*args), indent=2))
        case ["ask", expected]:
            import answer
            print(json.dumps(answer.ask(query, answer.runtime, expected), indent=2))
        case ["gate"] | ["app-gate"]:
            import answer
            answer.gate(query, application=args[0] == "app-gate")
        case _:
            raise SystemExit("Use setup, check, publish, search, source, ask, app-gate or gate. See README.md.")


if __name__ == "__main__":
    main(sys.argv[1:])
