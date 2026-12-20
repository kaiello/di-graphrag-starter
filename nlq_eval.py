"""Independent synthetic answer key. Run only via demo.py eval-nlq."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from uuid import uuid4

import ingest
from retrieval import nlq

# These are checks of the frozen sources, never input to retrieval or selection.
KEY = {
    "alias": ("indicator drift: see sensor offset.", 1, None, 2),
    "definition": ("sensor offset: the reading shown when the vane rests at zero.", 3, "A-2", 2),
    "heading": ("Field check", 2, "A-1", 1),
    "instruction": ("Turn the paper dial until the blue dot appears.", 2, "A-1", 2),
    "subject": ("The two Mica vane manuals describe a fictional tabletop display.", None, None, 3),
    "change": ("A new field check moves the glossary in the second edition.", None, None, 4),
    "title": ("Mica vane manual / Revision 2", 1, None, 1),
}
# question, expected key, optional overrides for edition, grant or pin.
DEV = [
    ("What does indicator drift mean?", "definition", {"support": "alias"}),
    ("Could you define indicator drift?", "definition", {"edition": "r1", "support": "alias"}),
    ("Explain the term indicator drift.", "definition", {"support": "alias"}),
    ("Which term does indicator drift reference?", "alias"),
    ("What is sensor offset?", "definition"),
    ("What reading is shown when the vane rests at zero?", "definition"),
    ("Which value is displayed at 0 when the vane is stationary?", "definition"),
    ("What does sensor offset mean?", "definition", {"edition": "r1"}),
    ("How do I perform the field check?", "instruction", {"support": "heading"}),
    ("What should I turn until the blue dot appears?", "instruction"),
    ("How do I rotate the paper dial?", "instruction"),
    ("What color is the dot?", "instruction"),
    ("What do the Mica manuals describe?", "subject"),
    ("What kind of tabletop display do the guides describe?", "subject"),
    ("What moved the glossary in the second edition?", "change"),
    ("Which revision is the Mica vane manual?", "title"),
    ("How do I perform the field check?", None, {"edition": "r1"}),
    ("What does indicator drift mean?", None, {"reader": "limited"}),
    ("What is sensor offset?", None, {"reader": "outsider"}),
    ("What is sensor offset?", None, {"expect": "r1"}),
    ("Which term does indicator drift reference?", None, {"generation": 777}),
    ("What is the maximum safe voltage of the vane?", None),
    ("Who manufactured the paper dial?", None),
    ("How often should I recalibrate sensor offset?", None),
    ("Which term does sensor offset reference?", None),
]


def check_splits(dev, held):
    """Detect identical token sequences without removing or rewriting cases."""
    known = {tuple(nlq.words(case[0])) for case in dev}
    overlap = [i for i, case in enumerate(held, 1) if tuple(nlq.words(case[0])) in known]
    if overlap:
        raise ValueError(f"Normalized development overlap at held cases {overlap}")


@contextmanager
def disposable():
    from psycopg import sql
    from retrieval import store

    name = "accept_nlq_" + uuid4().hex
    with store.connect() as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            os.environ["PGDATABASE"] = name
            with store.connect() as db:
                yield db
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


def truth(projection, rel, key):
    quote, page, label, line = KEY[key]
    if rel == "r1" and key == "definition":
        page, label = 2, "A-1"
    file = f"mica-{rel}.pdf" if page else "notes.md"
    rev, = [r for r in projection["revisions"] if r["file"] == file]
    unit, = [u for u in rev["units"] if u["physical_page"] == page]
    span, = [s for s in unit["passages"] if s["line"] == line]
    assert unit["printed_label"] == label and span["quote"] == quote
    assert unit["text"][span["start"]:span["end"]] == quote
    return {**span, "release": rel, "physical_page": page, "printed_label": label,
            "revision_id": rev["revision_id"], "source_unit_id": unit["source_unit_id"],
            "file": file, "raw_sha256": rev["raw_sha256"],
            "source": f"fixtures/input/{file}" + (f"#page={page}" if page else f"#L{line}")}


def evaluate(db, projection, cases, graph):
    from retrieval import store

    totals = dict(questions=len(cases), positives=0, ranked_at_5=0, retrieved=0,
                  complete_support=0, exact=0, correct_abstentions=0,
                  false_answers=0, misses=[], graph_answers=0)
    for number, (question, key, *options) in enumerate(cases, 1):
        opts = options[0] if options else {}
        rel = opts.get("edition", "r2")
        current, gen = db.execute("SELECT rel,generation FROM active").fetchone()
        if current != rel:
            assert store.publish(db, rel, gen)
            gen += 1
        trace = {}
        with store.connect(opts.get("reader", "reader")) as c:
            result = nlq.ask(c, question, graph=graph, expect=opts.get("expect"),
                             generation=opts.get("generation"), trace=trace)
        ranked = trace.get("ranked", [])
        paths = trace.get("expanded", [])
        if key is not None:
            totals["positives"] += 1
            gold = truth(projection, rel, key)
            eid = gold["evidence_id"]
            found = eid in ranked or any(eid in path for path in paths)
            required = [gold]
            if "support" in opts:
                required.insert(0, truth(projection, rel, opts["support"]))
            ids = [r["evidence_id"] for r in required]
            linked = opts.get("support") == "alias"
            totals["ranked_at_5"] += eid in ranked
            totals["retrieved"] += found
            totals["complete_support"] += ids in paths if linked else set(ids) <= set(ranked)
        if result["status"] == "abstained":
            assert result == {"status": "abstained", "evidence": []}
            if key is None:
                totals["correct_abstentions"] += 1
            else:
                totals["misses"].append(number)
            continue
        assert result["generation"] == gen and result["release"] == rel
        assert result["scope"] == projection["scope_id"]
        assert all(r["release"] == rel and r["scope"] == result["scope"]
                   for r in result["evidence"])
        answer = result["evidence"][-1]
        assert result["answer_evidence_id"] == answer["evidence_id"]
        assert result["answer"] == answer["quote"]
        if result["path"]:
            assert graph and result["path"] == ["SEE_ALSO", "DEFINES"]
            alias = truth(projection, rel, "alias")
            assert alias.items() <= result["evidence"][0].items()
            totals["graph_answers"] += 1
        if (key and bool(result["path"]) == linked and len(required) == len(result["evidence"])
                and all(want.items() <= actual.items()
                        for want, actual in zip(required, result["evidence"], strict=True))):
            totals["exact"] += 1
        else:
            totals["false_answers"] += 1
            totals["misses"].append(number)
    return totals


def check_alias_seeds(pin):
    """Use session-local test labels only. Never manufacture a verified citation."""
    from retrieval import search, store

    for role in ("reader", "outsider"):
        with store.connect(role) as c:
            # Preserve real claim visibility and edition filters. Only the label
            # changes in this connection, which closes before ordinary scoring.
            c.execute("""
                CREATE TEMP VIEW claim AS
                SELECT scope, rel, generation, kind,
                       jsonb_build_object('quote', 'SeLf-Check: see guide mark.') AS data
                FROM public.claim
            """)
            with search.request(c, pin[1]) as current:
                assert current == (pin if role == "reader" else None)
                for q in ("What is self-check?", "SELF CHECK", "self / check", "self_check"):
                    expected = ["SeLf-Check"] if role == "reader" else []
                    assert nlq.seed_aliases(c, pin, q) == expected
                for q in ("check self", "myself check", "self checklist", "self new check"):
                    assert not nlq.seed_aliases(c, pin, q)
                for wrong in (("other", pin[1], pin[2]), (pin[0], "r1", pin[2]),
                              (pin[0], pin[1], pin[2] + 1)):
                    assert not nlq.seed_aliases(c, wrong, "self check")

    with store.connect("reader") as c, search.request(c, pin[1]) as current:
        assert current == pin
        graph, = nlq.expand(c, pin, "Define INDICATOR-drift.")
        assert [r["quote"] for r in graph] == [KEY["alias"][0], KEY["definition"][0]]
        assert not nlq.expand(c, pin, "Define drift indicator.")
    print("PASS scoped PostgreSQL seed matching and original Mica graph key")


def main():
    from retrieval import store

    held = json.loads(Path("nlq_holdout.json").read_text(encoding="utf-8"))
    if len(held) != 15:
        raise ValueError("Expected all 15 held regression cases")
    check_splits(DEV, held)
    projection = ingest.project(ingest.ROOT)
    with disposable() as db:
        store.migrate(db)
        store.ingest_batch(db, projection)
        store.project(db)
        store.index(db)
        assert store.publish(db, "r2", 0)
        check_alias_seeds((projection["scope_id"], "r2", 1))
        alias = truth(projection, "r2", "alias")
        db.execute("INSERT INTO permit VALUES ('limited','r2',%s)", (alias["evidence_id"],))
        suites = {"dev": DEV, "held": held}
        for name, cases in suites.items():
            for graph in (False, True):
                report = evaluate(db, projection, cases, graph)
                print(json.dumps(dict(split=name, graph=graph, **report)), flush=True)
                if name == "dev":
                    assert not report["false_answers"]
                    assert report["graph_answers"] == (3 if graph else 0)
                    assert report["exact"] == (16 if graph else 13)
        question = "What does indicator drift mean?"
        empty = {"status": "search_results", "passages": [], "paths": []}
        with store.connect("outsider") as denied:
            assert nlq.ask(denied, question, passages=True) == empty
        with store.connect("limited") as limited:
            results = nlq.ask(limited, question, passages=True)
            assert not results["paths"] and "answer" not in results
            assert [r["evidence_id"] for r in results["passages"]] == [alias["evidence_id"]]
            response = nlq.ask(limited, "Which term does indicator drift reference?")
            assert response["answer_evidence_id"] == alias["evidence_id"]
            pin = (response["scope"], response["release"], response["generation"])
            db.execute("DELETE FROM permit WHERE principal='limited'")
            assert not nlq.confirm(limited, pin, response["evidence"])
        with store.connect("reader") as reader:
            assert store.publish(db, "r1", pin[2])
            assert store.publish(db, "r2", pin[2]+1)
            assert not nlq.confirm(reader, pin, response["evidence"])
            assert nlq.ask(reader, question, generation=pin[2], passages=True) == empty
            results = nlq.ask(reader, question, passages=True)
            assert len(results["passages"]) == nlq.K and "answer" not in results
            chain, = results["paths"]
            assert chain["steps"] == ["SEE_ALSO", "DEFINES"]
            for key, row in zip(("alias", "definition"), chain["rows"], strict=True):
                assert truth(projection, "r2", key).items() <= row.items()
        print("PASS limited redirect, revocation and stale-generation reopen")


if __name__ == "__main__":
    main()
