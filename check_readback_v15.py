"""Run python -B check_readback_v15.py FRESH_PROJECT with the candidate images."""
import argparse
from contextlib import suppress
import json
from pathlib import Path
from tempfile import TemporaryDirectory

import conform
from di_text import canonical, digest
from portable import pack
from portable.pack import require
import starter


PEGS = "Where do the spare pegs belong?"
FLAG = "Where should I put the yellow flag?"
TERM = "What does trail disk mean?"
FILES = {
    "terms": "The spare pegs belong in the cloth pouch.\ntrail disk: a round route marker.\n",
    "guide": "# Yellow flag\n\nPut it near the bridge.\n",
}


def fixture(root):
    (root / "sources").mkdir()
    entries = []
    for doc, text in FILES.items():
        raw = text.encode()
        name = doc + ".md"
        (root / "sources" / name).write_bytes(raw)
        entries.append(dict(document=doc, file=name, revision="r1", format="markdown",
                            labels=[], sha256=digest(raw)))
    limited = {"classes": ["*"], "exclude_documents": ["guide"]}
    roles = {"reader": ["*"], "limited": limited, "outsider": []}
    for key, config in {
        "manifest": dict(scope="trail", releases={"r1": entries}),
        "mapping": dict(documents={"terms": "glossary", "guide": "prose"}),
        "grants": dict(releases={"r1": roles}),
    }.items():
        (root / (key + ".json")).write_bytes(canonical({"version": "1.5", **config}))


def exercise(name, root, pinned):
    services = starter.service_ids(name)
    images, _ = conform.isolation(name, services, pinned)
    cfg = pack.config(root)
    rows = pack.project(cfg, "r1", root)["rows"]
    by_source = {r["source"]: r for r in rows}
    pegs = by_source["sources/terms.md#L1"]
    term = by_source["sources/terms.md#L2"]
    flag = [by_source[f"sources/guide.md#L{n}"] for n in (1, 3)]
    active = starter.main([name, "replay", "r1", "0"])

    def query(action, text, *mode, role="reader"):
        args = [action, text, *mode, "--expect", "r1", "--generation", "1"]
        return starter.worker(name, args, reader=role, services=services)

    def answer(question, expected, *mode, role="reader"):
        result = query("ask", question, *mode, role=role)
        require(result.get("status") == "answered" and result["evidence"] == expected
                and result["answer"] == expected[-1]["quote"]
                and result["answer_evidence_id"] == expected[-1]["evidence_id"]
                and (result["scope"], result["release"], result["generation"])
                == (cfg["scope"], "r1", 1), "wrong support or release")
        return result

    answer(PEGS, [pegs])
    answer(PEGS, [pegs], role="limited")
    answer(FLAG, flag)
    for mode in ((), ("--literal-only",), ("--no-graph",)):
        direct = answer(TERM, [term], *mode)
        require(direct["path"] == [] and "seed" not in direct, "direct term marked as graph")
    ranked = query("search", TERM)
    require(not ranked["paths"] and term["evidence_id"] in
            {r["evidence_id"] for r in ranked["passages"]}, "direct term not ranked alone")
    for role in ("limited", "outsider"):
        require(query("ask", FLAG, role=role) == {"status": "abstained", "evidence": []},
                "unauthorized heading answer")
    for row in rows:
        eid = row["evidence_id"]
        require(query("source", eid) == row and query("source", eid, role="outsider") is None
                and query("source", eid, role="limited") == (None if row in flag else row),
                "source mismatch or unauthorized reopen")
    return {"status": "passed", "project": name, "images": images, "seal": active["seal"],
            "sources": sorted(by_source), "direct_modes": ["graph", "literal-only", "no-graph"]}


def run(name):
    with TemporaryDirectory(dir=starter.output()) as tmp:
        root = Path(tmp)
        fixture(root)
        build = starter.initialize(name, root)
        try:
            result = exercise(name, root, build["images"])
        except BaseException:
            with suppress(Exception):
                starter.lifecycle(name, "stop")
            raise
        starter.lifecycle(name, "stop")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    print(json.dumps(run(parser.parse_args().project), sort_keys=True))
