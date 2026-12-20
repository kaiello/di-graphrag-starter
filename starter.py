"""Build corpus-free images once, initialize a dedicated Compose project, run a worker."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

from di_text import canonical
from portable.pack import config, read, require
from retrieval.assets import FILES, asset

BASE = Path(__file__).resolve().parent
CONTEXT = """Containerfile.starter requirements.txt di_text.py
retrieval/requirements.txt retrieval/__init__.py retrieval/nlq.py retrieval/rank.py
retrieval/assets.py retrieval/encoder.py portable/__init__.py portable/pack.py
portable/model.py portable/pipeline.py portable/load.py portable/query.py portable/schema.sql""".split()
SERVICES = ["db", "pipeline", "loader", "reader", "limited", "outsider"]
MODELS = ["model.onnx", "tokenizer.json"]


def pod(*args, capture=True, env=None):
    run = subprocess.run(["podman", *args], cwd=BASE, check=True, env=env, text=True,
                         stdout=subprocess.PIPE if capture else None)
    return run.stdout.strip() if capture else None


def models(*, download=False):
    """Verify only the two public E5 files, including on cache hits."""
    for name in MODELS:
        asset(name, BASE / ".models", download=download)
    return {name: FILES[name][1] for name in MODELS}


def image_name(target):
    # Source builds and privately loaded images may share an engine.
    tag = os.environ.get("DI_STARTER_TAG", "1.4")
    require(re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", tag), "invalid DI_STARTER_TAG")
    return f"localhost/di-{target}:{tag}"


def build():
    models(download=True)
    (BASE / "out").mkdir(exist_ok=True)
    with TemporaryDirectory(dir=BASE / "out") as root:
        # Podman sees this directory only. No broad repo context, ignore-list
        # exception, build mount or earlier layer can introduce a pack.
        for name in CONTEXT:
            target = Path(root) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(read(BASE / name))
        require(sorted(p.relative_to(root).as_posix() for p in Path(root).rglob("*")
                       if p.is_file()) == sorted(CONTEXT), "unexpected build input")
        for target in ("pipeline", "query"):
            pod("build", "--layers", "--target", target, "-f", str(Path(root) / CONTEXT[0]),
                "-t", image_name(target), root, capture=False)
    return image_set()


def images():
    """Report the local tags, image IDs and local manifest digests separately."""
    result = {}
    for target in ("pipeline", "query"):
        tag = image_name(target)
        info, = json.loads(pod("image", "inspect", tag))
        image_id = info["Id"].removeprefix("sha256:")
        require(tag in info["RepoTags"] and re.fullmatch("[0-9a-f]{64}", image_id),
                "unexpected local image")
        platform = info["Os"] + "/" + info["Architecture"]
        require(platform == "linux/amd64", "expected linux/amd64 images")
        result[target] = {"tag": tag, "id": image_id, "platform": platform,
                          "digest": info["Digest"]}
    require(result["pipeline"]["id"] != result["query"]["id"], "expected two images")
    return result


def image_set():
    return {target: info["id"] for target, info in images().items()}


def project(name):
    require(re.fullmatch("[a-z][a-z0-9]{1,28}", name), "invalid project")
    return BASE / "out" / ("di14" + name)


def initialize(name, folder):
    root = project(name)
    source = Path(folder)
    cfg = config(source)
    require({p.name for p in (source / "sources").iterdir()} == cfg["files"].keys(), "inventory")
    require(not pod("volume", "ls", "-q", "--filter", "name=^" + root.name + "_")
            and not pod("ps", "-aq", "--filter", "name=^" + root.name + "_"),
            "project already exists")
    models()
    ids = image_set()
    root.mkdir(parents=True, exist_ok=False)
    (root / "work").mkdir()
    pack = root / "pack"
    (pack / "sources").mkdir(parents=True)
    # Materialize exactly one declared pack, never its parent or sibling packs.
    for path in ["manifest.json", "mapping.json", "grants.json",
                 *("sources/" + k for k in cfg["files"])]:
        (pack / path).write_bytes(read(source / path))
    env = dict(os.environ, DI_ROOT="./out/" + root.name, DI_PIPELINE=ids["pipeline"],
               DI_QUERY=ids["query"])
    pod("compose", "-p", root.name, "-f", "compose.starter.yaml", "up", "-d",
        env=env)
    rows = pod("ps", "--no-trunc", "--filter", "label=com.docker.compose.project=" + root.name,
               "--format", '{{.Label "com.docker.compose.service"}} {{.ID}}')
    containers = dict(row.split() for row in rows.splitlines())
    require(containers.keys() == set(SERVICES), "service unavailable")
    wait_ready(containers["db"])
    (root / "services.json").write_bytes(canonical(containers))
    return {"project": name, "images": ids}


def wait_ready(db):
    for _ in range(60):
        if not subprocess.run(["podman", "exec", db, "pg_isready", "-U", "postgres"],
                              stdout=subprocess.DEVNULL).returncode:
            break
        time.sleep(1)
    else:
        raise RuntimeError("database startup failed")


def service_ids(name):
    return json.loads(read(project(name) / "services.json"))


def lifecycle(name, command):
    ids = service_ids(name)
    require(ids.keys() == set(SERVICES) and all(re.fullmatch("[a-f0-9]{64}", cid)
                                                for cid in ids.values()), "invalid services")
    for item in json.loads(pod("inspect", *ids.values())):
        labels = item["Config"]["Labels"]
        require(labels["com.docker.compose.project"] == project(name).name and
                item["Id"] == ids[labels["com.docker.compose.service"]], "wrong project")
    pod(command, *ids.values())
    if command == "start":
        wait_ready(ids["db"])
    return {"project": name, "command": command}


def worker(name, args, *, reader="reader", code=0, services=None):
    service = {"ingest": "pipeline", "graph": "pipeline", "embed": "pipeline",
               "load": "loader", "promote": "loader", "status": "loader",
               "ask": reader, "search": reader, "source": reader}[args[0]]
    module = "portable.pipeline" if service in ("loader", "pipeline") else "portable.query"
    cid = (services or service_ids(name))[service]
    require(re.fullmatch("[a-f0-9]{64}", cid), "invalid container")
    run = subprocess.run(["podman", "exec", cid, "python", "-B", "-m", module, *args],
                         text=True, stdout=subprocess.PIPE)
    if run.returncode not in (code if isinstance(code, tuple) else (code,)):
        raise RuntimeError(f"{args[0]} exit {run.returncode} " + run.stdout[:150])
    return json.loads(run.stdout)


def main(args):
    match args:
        case ["models"]:
            return models(download=True)
        case ["images"]:
            return images()
        case ["build"]:
            return build()
        case [name, "init", folder]:
            return initialize(name, folder)
        case [name, ("start" | "stop") as command]:
            return lifecycle(name, command)
        case [name, "replay", rel, generation]:
            for stage in ("ingest", "embed", "graph", "load", "promote"):
                extra = ["--generation", generation] if stage in ("load", "promote") else []
                result = worker(name, [stage, rel, *extra])
            return {"state": result["state"], "seal": result["seal"]}
        case [name, action, *rest]:
            return worker(name, [action, *rest])
        case _:
            raise SystemExit("Use models, images, build or PROJECT {init PACK,replay RELEASE GENERATION,ask QUESTION,...}")


if __name__ == "__main__":
    try:
        print(json.dumps(main(sys.argv[1:]), indent=2))
    except (ValueError, KeyError, OSError, RuntimeError, subprocess.CalledProcessError) as exc:
        raise SystemExit(str(exc)) from None
