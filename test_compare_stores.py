"""Compare pack-derived receipt fields without a database or model download."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compare_stores import compare, InvalidReceipt
from di_text import canonical, digest, identifier
from portable import pack, pipeline
from portable.model import PROFILE, PROFILE_ID


def receipt(scope, *, term=None, note=None, filename="notes.md",
            version="1.4", bridge=False):
    """Project real two-revision Markdown inventories into the compared readback fields."""
    with TemporaryDirectory(dir=Path(__file__).resolve().parent) as tmp:
        root = Path(tmp)
        (root / "sources").mkdir()

        term = term or scope

        def item(doc, rev, name, text):
            raw = text.encode()
            (root / "sources" / name).write_bytes(raw)
            return {"document": doc, "revision": rev, "file": name, "sha256": digest(raw),
                    "format": "markdown", "labels": []}

        notes = item("notes", "r1", filename, note or f"Fold the {scope} cloth.\n")
        releases, access = {}, {}
        for rel, count in (("r1", "two"), ("r2", "three")):
            redirect = f"{term} wink: see {term} signal.\n"
            definition = f"{term} signal: {count} flags.\n"
            if version == "1.4":
                releases[rel] = [item("signals", rel, f"signals-{rel}.md",
                                      redirect + definition), notes]
            else:
                releases[rel] = [item("signals", rel, f"signals-{rel}.md", redirect),
                                 item("codes", rel, f"codes-{rel}.md", definition), notes]
                if bridge:
                    releases[rel].append(item("index", rel, f"index-{rel}.md",
                                              f"{term} marker: see {term} wink.\n"))
            limited = ["SEE_ALSO", "prose"] if rel == "r1" else ["SEE_ALSO"]
            access[rel] = {"reader": ["*"], "limited": limited, "outsider": []}

        rules = {r["document"]: "glossary" for r in releases["r1"]}
        rules["notes"] = "prose"
        for name, body in (
            ("manifest", {"scope": scope, "releases": releases}),
            ("mapping", {"documents": rules}),
            ("grants", {"releases": access}),
        ):
            (root / (name + ".json")).write_bytes(canonical({"version": version, **body}))
        cfg = pack.config(root)
        batches = {}
        for rel in releases:
            projection = pack.project(cfg, rel, root)
            rows = projection["rows"]
            graph = pack.graph(cfg, projection)
            source = pipeline.envelope("ingest", projection, None, version)["sha256"]
            artifacts = {"ingest": source, "embed": digest(b"synthetic vector artifact"),
                         "graph": pipeline.envelope("graph", graph, source, version)["sha256"]}
            provenance = {"version": version, "inputs": cfg["inputs"], "profile": PROFILE,
                          "schema": digest(pack.read(Path(pack.__file__).with_name("schema.sql"))),
                          "artifacts": artifacts}
            batches[rel] = {"scope": cfg["scope"], "profile_id": PROFILE_ID, "rows": rows,
                            "pairs": [[r["evidence_id"], PROFILE_ID] for r in rows],
                            "provenance": provenance, **graph}

    images = {role: {"id": digest(role.encode()), "arch": "amd64", "os": "linux",
                     "digest": "sha256:" + digest((role + "-manifest").encode())}
              for role in ("pipeline", "query", "db")}
    return {"project": scope, "images": images, "releases": batches}


class ReceiptChecks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.left, cls.right = receipt("beacon"), receipt("harbor")

    def test_pack_local_names_and_unchanged_revision_in_both_editions(self):
        counts = {"releases": 2, "rows": 6, "edges": 14, "permits": 9, "pairs": 6}
        self.assertEqual(compare(self.left, self.right), {"status": "ok", "stores": [counts, counts]})

    def test_repacked_manifest_with_same_config_and_platform(self):
        changed = deepcopy(self.right)
        changed["images"]["pipeline"]["digest"] = "sha256:" + digest(b"repacked")
        self.assertEqual(compare(self.left, changed)["status"], "ok")

    def test_image_identity_and_manifest_provenance_are_required_on_both_sides(self):
        for role, field, value in (
            ("query", "id", digest(b"other image")), ("pipeline", "id", "not-a-config-id"),
            ("db", "arch", "arm64"), ("query", "os", "windows"), ("query", "os", None),
            ("pipeline", "digest", ""), ("db", "digest", "sha256:abcd"),
        ):
            with self.subTest(role=role, field=field, value=value):
                changed = deepcopy(self.right)
                if value is None:
                    del changed["images"][role][field]
                else:
                    changed["images"][role][field] = value
                for a, b in ((self.left, changed), (changed, self.left)):
                    with self.assertRaises(InvalidReceipt):
                        compare(a, b)

    def test_matching_but_invalid_image_details_cannot_prove_replay(self):
        for field, value in (("os", None), ("id", "abc"), ("digest", "sha256:bad")):
            with self.subTest(field=field):
                a, b = deepcopy(self.left), deepcopy(self.right)
                for side in (a, b):
                    side["images"]["query"][field] = value
                with self.assertRaises(InvalidReceipt):
                    compare(a, b)

    def test_shared_bytes_under_a_different_local_name_are_rejected(self):
        other = receipt("harbor", note="Fold the beacon cloth.\n", filename="log.md")
        with self.assertRaisesRegex(InvalidReceipt, "shared raw_sha256"):
            compare(self.left, other)

    def test_shared_scope_and_documents_are_rejected_across_projects(self):
        other = receipt("beacon", term="flag", note="A second procedure.\n")
        other["project"] = "another"
        with self.assertRaisesRegex(InvalidReceipt, "shared document_id"):
            compare(self.left, other)

    def test_same_local_filename_cannot_change_lineage_within_a_pack(self):
        changed = deepcopy(self.right)
        for row in changed["releases"]["r2"]["rows"]:
            if row["file"] == "signals-r2.md":
                row["file"] = "signals-r1.md"
                row["source"] = f"sources/signals-r1.md#L{row['line']}"
        with self.assertRaisesRegex(InvalidReceipt, "inconsistent lineage"):
            compare(self.left, changed)


def forged_graph(batch, lines=None):
    """Attach individually well-formed claims without the pack builder's path checks."""
    if lines is None:
        rows = batch["rows"]
    else:
        raw = ("\n".join(lines) + "\n").encode()
        item = dict(document="signals", file="signals-r1.md", revision="r1",
                    sha256=digest(raw), format="markdown", labels=[])
        rows = list(pack.extract(batch, "r1", item, raw))
    edges = []
    for row in rows:
        pid, rev = row["passage_id"], row["revision_id"]
        edges.append([identifier("edge", "HAS_PASSAGE", rev, pid), "HAS_PASSAGE", rev, pid])
        if row["document"] == "notes":
            continue
        kind, (src, dst) = pack.links(row, "glossary", batch["provenance"]["version"])
        claim = identifier("edge", kind, src, dst)
        edges.append([claim, kind, src, dst])
        eid = row["evidence_id"]
        edges.append([identifier("edge", "SUPPORTED_BY", claim, eid), "SUPPORTED_BY", claim, eid])
    batch.update(rows=rows, edges=edges, pairs=[[r["evidence_id"], PROFILE_ID] for r in rows],
                 permits=[["reader", r["evidence_id"]] for r in rows])


