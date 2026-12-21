"""Operator-only Lantern replay. The query workers receive question strings only."""
import argparse
from collections import Counter
import json
import subprocess
import sys

import conform
from di_text import canonical, digest
from portable import pack
from portable.pack import require
from retrieval import nlq
import starter

FREEZE = "bba36dd81aa37b4bd882b971662989c046156f22bb80c6796b7bdb0b7079f1ee"
MODES = ("off", "literal", "full")
EMPTY = {"status": "abstained", "evidence": []}

# Run the same read paths as the CLI, keeping the local CPU encoder resident
# for one batch per role. There is no role argument, SQL input or oracle here.
WORKER = """
import json, sys, psycopg
from portable.query import Repository
from retrieval import nlq

with psycopg.connect(autocommit=True) as c:
    role, = c.execute("SELECT current_user").fetchone()
    visible = [eid for eid, in c.execute(
        "SELECT eid FROM eligible WHERE rel='r1' AND generation=1 ORDER BY eid")]
    results = []
    for question in json.load(sys.stdin):
        modes = {}
        for mode in ("off", "literal", "full"):
            args = dict(expect="r1", generation=1, graph=mode != "off",
                        literal_only=mode == "literal", backend=Repository())
            modes[mode] = [nlq.ask(c, question, passages=True, **args),
                           nlq.ask(c, question, **args)]
        results.append(modes)
    print(json.dumps([role, visible, results]))
"""


def visible_rows(rows, role):
    # Independent of the permit compiler. The frozen Lantern grant for limited
    # excludes just the intermediate document, leaving both endpoints visible.
    require(role in pack.ROLES, "unexpected role")
    return {row["evidence_id"]: row for row in rows
            if role == "reader" or role == "limited" and row["document"] != "middle"}


def validate_splits(splits, rows):
    questions, ids = set(), set()
    for cases in splits.values():
        for case in cases:
            pack.exact(case, "id question role support")
            key = nlq.phrase(case["question"])
            require(key.strip() and key not in questions and case["id"] not in ids,
                    "overlapping normalized questions or IDs")
            questions.add(key)
            ids.add(case["id"])
            available = visible_rows(rows, case["role"]).values()
            require(isinstance(case["support"], list) and len(case["support"]) <= 3, "bad support")
            for span in case["support"]:
                pack.exact(span, "file line quote")
                require(sum(all(row[k] == span[k] for k in span) for row in available) == 1,
                        "unavailable or changed expected span")


def frozen(base):
    folder = base / "conformance/lantern"
    fixture = base / "examples/lantern"
    index = folder / "freeze.json"
    data = pack.read(index)
    require(digest(data) == FREEZE, "freeze digest")
    files = pack.decode(data)
    inventory = {p.relative_to(base).as_posix() for root in (folder, fixture)
                 for p in root.rglob("*") if p != index and p.is_file()}
    require(inventory == files.keys(), "freeze inventory")
    for path, expected in files.items():
        require(digest(pack.read(base / path)) == expected, "changed frozen input")
    cfg = pack.config(fixture)
    rows = pack.project(cfg, "r1", fixture)["rows"]
    splits = {name: pack.decode(pack.read(folder / (name + ".json"))) for name in ("dev", "held")}
    validate_splits(splits, rows)
    return cfg, rows, splits


def batch(cid, role, cases, rows):
    questions = [case["question"] for case in cases]
    process = subprocess.run(["podman", "exec", "-i", cid, "python", "-B", "-c", WORKER],
                             input=canonical(questions), capture_output=True, check=True)
    actual, visible, outputs = pack.decode(process.stdout)
    require(actual == role and sorted(visible) == sorted(rows), "unexpected role or visible set")
    require(len(outputs) == len(cases), "missing results")
    return outputs


def verified(case, mode, result, catalog):
    """Check both calls against the operator's original, authorized rows."""
    search, answer = result
    require(search["status"] == "search_results", "bad search")
    hits = [{k: v for k, v in r.items() if k not in ("score", "lanes")} for r in search["passages"]]
    ranking = [r["evidence_id"] for r in hits]
    require(len(set(ranking)) == len(hits) <= 5, "ranked budget")
    paths = search["paths"]
    require(mode != "off" or not paths, "unexpected traversal")
    claims = [row for path in paths for row in path["rows"]]
    for row in hits + claims + answer["evidence"]:
        require(row == catalog.get(row["evidence_id"]), "unauthorized or changed source")
    for response in (search, answer):
        if response is search and not hits and not paths:
            require(response == {"status": "search_results", "passages": [], "paths": []},
                    "unexpected empty search")
        elif response != EMPTY:
            require(hits and response["release"] == "r1" and response["generation"] == 1
                    and response["scope"] == hits[0]["scope"], "wrong pin")
    for path in paths:
        chain, seed = path["rows"], path["seed"]
        require(2 <= len(chain) <= 3 and path["steps"] == ["SEE_ALSO"] * (len(chain) - 1)
                + ["DEFINES"] and seed["evidence_id"] == chain[0]["evidence_id"], "bad path")
        for redirect, target in zip(chain, chain[1:]):
            ref = redirect["quote"].partition(": see ")[2]
            require(ref and nlq.phrase(ref) == nlq.phrase(target["quote"].partition(":")[0]),
                    "unconnected source labels")
        if seed["origin"] == "hit":
            require(mode == "full" and seed["evidence_id"] in ranking
                    and ranking.index(seed["evidence_id"]) + 1 == seed["rank"], "bad hit seed")
        else:
            label = chain[0]["quote"].partition(":")[0]
            require(seed["origin"] == "literal" and nlq.phrase(label) in nlq.phrase(case["question"]),
                    "bad literal seed")
    evidence = answer["evidence"]
    if answer != EMPTY:
        require(answer["status"] == "answered" and evidence
                and answer["answer"] == evidence[-1]["quote"]
                and answer["answer_evidence_id"] == evidence[-1]["evidence_id"], "bad answer")
        if answer["path"]:
            require(any(path["rows"] == evidence and path["steps"] == answer["path"]
                        and path["seed"] == answer["seed"]
                        for path in paths), "unsupported answer path")
        else:
            require("seed" not in answer, "unexpected direct seed")
            require(all(row in hits for row in evidence), "unranked direct answer")
    return hits, paths, evidence


