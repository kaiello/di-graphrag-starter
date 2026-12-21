"""Build corpus-free images once, initialize a dedicated Compose project, run a worker."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from uuid import uuid4

from di_text import canonical, digest
from portable.pack import config, generation as parse_generation, original, read, require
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


def plain(path):
    require(not path.is_symlink() and not path.is_junction(), "linked staging path")
    return path


def output():
    out = plain(BASE / "out")
    out.mkdir(mode=0o700, exist_ok=True)
    return out


def readable_copy(path, data):
    # Only new copies under a private project/build directory. Host originals,
    # shared cache and owner-only work files retain their original mode.
    with path.open("xb") as fp:
        fp.write(data)
        if os.name == "posix":
            os.fchmod(fp.fileno(), 0o644)


def models(*, download=False):
    """Verify only the two public E5 files, including on cache hits."""
    folder = plain(BASE / ".models")
    for name in MODELS:
        plain(folder / name)
        asset(name, folder, download=download)
    return {name: FILES[name][1] for name in MODELS}


def image_name(target):
    # Source builds and privately loaded images may share an engine.
    tag = os.environ.get("DI_STARTER_TAG", "1.5.0-review1")
    require(re.fullmatch(r"[a-z0-9][a-z0-9._-]{0,63}", tag), "invalid DI_STARTER_TAG")
    return f"localhost/di-{target}:{tag}"


def build():
    models(download=True)
    with TemporaryDirectory(dir=output()) as root:
        # Podman sees this directory only. No broad repo context, ignore-list
        # exception, build mount or earlier layer can introduce a pack.
        for name in CONTEXT:
            target = Path(root) / name
            if not target.parent.exists():
                target.parent.mkdir()
                if os.name == "posix":
                    target.parent.chmod(0o755)
            readable_copy(target, read(BASE / name))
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


def snapshot(root, source, cfg, sources):
    # This directory is the POSIX privacy boundary. Workers mount only the
    # individual children they need. The work directory has a single UID.
    output()
    root.mkdir(mode=0o700)
    (root / "work").mkdir(mode=0o700)
    pack = root / "pack"
    for directory in (pack, pack / "sources"):
        directory.mkdir()
        if os.name == "posix":
            directory.chmod(0o755)
    for key, expected in cfg["inputs"].items():
        path = key + ".json"
        data = read(source / path)
        require(digest(data) == expected, "pack changed during init")
        readable_copy(pack / path, data)
    for filename, data in sources.items():
        readable_copy(pack / "sources" / filename, data)
    for name in MODELS:
        data = read(BASE / ".models" / name)
        require(digest(data) == FILES[name][1], "model changed during init")
        readable_copy(root / name, data)
    for name in ("hba.conf", "ident.conf"):
        readable_copy(root / name, read(BASE / "portable" / name))


def owned(project_name, instance):
    """Identify this attempt even after a partial Compose failure."""
    ids = pod("ps", "-aq", "--no-trunc", "--filter", "label=io.di.init=" + instance).splitlines()
    if not ids:
        return []
    require(all(re.fullmatch("[a-f0-9]{64}", cid) for cid in ids), "invalid container list")
    found = []
    for item in json.loads(pod("inspect", *ids)):
        labels = item["Config"]["Labels"]
        service = labels.get("com.docker.compose.service")
        if (item["Id"] in ids and service in SERVICES and labels.get("io.di.init") == instance
                and labels.get("com.docker.compose.project") == project_name):
            found.append((service, item["Id"], item["State"]["Running"]))
    return found


def require_available(root):
    """Check both host and engine before allocating a new project."""
    label = "label=com.docker.compose.project=" + root.name
    pattern = "name=^" + root.name + "[-_]"
    plain(root.parent)
    require(not plain(root).exists()
            and not pod("volume", "ls", "-q", "--filter", pattern)
            and not pod("ps", "-aq", "--filter", pattern)
            and not pod("ps", "-aq", "--filter", label), "project already exists")


def initialize(name, folder):
    root = project(name)
    source = Path(folder)
    cfg = config(source)
    require({p.name for p in (source / "sources").iterdir()} == cfg["files"].keys(), "inventory")
    sources = {key: original(source, item) for key, item in cfg["files"].items()}
    require_available(root)
    models()
    ids = image_set()
    snapshot(root, source, cfg, sources)
    instance = uuid4().hex
    (root / "instance").write_text(instance, encoding="ascii")
    env = dict(os.environ, DI_ROOT="./out/" + root.name, DI_PIPELINE=ids["pipeline"],
               DI_QUERY=ids["query"], DI_INIT=instance)
    try:
        pod("compose", "-p", root.name, "-f", "compose.starter.yaml", "up", "-d", env=env)
        rows = owned(root.name, instance)
        containers = {service: cid for service, cid, running in rows if running}
        require(len(rows) == len(SERVICES) and containers.keys() == set(SERVICES)
                and len(set(containers.values())) == len(SERVICES), "service unavailable")
        (root / "services.json").write_bytes(canonical(containers))
        wait_ready(containers["db"])
    except (Exception, KeyboardInterrupt):
        try:
            started = [cid for _, cid, running in owned(root.name, instance) if running]
            if started:
                pod("stop", *started)
        except Exception as cleanup:
            print(f"Inspect retained project {root.name}, cleanup failed ({type(cleanup).__name__})",
                  file=sys.stderr)
        raise
    return {"project": name, "images": ids}


def wait_ready(db):
    # The first-boot temporary server also listens on this socket. Only the
    # final server replaces the entrypoint as PID 1 in the pinned DB image.
    probe = ('[ "$(cat /proc/1/comm)" = postgres ] && '
             'pg_isready -h /run/di/socket -U postgres -d postgres')
    for _ in range(60):
        if not subprocess.run(["podman", "exec", db, "sh", "-c", probe],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode:
            return
        time.sleep(1)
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
                         text=True, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if run.returncode not in (code if isinstance(code, tuple) else (code,)):
        detail = (run.stdout.strip() or run.stderr.strip())[:200]
        raise RuntimeError(f"{args[0]} exit {run.returncode} {detail}")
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
            parse_generation(generation)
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
