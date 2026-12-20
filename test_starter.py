"""Host checks for the portable starter. Only the Mica pack is used here."""
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import di_text
import ingest
from portable import model, pack, pipeline
import starter

ROOT = Path(__file__).resolve().parent
MICA = ROOT / "examples" / "mica"


class PortabilityTests(unittest.TestCase):
    def test_image_context_contains_only_shared_runtime_inputs(self):
        # Explicitly review new build inputs. No corpus, truth, test or legacy loader.
        approved = {
            "Containerfile.starter", "requirements.txt", "di_text.py",
            "retrieval/__init__.py", "retrieval/assets.py", "retrieval/encoder.py",
            "retrieval/requirements.txt", "retrieval/rank.py", "retrieval/nlq.py",
            "portable/__init__.py", "portable/pack.py", "portable/pipeline.py",
            "portable/model.py", "portable/load.py", "portable/query.py", "portable/schema.sql",
        }
        self.assertCountEqual(starter.CONTEXT, approved)
        for name in starter.CONTEXT:
            self.assertTrue((ROOT / name).is_file(), name)

    def test_mica_matches_every_frozen_v01_span_and_identity(self):
        baseline = ingest.project(ingest.ROOT)
        cfg = pack.config(MICA)
        self.assertEqual(cfg["scope"], baseline["scope_id"])
        for rel in ("r1", "r2"):
            by_id = {}
            for rev in baseline["revisions"]:
                if rev["edition"] != rel and rev["file"] != "notes.md":
                    continue
                for unit in rev["units"]:
                    args = (rev["revision_id"], unit["physical_page"],
                            unit["printed_label"], unit["text"])
                    self.assertEqual(di_text.source_unit(*args), ingest.source_unit(*args))
                    for span in unit["passages"]:
                        by_id[span["evidence_id"]] = {
                            **span, "scope": baseline["scope_id"], "release": rel,
                            "basis": baseline["basis"], "revision": rev["edition"],
                            **{k: rev[k] for k in ("document", "document_id", "revision_id",
                                                   "file", "raw_sha256")},
                            **{k: unit[k] for k in ("physical_page", "printed_label",
                                                    "source_unit_id", "text_sha256")},
                        }
            rows = pack.project(cfg, rel, MICA)["rows"]
            graph = pack.graph(cfg, {"rows": rows, "release": rel})
            self.assertCountEqual([(src, dst) for _, kind, src, dst in graph["edges"]
                                   if kind == "HAS_PASSAGE"],
                                  [(r["revision_id"], r["passage_id"]) for r in by_id.values()])
            self.assertCountEqual([r["evidence_id"] for r in rows], by_id.keys())
            for row in rows:
                expected = by_id[row["evidence_id"]]
                self.assertEqual({k: row[k] for k in expected}, expected)

    def test_reopening_checks_original_and_complete_locator(self):
        cfg = pack.config(MICA)
        pin = (cfg["scope"], "r2", 1)
        rows = pack.project(cfg, "r2", MICA)["rows"]
        target = next(r for r in rows if r["quote"].startswith("sensor offset:"))
        self.assertEqual(pack.verify(cfg, pin, target, MICA), target)
        for key, bad in (("physical_page", 2), ("printed_label", "A-1"), ("line", 1),
                         ("start", target["start"] + 1), ("source", "sources/mica-r1.pdf#page=2"),
                         ("quote", target["quote"][1:]), ("release", "r1")):
            with self.subTest(key=key), self.assertRaises(di_text.Rejected):
                pack.verify(cfg, pin, {**target, key: bad}, MICA)

    def test_ambiguous_malformed_unresolved_and_cross_revision_links(self):
        cfg = pack.config(MICA)
        rows = pack.project(cfg, "r2", MICA)["rows"]
        ref = next(r for r in rows if r["quote"].startswith("indicator drift:"))
        target = next(r for r in rows if r["quote"].startswith("sensor offset:"))
        old = next(r for r in pack.project(cfg, "r1", MICA)["rows"]
                   if r["quote"] == target["quote"])
        for invalid in ([ref], [ref, old], [ref, target, {**ref, "quote": "Indicator DRIFT: see sensor offset."}],
                        [{**ref, "quote": "indicator drift: see ."}],
                        [{**ref, "quote": "indicator drift: see sensor offset"}]):
            with self.subTest(rows=[r["quote"] for r in invalid]), self.assertRaises(di_text.Rejected):
                pack.graph(cfg, {"rows": invalid, "release": "r2"})


class InputTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name) / "pack"
        shutil.copytree(MICA, self.root)
        self.sources = self.root / "sources"

    def reject_before_parsing(self):
        with patch.object(pack, "extract", side_effect=AssertionError("parsed unverified bytes")):
            with self.assertRaises(di_text.Rejected):
                pack.project(pack.config(self.root), "r1", self.root)

    def test_missing_or_extra_file_in_other_release(self):
        (self.sources / "extra.md").write_bytes(b"extra")
        self.reject_before_parsing()
        (self.sources / "extra.md").unlink()
        (self.sources / "mica-r2.pdf").unlink()
        self.reject_before_parsing()

    def test_truncated_then_swapped_pdfs(self):
        a, b = self.sources / "mica-r1.pdf", self.sources / "mica-r2.pdf"
        first, second = a.read_bytes(), b.read_bytes()
        b.write_bytes(second[:-1])
        self.reject_before_parsing()
        a.write_bytes(second)
        b.write_bytes(first)
        self.reject_before_parsing()

    def test_reject_invalid_or_ambiguous_configuration(self):
        for file, path, value in (
            ("manifest", ("scope",), "../outside"),
            ("manifest", ("releases", "r1", 0, "file"), "../outside.pdf"),
            ("manifest", ("releases", "r1", 0, "sha256"), "bad"),
            ("manifest", ("releases", "r2", 0, "revision"), "r1"),
            ("manifest", ("releases", "r1", 1, "document"), "mica-vane"),
            ("mapping", ("documents", "mica-vane"), "unknown"),
            ("mapping", ("documents",), {"mica-vane": "glossary"}),
            ("grants", ("releases", "r2", "anyone"), ["*"]),
            ("grants", ("releases", "r1", "limited"), ["*", "prose"]),
            ("grants", ("releases", "r1", "reader"), ["other"]),
            ("grants", ("releases", "r1", "limited"), ["prose", "prose"]),
        ):
            with self.subTest(path=path, value=value):
                name = file + ".json"
                data = obj = json.loads((MICA / name).read_bytes())
                for k in path[:-1]:
                    obj = obj[k]
                obj[path[-1]] = value
                (self.root / name).write_bytes(di_text.canonical(data))
                self.reject_before_parsing()
                shutil.copyfile(MICA / name, self.root / name)
        with self.assertRaisesRegex(di_text.Rejected, "duplicate key"):
            pack.decode(b'{"reader":[],"reader":["*"]}')


class HandoffTests(unittest.TestCase):
    def test_rehashing_forged_stages_cannot_authorize_load(self):
        # Stub only the expensive encoder. Validation must fail before importing the DB loader.
        def vectors(projection):
            return {"profile": model.PROFILE, "profile_id": model.PROFILE_ID,
                    "vectors": [[r["evidence_id"], model.PROFILE_ID, [1.0] + [0.0] * 383]
                                for r in projection["rows"]]}

        with TemporaryDirectory(dir=ROOT) as tmp, patch.object(model, "embed", vectors):
            work = Path(tmp)
            for stage in ("ingest", "graph", "embed"):
                pipeline.execute(stage, "r1", None, MICA, work)
            for stage, mutate in (
                ("ingest", lambda p: p["rows"][0].update(start=777)),
                ("graph", lambda p: p["edges"].pop()),
                ("graph", lambda p: p["permits"].append(["outsider", p["permits"][0][1]])),
                ("embed", lambda p: p["profile"].update(dimensions=128)),
                ("embed", lambda p: p["vectors"].pop()),
            ):
                with self.subTest(stage=stage):
                    path = work / "r1" / (stage + ".json")
                    original = path.read_bytes()
                    data = json.loads(original)
                    mutate(data["payload"])
                    pipeline.save(path, pipeline.envelope(stage, data["payload"], data["parent"]))
                    with self.assertRaisesRegex(di_text.Rejected, stage + " mismatch"):
                        pipeline.execute("load", "r1", 0, MICA, work)
                    path.write_bytes(original)