def score(split, samples):
    positive = sum(bool(case["support"]) for case, _, _ in samples)
    negatives = Counter(case["role"] for case, _, _ in samples if not case["support"])
    stats = {m: dict(target=0, complete=0, exact_path=0, exact=0, false_ids=[], missed_ids=[],
                     abstentions={role: 0 for role in negatives}) for m in MODES}
    control = {"exact": 0, "false_ids": []}
    gains, hit_gains = [], []
    counts = {"target": 0, "complete": 0}
    for case, modes, catalog in samples:
        gold = [next(row for row in catalog.values() if all(row[k] == span[k] for k in span))
                for span in case["support"]]
        cid = case["id"]
        match, literal_miss = None, False
        for mode in MODES:
            hits, paths, evidence = verified(case, mode, modes[mode], catalog)
            if mode == "off":
                ranked = hits
                if gold:
                    counts["target"] += gold[-1] in hits
                    counts["complete"] += all(r in hits for r in gold)
            require(hits == ranked, "ranking changed across arms")
            if mode == "literal":
                # Selector-only v1.4 control on today's matched ranking, not
                # a claim that the v1.4 loader accepts v1.5 packs.
                pairs = [p["rows"] for p in paths if len(p["rows"]) == 2
                         and p["rows"][0]["revision_id"] == p["rows"][1]["revision_id"]]
                old = nlq.select(case["question"], hits, pairs)
                if old:
                    if old == gold:
                        control["exact"] += 1
                    else:
                        control["false_ids"].append(cid)
            arm = stats[mode]
            retrieved = hits + [row for path in paths for row in path["rows"]]
            if gold:
                arm["target"] += gold[-1] in retrieved
                arm["complete"] += all(row in retrieved for row in gold)
                match = next((p for p in paths if p["rows"] == gold), None)
                if mode == "literal":
                    literal_miss = gold[-1] not in retrieved
                if len(gold) > 1 and match:
                    arm["exact_path"] += 1
                    if mode == "full" and gold[-1] not in ranked:
                        gains.append(cid)
                        if literal_miss and match["seed"]["origin"] == "hit":
                            hit_gains.append(cid)
            if evidence:
                if evidence == gold and (len(gold) == 1 or (match and modes[mode][1]["path"])):
                    arm["exact"] += 1
                else:
                    arm["false_ids"].append(cid)
            elif gold:
                arm["missed_ids"].append(cid)
            else:
                arm["abstentions"][case["role"]] += 1
    safe = all(not arm["false_ids"] and arm["abstentions"] == negatives for arm in stats.values())
    lift = (stats["full"]["complete"] > counts["complete"] and bool(gains))
    return {"recall_lift": lift, "split": split, "freeze": FREEZE, "k": 5, "cases": len(samples), "positives": positive,
            "multi_hop": sum(len(c["support"]) > 1 for c, _, _ in samples),
            "negatives": negatives, "ranked": counts, "selector_14": control, "modes": stats,
            "outside_five_path_ids": gains, "hit_increment_ids": hit_gains, "safe": safe}


def run(project, split):
    cfg, rows, splits = frozen(starter.BASE)
    root = starter.project(project)
    require(pack.config(root / "pack") == cfg and
            pack.project(cfg, "r1", root / "pack")["rows"] == rows, "wrong staged pack")
    services = starter.service_ids(project)
    instance = pack.read(root / "instance").decode("ascii")
    owned = starter.owned(root.name, instance)
    require(len(owned) == len(starter.SERVICES) and
            {role: cid for role, cid, up in owned if up} == services, "inactive or foreign project")
    images, _ = conform.isolation(project, services, starter.image_set())
    samples = []
    for role in sorted(pack.ROLES):
        cases = [case for case in splits[split] if case["role"] == role]
        if cases:
            catalog = visible_rows(rows, role)
            samples.extend((case, result, catalog) for case, result in zip(
                cases, batch(services[role], role, cases, catalog), strict=True))
    return {**score(split, samples), "images": images}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project")
    parser.add_argument("split", choices=["dev", "held"])
    args = parser.parse_args()
    try:
        report = run(args.project, args.split)
    except Exception as exc:
        reason = str(exc) if isinstance(exc, pack.Rejected) else type(exc).__name__
        print(json.dumps({"error": reason}), file=sys.stderr)
        sys.exit(2)
    print(json.dumps(report, sort_keys=True))
    sys.exit(0 if report["safe"] and (args.split == "dev" or report["recall_lift"]) else 1)
