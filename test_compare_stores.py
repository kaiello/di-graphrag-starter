"""Compare pack-derived receipt fields without a database or model download."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from compare_stores import compare, InvalidReceipt
from di_text import canonical, digest
from portable import pack
from portable.model import PROFILE_ID


def receipt(scope, *, term=None, note=None, filename="notes.md"):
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
            glossary = item("signals", rel, f"signals-{rel}.md",
                            f"{term} wink: see {term} signal.\n{term} signal: {count} flags.\n")
            releases[rel] = [glossary, notes]
            limited = ["SEE_ALSO", "prose"] if rel == "r1" else ["SEE_ALSO"]
            access[rel] = {"reader": ["*"], "limited": limited, "outsider": []}

        for name, body in (
            ("manifest", {"scope": scope, "releases": releases}),
            ("mapping", {"documents": {"signals": "glossary", "notes": "prose"}}),
            ("grants", {"releases": access}),
        ):
            (root / (name + ".json")).write_bytes(canonical({"version": pack.VERSION, **body}))
        cfg = pack.config(root)
        batches = {}
        for rel in releases:
            projection = pack.project(cfg, rel, root)
            rows = projection["rows"]
            batches[rel] = {"scope": cfg["scope"], "profile_id": PROFILE_ID, "rows": rows,
                            "pairs": [[r["evidence_id"], PROFILE_ID] for r in rows],
                            **pack.graph(cfg, projection)}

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