class VersionedClaims(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.legacy = receipt("legacy")
        cls.direct = receipt("cross", version="1.5")
        cls.chained = receipt("relay", version="1.5", bridge=True)

    def test_two_and_three_claims_resolve_across_separate_documents(self):
        result = compare(self.direct, self.chained)
        self.assertEqual(result["status"], "ok")
        self.assertEqual([s["edges"] for s in result["stores"]], [14, 20])
        self.assertEqual(compare(self.legacy, self.chained)["status"], "ok")
        other = receipt("second", version="1.5", bridge=True,
                        filename="log.md", note="Fold the relay cloth.\n")
        with self.assertRaisesRegex(InvalidReceipt, "shared raw_sha256"):
            compare(self.chained, other)

    def test_provenance_and_supported_consistent_version_required(self):
        for value in (None, {}, {"version": "1.5"}, {"version": 1.5}):
            bad = deepcopy(self.chained)
            bad["releases"]["r1"]["provenance"] = value
            with self.subTest(provenance=value), self.assertRaises(InvalidReceipt):
                compare(self.direct, bad)
        for key, value in (("version", "1.6"), ("version", "1.4"), ("schema", "invalid"),
                           ("inputs", {}), ("artifacts", {}), ("profile", {})):
            bad = deepcopy(self.chained)
            bad["releases"]["r2"]["provenance"][key] = value
            with self.subTest(field=key), self.assertRaises(InvalidReceipt):
                compare(self.direct, bad)
        for example, version in ((self.chained, "1.4"), (self.legacy, "1.5")):
            bad = deepcopy(example)
            for release in bad["releases"].values():
                release["provenance"]["version"] = version
            with self.assertRaisesRegex(InvalidReceipt, "endpoints"):
                compare(self.direct, bad)

    def test_foreign_endpoint_fails_even_with_consistent_edge_and_support_ids(self):
        scope = self.chained["releases"]["r1"]["scope"]
        for wrong in ("foreign", identifier("term", scope, "r2", "relay marker"),
                      identifier("term", "another", "r1", "relay marker"),
                      identifier("term", scope, "r1", "relay switch")):
            bad = deepcopy(self.chained)
            edges = bad["releases"]["r1"]["edges"]
            old = identifier("term", scope, "r1", "relay marker")
            claim, = [e for e in edges if e[1] == "SEE_ALSO" and e[2] == old]
            support, = [e for e in edges if e[1] == "SUPPORTED_BY" and e[2] == claim[0]]
            claim[2] = wrong
            claim[0] = support[2] = identifier("edge", *claim[1:])
            support[0] = identifier("edge", *support[1:])
            with self.subTest(endpoint=wrong), self.assertRaisesRegex(InvalidReceipt, "endpoints"):
                compare(self.direct, bad)

    def test_dangling_cycle_branch_overlap_duplicate_and_depth_fail(self):
        for lines, reason in (
            (["a: see missing."], "unresolved"),
            (["a: see a."], "cycle"),
            (["a: see b.", "b: see a."], "cycle"),
            (["a: see b.", "A: see c.", "b: left.", "c: right."], "ambiguous alias"),
            (["a: see b.", "a: left.", "b: right."], "both redirects and defines"),
            (["a: left.", "A: right."], "ambiguous definition"),
            (["a: see b.", "b: see c.", "c: see d.", "d: final."], "depth"),
        ):
            bad = deepcopy(self.chained)
            forged_graph(bad["releases"]["r1"], lines)
            with self.subTest(lines=lines), self.assertRaisesRegex(InvalidReceipt, reason):
                compare(self.direct, bad)
        bad = deepcopy(self.legacy)
        forged_graph(bad["releases"]["r1"], ["a: see b.", "b: see c.", "c: end."])
        with self.assertRaisesRegex(InvalidReceipt, "unresolved"):
            compare(self.direct, bad)

    def test_v14_cannot_follow_direct_claims_into_another_revision(self):
        bad = deepcopy(self.direct)
        for batch in bad["releases"].values():
            batch["provenance"]["version"] = "1.4"
            forged_graph(batch)
        with self.assertRaisesRegex(InvalidReceipt, "unresolved or cross-revision"):
            compare(self.legacy, bad)

    def test_missing_swapped_or_noncanonical_support_is_rejected(self):
        for fault in ("omit", "swap", "edge-id"):
            bad = deepcopy(self.chained)
            edges = bad["releases"]["r1"]["edges"]
            a, b, _ = [edge for edge in edges if edge[1] == "SUPPORTED_BY"]
            if fault == "omit":
                edges.remove(a)
            elif fault == "swap":
                a[3], b[3] = b[3], a[3]
                for edge in (a, b):
                    edge[0] = identifier("edge", *edge[1:])
            else:
                a[0] = "edge:" + "0" * 64
            with self.subTest(fault=fault), self.assertRaises(InvalidReceipt):
                compare(self.direct, bad)
