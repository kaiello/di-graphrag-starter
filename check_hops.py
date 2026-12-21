"""Operator check. Run python -B check_hops.py FRESH_PROJECT with v1.5 images."""
import argparse
from contextlib import suppress
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from di_text import canonical, digest, identifier
from portable import pack
from portable.pack import require
import starter


LINES = {
    "first": "copper ribbon: see cobalt buckle.",
    "middle": "cobalt buckle: see harbor badge.",
    "last": "harbor badge: a token for boarding the ferry.",
}
STEPS = ["SEE_ALSO", "SEE_ALSO", "DEFINES"]
QUESTION = "What does copper ribbon mean?"
PLURAL = "What do copper ribbons mean?"
EMPTY = {"status": "abstained", "evidence": []}


def fixture(root):
    """Reuse the very same bytes, revisions and evidence IDs under four policies."""
    (root / "sources").mkdir()
    entries = []
    for doc, quote in LINES.items():
        raw = (quote + "\n").encode()
        name = doc + ".md"
        (root / "sources" / name).write_bytes(raw)
        entries.append(dict(document=doc, file=name, revision="v1", format="markdown",
                            labels=[], sha256=digest(raw)))
    grants = {}
    for omitted in (None, *LINES):
        limited = ["*"] if omitted is None else {"classes": ["*"], "exclude_documents": [omitted]}
        grants["full" if omitted is None else "no-" + omitted] = {
            "reader": ["*"], "limited": limited, "outsider": []}
    for key, config in {
        "manifest": dict(scope="ferry", releases={rel: entries for rel in grants}),
        "mapping": dict(documents={doc: "glossary" for doc in LINES}),
        "grants": dict(releases=grants),
    }.items():
        (root / (key + ".json")).write_bytes(canonical({"version": "1.5", **config}))


def exercise(name, root):
    cfg = pack.config(root)

    def query(*args, role="limited"):
        return starter.worker(name, list(args), reader=role)

    def answer(rel, generation, role="limited"):
        opts = ("--expect", rel, "--generation", str(generation))
        result = query("ask", PLURAL, *opts, role=role)
        require(result.get("path") == STEPS and result["answer"] == LINES["last"]
                and result["seed"]["origin"] == "hit"
                and result["generation"] == generation and result["release"] == rel
                and result["scope"] == cfg["scope"], "wrong answer or pin")
        rows = result["evidence"]
        require([r["quote"] for r in rows] == list(LINES.values())
                and rows[-1]["evidence_id"] == result["answer_evidence_id"], "wrong chain")
        for doc, row in zip(LINES, rows, strict=True):
            require(row["document"] == doc and row["source"] == f"sources/{doc}.md#L1"
                    and row["start"] == 0 and row["end"] == len(LINES[doc]), "wrong locator")
            pack.verify(cfg, (cfg["scope"], rel, generation), row, root)
        return rows

    seal = starter.main([name, "replay", "full", "0"])["seal"]
    rows = answer("full", 1)
    first = rows[0]["evidence_id"]
    opts = ("--expect", "full", "--generation", "1")
    require(query("ask", PLURAL, "--no-graph", *opts) == EMPTY, "graph-off leak")
    require(query("ask", QUESTION, *opts, role="outsider") == EMPTY, "outsider leak")
    paths = query("search", PLURAL, *opts)["paths"]
    require(any(p["steps"] == STEPS and p["rows"] == rows and p["seed"]["origin"] == "hit"
                and p["seed"]["evidence_id"] == first and 1 <= p["seed"]["rank"] <= 5
                for p in paths), "missing ranked seed")
    foreign = pack.project({**cfg, "scope": identifier("scope", "other")}, "full", root)
    require(query("source", foreign["rows"][0]["evidence_id"], *opts) is None, "foreign source")

    for generation, omitted in enumerate(LINES, 2):
        rel = "no-" + omitted
        starter.main([name, "replay", rel, str(generation - 1)])
        expected = [{**r, "release": rel} for r in rows]
        require(answer(rel, generation, "reader") == expected, "reader regression")
        pin = ("--expect", rel, "--generation", str(generation))
        for row in expected:
            actual = query("source", row["evidence_id"], *pin)
            require(actual == (None if row["document"] == omitted else row), "wrong source grant")
        for question in (QUESTION, PLURAL):
            require(query("ask", question, *pin) == EMPTY, "partial answer")
        found = query("search", PLURAL, *pin)
        visible = [*found["passages"], *(r for p in found["paths"] for r in p["rows"])]
        require(all(r["document"] != omitted for r in visible), "partial search leak")

    restored = starter.main([name, "promote", "full", "--generation", "4"])
    require(restored["seal"] == seal and answer("full", 5) == rows, "rollback mismatch")
    require(query("source", first, *opts) is None and query("ask", PLURAL, *opts) == EMPTY,
            "stale pin after rollback")
    return {"project": name, "status": "passed", "steps": STEPS, "excluded": list(LINES),
            "final": restored["state"], "seal": seal}


def run(name):
    with TemporaryDirectory(dir=starter.output()) as directory:
        root = Path(directory)
        fixture(root)
        starter.initialize(name, root)
        try:
            result = exercise(name, root)
        except BaseException:
            with suppress(Exception):
                starter.lifecycle(name, "stop")
            raise
        starter.lifecycle(name, "stop")
        return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    print(json.dumps(run(parser.parse_args().project)))
