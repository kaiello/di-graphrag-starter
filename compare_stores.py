"""Compare two independent v1.4 readback receipts without opening corpus files."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys


class InvalidReceipt(ValueError):
    pass


def require(condition, message):
    if not condition:
        raise InvalidReceipt(message)


def token(value):
    return isinstance(value, str) and bool(value.strip())


def tuples(batch, key, width):
    values = batch[key]
    require(isinstance(values, list), f"invalid {key}")
    result = set()
    for row in values:
        require(isinstance(row, list) and len(row) == width and all(map(token, row)),
                f"malformed {key} entry")
        result.add(tuple(row))
    require(len(result) == len(values), f"duplicate {key} entry")
    return result


def check_graph(batch, evidence, passages, identities):
    """Resolve both supported claims and their endpoints inside this release."""
    edges = tuples(batch, "edges", 4)
    by_id = {eid: (kind, src, dst) for eid, kind, src, dst in edges}
    require(len(by_id) == len(edges) == len(set(by_id.values())), "duplicate graph identity")
    contains, claims, terms = set(), set(), set()
    support, definitions = defaultdict(set), defaultdict(set)
    for eid, (kind, src, dst) in by_id.items():
        if kind == "HAS_PASSAGE":
            contains.add((src, dst))
        elif kind == "SUPPORTED_BY":
            require(dst in evidence, "unknown supporting evidence")
            support[src].add(dst)
        elif kind in ("DEFINES", "SEE_ALSO"):
            claims.add(eid)
            terms.add(dst)
            if kind == "DEFINES":
                require(src in passages, "unknown defining passage")
                definitions[dst].add(passages[src]["revision_id"])
            else:
                terms.add(src)
        else:
            raise InvalidReceipt("unknown edge kind")
    require(contains == {(r["revision_id"], p) for p, r in passages.items()},
            "incomplete or foreign passage containment")
    require(set(support) == claims, "missing or orphaned claim support")
    require(all(len(ids) == 1 for ids in support.values())
            and len(set().union(*support.values())) == len(claims), "ambiguous support")
    require(not terms.intersection(identities | set(by_id)), "term collides with a non-term")
    targets = {}
    for eid in claims:
        kind, src, dst = by_id[eid]
        for key in support[eid]:
            row = evidence[key]
            if kind == "DEFINES":
                require(src == row["passage_id"], "definition supported by wrong passage")
            else:
                require(src != dst and definitions[dst] == {row["revision_id"]},
                        "unresolved or cross-revision reference")
                require(targets.setdefault(src, dst) == dst, "ambiguous alias")
    return set(by_id), terms


def inspect_store(receipt):
    require(token(receipt["project"]), "missing project")
    releases = receipt["releases"]
    require(isinstance(releases, dict) and len(releases) >= 2, "expected two or more releases")
    identities, links, counts = defaultdict(set), {}, Counter()
    for rel, batch in releases.items():
        scope, profile, rows = batch["scope"], batch["profile_id"], batch["rows"]
        require(token(rel) and token(scope) and token(profile), "missing release identity")
        require(isinstance(rows, list) and rows, "empty release")
        identities["scope"].add(scope)
        identities["profile"].add(profile)
        evidence, passages, nodes = {}, {}, set()
        for r in rows:
            require(r["scope"] == scope and r["release"] == rel, "misplaced evidence")
            for key in ("file", "document_id", "revision_id", "source_unit_id", "passage_id",
                        "evidence_id", "raw_sha256"):
                require(token(r[key]), f"invalid {key}")
                identities[key].add(r[key])
                nodes.add(r[key])
            require(re.fullmatch("[a-f0-9]{64}", r["raw_sha256"]), "invalid raw digest")
            quote = r["quote"]
            require(token(quote) and sha256(quote.encode()).hexdigest() == r["quote_sha256"],
                    "quote digest mismatch")
            page, label = r["physical_page"], r["printed_label"]
            require((page is None and label is None) or
                    (type(page) is int and page > 0 and (label is None or token(label))),
                    "invalid page locator")
            require(all(type(r[k]) is int for k in ("line", "start", "end")) and
                    r["line"] > 0 and r["start"] >= 0 and r["end"] - r["start"] == len(quote),
                    "invalid text span")
            if "source" in r:
                suffix = f"#page={page}" if page else f"#L{r['line']}"
                require(r["source"] == "sources/" + r["file"] + suffix, "source mismatch")
            eid, pid = r["evidence_id"], r["passage_id"]
            require(eid not in evidence and pid not in passages, "duplicate evidence or passage")
            evidence[eid] = passages[pid] = r
            # A shared source may recur in a later release with the same lineage.
            for key, parent in (
                ("file", (r["document_id"], r["revision_id"], r["raw_sha256"])),
                ("revision_id", (r["document_id"], r["raw_sha256"])),
                ("source_unit_id", (r["revision_id"], page, label)),
                ("passage_id", (r["source_unit_id"], r["line"], r["start"], r["end"], eid)),
                ("evidence_id", (pid, r["quote_sha256"])),
            ):
                require(links.setdefault((key, r[key]), parent) == parent, "inconsistent lineage")
        pairs = tuples(batch, "pairs", 2)
        require(pairs == {(eid, profile) for eid in evidence}, "embedding coverage or model mismatch")
        permits = tuples(batch, "permits", 2)
        require(permits and all(role in {"reader", "limited", "outsider"} and eid in evidence
                                for role, eid in permits), "missing or foreign grants")
        edge_ids, terms = check_graph(batch, evidence, passages, nodes)
        identities["edge"].update(edge_ids)
        identities["term"].update(terms)
        identities["pair"].update(pairs)
        counts.update(releases=1, rows=len(rows), pairs=len(pairs), permits=len(permits),
                      edges=len(edge_ids))
    require(len(identities["scope"]) == len(identities["profile"]) == 1,
            "inconsistent scope or profile")
    require(identities["term"], "no graph terms")
    return identities, dict(counts)


def image_ids(receipt):
    require(isinstance(receipt, dict), "invalid receipt")
    images = receipt.get("images")
    require(isinstance(images, dict) and set(images) == {"pipeline", "query", "db"},
            "unexpected image roles")
    ids = {}
    for role, image in images.items():
        require(isinstance(image, dict) and token(image.get("id")) and
                re.fullmatch("[0-9a-f]{64}", image["id"]), f"invalid {role} image ID")
        require((image.get("os"), image.get("arch")) == ("linux", "amd64"),
                f"unsupported {role} platform")
        # OCI recompression can change the local manifest digest. Retain it
        # as required provenance and compare the configuration IDs instead.
        require(token(image.get("digest")) and re.fullmatch("sha256:[0-9a-f]{64}", image["digest"]),
                f"invalid {role} manifest digest")
        ids[role] = image["id"]
    require(ids["pipeline"] != ids["query"], "expected separate app images")
    return ids


def compare(left, right):
    images, other = image_ids(left), image_ids(right)
    for role in images:
        require(images[role] == other[role], f"{role} image identity differs")
    require(left["project"] != right["project"], "same project")
    first, a = inspect_store(left)
    second, b = inspect_store(right)
    require(first["profile"] == second["profile"], "different embedding profiles")
    # Filenames constrain lineage within a pack only. Raw bytes and all
    # semantic identities must still be disjoint across the two stores.
    for key in sorted(first.keys() - {"profile", "file"}):
        require(first[key].isdisjoint(second[key]), f"shared {key} identity")
    return {"status": "ok", "stores": [a, b]}


def unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate JSON key")
    return obj


def main(paths):
    if len(paths) != 2:
        raise SystemExit("usage: python -B compare_stores.py receipt1.json receipt2.json")
    try:
        receipts = [json.loads(Path(p).read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
                    for p in paths]
        print(json.dumps(compare(*receipts), sort_keys=True))
    except InvalidReceipt as exc:
        raise SystemExit(f"Comparison failed: {exc}") from None
    except (OSError, ValueError, TypeError, KeyError, RecursionError):
        raise SystemExit("Cannot read receipt or malformed receipt data") from None


if __name__ == "__main__":
    main(sys.argv[1:])
