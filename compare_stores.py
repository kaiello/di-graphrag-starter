"""Compare independent v1.4 and v1.5 readback receipts without opening corpus files."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from di_text import Rejected, canonical, digest, identifier
from portable import pack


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


def release_version(batch):
    """Use the recorded contract. Neither the running image nor path depth determines it."""
    provenance = batch.get("provenance")
    require(isinstance(provenance, dict) and provenance.get("version") in
            (pack.VERSION, pack.SCOPED_VERSION), "missing or unsupported release version")
    for field, keys in (("inputs", {"manifest", "mapping", "grants"}),
                        ("artifacts", {"ingest", "embed", "graph"})):
        data = provenance.get(field)
        require(isinstance(data, dict) and data.keys() == keys and
                all(token(h) and re.fullmatch("[0-9a-f]{64}", h) for h in data.values()),
                f"invalid {field} provenance")
    schema, profile = provenance.get("schema"), provenance.get("profile")
    require(token(schema) and re.fullmatch("[0-9a-f]{64}", schema), "invalid schema provenance")
    require(isinstance(profile, dict) and digest(canonical(profile)) == batch["profile_id"],
            "invalid embedding provenance")
    return provenance["version"]


def check_graph(batch, evidence, passages, identities, version):
    """Derive the directed endpoints from each claim's own supporting row."""
    edges = tuples(batch, "edges", 4)
    by_id = {eid: (kind, src, dst) for eid, kind, src, dst in edges}
    require(len(by_id) == len(edges) == len(set(by_id.values())), "duplicate graph identity")
    contains, claims, terms = set(), set(), set()
    support = defaultdict(set)
    for eid, (kind, src, dst) in by_id.items():
        require(eid == identifier("edge", kind, src, dst), "edge identity mismatch")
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

    redirects, definitions = {}, set()
    try:
        for eid in claims:
            kind, src, dst = by_id[eid]
            key, = support[eid]
            row = evidence[key]
            # v1.4 binds terms to a revision. v1.5 binds them to one scope
            # and release, allowing the next claim to be in a different file.
            require(pack.links(row, "glossary", version) == (kind, (src, dst)),
                    "claim endpoints disagree with supporting evidence")
            if kind == "DEFINES":
                require(dst not in definitions, "ambiguous definition")
                definitions.add(dst)
            else:
                require(src not in redirects, "ambiguous alias")
                redirects[src] = dst
        require(definitions.isdisjoint(redirects), "term both redirects and defines")
        pack.check_redirects(redirects, definitions, version)
    except Rejected as exc:
        raise InvalidReceipt(str(exc)) from exc
    return set(by_id), terms


def inspect_store(receipt):
    require(token(receipt["project"]), "missing project")
    releases = receipt["releases"]
    require(isinstance(releases, dict) and len(releases) >= 2, "expected two or more releases")
    identities, links, counts = defaultdict(set), {}, Counter()
    version = None
    for rel, batch in releases.items():
        require(isinstance(batch, dict), "invalid release")
        current = release_version(batch)
        require(version is None or current == version, "mixed release versions")
        version = current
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
        edge_ids, terms = check_graph(batch, evidence, passages, nodes, version)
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
