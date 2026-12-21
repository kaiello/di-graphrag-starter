"""Versioned filesystem handoffs. Reject stale inputs even with a valid envelope."""
import argparse
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from di_text import canonical, digest, Rejected
from . import model, pack

WORK = Path("/work")


def envelope(stage, payload, parent, version=pack.VERSION):
    body = {"version": version, "kind": stage, "parent": parent, "payload": payload}
    return {**body, "sha256": digest(canonical(body))}


def save(path, body):
    with NamedTemporaryFile(dir=path.parent, delete=False) as fp:
        tmp = Path(fp.name)
        try:
            fp.write(canonical(body))
            fp.close()
            tmp.replace(path)
        finally:
            tmp.unlink(missing_ok=True)


def check(path, expected):
    actual = pack.decode(pack.read(path))
    pack.require(canonical(actual) == canonical(expected), path.stem + " mismatch")


def stage_folder(work, rel, *, create):
    # Inspect the lexical path before descending. Resolving it first would
    # hide links and could create a missing subtree outside the work area.
    folder = (work / rel).absolute()
    pack.require(".." not in folder.parts, "stage traversal")
    for part in (*reversed(folder.parents), folder):
        pack.require(not part.is_symlink() and not part.is_junction(), "linked stage")
        if create and not part.exists():
            part.mkdir(exist_ok=True)
        pack.require(part.is_dir(), "missing stage directory")
    return folder


def execute(action, rel, generation, root=pack.TEAM, work=WORK):
    if action == "status":
        from .load import status
        return status()
    cfg = pack.config(root)
    pack.require(pack.key(rel) in cfg["releases"], "unknown release")
    folder = stage_folder(work, rel, create=action == "ingest")
    projection = pack.project(cfg, rel, root)
    version = cfg["version"]
    source = envelope("ingest", projection, None, version)
    stages = {"ingest": source}
    # Re-derive the projection even for retries. A self-signed artifact isn't
    # authority to invent a quote, move an endpoint or change an access grant.
    if action != "ingest":
        check(folder / "ingest.json", source)
    if action in ("graph", "load", "promote"):
        graph = pack.graph(cfg, projection)
        stages["graph"] = envelope("graph", graph, source["sha256"], version)
    if action in ("embed", "load", "promote"):
        embeddings = model.embed(projection)
        stages["embed"] = envelope("embed", embeddings, source["sha256"], version)
    if action in stages:
        save(folder / (action + ".json"), stages[action])
        return {"stage": action, "release": rel, "digest": stages[action]["sha256"]}
    for name in ("graph", "embed"):
        check(folder / (name + ".json"), stages[name])
    from .load import apply, SCHEMA
    provenance = {"version": version, "inputs": cfg["inputs"],
                  "schema": digest(SCHEMA), "profile": model.PROFILE,
                  "artifacts": {k: v["sha256"] for k, v in stages.items()}}
    return apply(action, rel, generation, projection, graph, embeddings["vectors"], provenance)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=["ingest", "graph", "embed", "load", "promote", "status"])
    cli.add_argument("release", nargs="?")
    cli.add_argument("--generation", type=pack.generation)
    args = cli.parse_args()
    if args.action in ("load", "promote") and args.generation is None:
        cli.error("expected generation required")
    try:
        print(json.dumps(execute(args.action, args.release, args.generation)))
    except Rejected as exc:
        print(json.dumps({"status": "quarantined", "reason": str(exc)}))
        return 2
    except Exception as exc:
        print(json.dumps({"status": "error", "type": type(exc).__name__}))
        return 3


if __name__ == "__main__":
    raise SystemExit(main())
