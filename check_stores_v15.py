"""Run python -B check_stores_v15.py NEW_LEFT NEW_RIGHT with prepared v1.5 images.

Stops both projects and keeps out/di14<name>/receipt.json for compare_stores.py.
"""
import argparse
from contextlib import suppress
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import compare_stores
import conform
from di_text import canonical, digest
from portable import pack
from portable.pack import require
import starter


PACKS = (
    ("loom", ("linen tag", "reed mark", "shuttle token"),
     ("a marker for cotton yarn", "a marker for wool yarn")),
    ("orchard", ("apple loop", "bud ring", "graft band"),
     ("a tie for pear trees", "a tie for plum trees")),
)
DOCS = ("index", "guide", "terms")


def fixture(root, scope, labels, bodies):
    """Reuse filenames across packs and the two redirect revisions within a pack."""
    (root / "sources").mkdir()

    def entry(doc, rev, quote):
        filename = f"{doc}-{rev}.md"
        raw = (quote + "\n").encode()
        (root / "sources" / filename).write_bytes(raw)
        return dict(document=doc, revision=rev, file=filename, format="markdown",
                    labels=[], sha256=digest(raw))

    first, middle, last = labels
    refs = [entry("index", "r1", f"{first}: see {middle}."),
            entry("guide", "r1", f"{middle}: see {last}.")]
    releases = {rel: [*refs, entry("terms", rel, f"{last}: {body}.")]
                for rel, body in zip(("r1", "r2"), bodies, strict=True)}
    roles = {"reader": ["*"], "limited": ["SEE_ALSO"], "outsider": []}
    for key, config in {
        "manifest": dict(scope=scope, releases=releases),
        "mapping": dict(documents=dict.fromkeys(DOCS, "glossary")),
        "grants": dict(releases=dict.fromkeys(releases, roles)),
    }.items():
        (root / (key + ".json")).write_bytes(canonical({"version": "1.5", **config}))


def collect(name, pinned, labels, bodies):
    root = starter.project(name)
    cfg = pack.config(root / "pack")
    services = starter.service_ids(name)
    images, mounts = conform.isolation(name, services, pinned)
    receipt = dict(project=name, run_id=str(uuid4()), images=images, mounts=mounts,
                   releases={}, seals={}, cases={})

    def call(*args):
        return starter.worker(name, list(args), services=services)

    require(call("status") == {"release": None, "generation": 0, "sealed": []}, "nonempty store")
    for epoch, rel in enumerate(("r1", "r2")):
        artifacts = {stage: call(stage, rel)["digest"] for stage in ("ingest", "embed", "graph")}
        opts = ("--generation", str(epoch))
        loaded = call("load", rel, *opts)
        stored = loaded["readback"]
        provenance = stored["provenance"]
        require(provenance["version"] == "1.5" and provenance["inputs"] == cfg["inputs"]
                and provenance["artifacts"] == artifacts and stored["scope"] == cfg["scope"]
                and digest(canonical(stored)) == loaded["seal"], "unexpected sealed readback")
        active = call("promote", rel, *opts)
        require(active["seal"] == loaded["seal"] and active["readback"] == stored
                and active["state"]["release"] == rel
                and active["state"]["generation"] == epoch + 1, "publication mismatch")
        receipt["releases"][rel] = stored
        receipt["seals"][rel] = loaded["seal"]
        rows = {r["document"]: r for r in stored["rows"]}
        cases = receipt["cases"][rel] = {}
        for i, label in enumerate(labels):
            answer = call("ask", f"What does {label} mean?", "--expect", rel,
                          "--generation", str(epoch + 1))
            expected = [rows[doc] for doc in DOCS[i:]]
            require(answer.get("status") == "answered" and answer["evidence"] == expected
                    and (answer["scope"], answer["release"], answer["generation"])
                    == (cfg["scope"], rel, epoch + 1)
                    and answer["answer"] == f"{labels[-1]}: {bodies[epoch]}."
                    and answer["answer_evidence_id"] == expected[-1]["evidence_id"],
                    "wrong cross-document or direct support")
            cases[label] = [r["evidence_id"] for r in expected]
    receipt["final"] = call("status")
    with (root / "receipt.json").open("xb") as fp:
        fp.write(canonical(receipt))
    return receipt


def run(name, pinned, scope, labels, bodies):
    with TemporaryDirectory(dir=starter.output()) as tmp:
        fixture(Path(tmp), scope, labels, bodies)
        starter.initialize(name, tmp)
        try:
            result = collect(name, pinned, labels, bodies)
        except BaseException:
            with suppress(Exception):
                starter.lifecycle(name, "stop")
            raise
        starter.lifecycle(name, "stop")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("projects", nargs=2)
    projects = parser.parse_args().projects
    require(len(set(projects)) == 2, "distinct projects required")
    for name in projects:
        starter.require_available(starter.project(name))
    pins = starter.image_set()
    receipts = [run(name, pins, *spec) for name, spec in zip(projects, PACKS, strict=True)]
    print(json.dumps(compare_stores.compare(*receipts), sort_keys=True))
