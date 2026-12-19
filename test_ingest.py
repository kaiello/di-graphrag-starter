"""Exercise the actual frozen inventory, with isolated copies for corruption tests."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import ingest

ROOT = Path(__file__).parent / "fixtures"


class InventoryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory(dir=".")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "fixtures"
        self.inputs = self.root / "input"
        self.inputs.mkdir(parents=True)
        shutil.copyfile(ROOT / "manifest.json", self.root / "manifest.json")
        for name in ("mica-r1.pdf", "mica-r2.pdf", "notes.md"):
            shutil.copyfile(ROOT / "input" / name, self.inputs / name)

    def reject_before_parse(self, reason):
        out, err = StringIO(), StringIO()
        with patch("ingest.pdf_units", side_effect=AssertionError("early parse")):
            with redirect_stdout(out), redirect_stderr(err):
                status = ingest.main(self.root)
        self.assertNotEqual(status, 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn(reason, err.getvalue())

    def test_missing(self):
        (self.inputs / "notes.md").unlink()
        self.reject_before_parse("inventory")

    def test_extra(self):
        (self.inputs / "extra.md").write_bytes(b"unexpected")
        self.reject_before_parse("inventory")

    def test_truncated_last_pdf(self):
        pdf = self.inputs / "mica-r2.pdf"
        pdf.write_bytes(pdf.read_bytes()[:-1])
        self.reject_before_parse("digest")

    def test_swapped(self):
        a, b = self.inputs / "mica-r1.pdf", self.inputs / "mica-r2.pdf"
        first, second = a.read_bytes(), b.read_bytes()
        a.write_bytes(second)
        b.write_bytes(first)
        self.reject_before_parse("digest")

    def test_markdown_raw_bytes_checked_before_normalization(self):
        path = self.inputs / "notes.md"
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
        self.reject_before_parse("digest")

    def test_changed_manifest(self):
        (self.root / "manifest.json").write_bytes(b"{}")
        self.reject_before_parse("manifest")


class LocatorTests(unittest.TestCase):
    def test_wrong_or_missing_physical_page_fails_closed(self):
        for ordinals in ([1], [2, 1], [1, 1], [1, 3], [1, None], [1, 2, 3], [True, 2], [1, 2.0]):
            with self.subTest(ordinals=ordinals), self.assertRaises(ingest.Rejected):
                ingest.check_ordinals(ordinals, 2)

    def test_label_is_explicit_and_must_match(self):
        self.assertIsNone(ingest.printed_label(["Unnumbered"], None))
        for lines in (["Body"], ["Page A-1", "Page A-2"], ["Page A-2"], ["A-1"]):
            with self.subTest(lines=lines), self.assertRaises(ingest.Rejected):
                ingest.printed_label(lines, "A-1")

    def test_unexpected_page_text_is_rejected(self):
        name = "mica-r1.pdf"
        raw = (ROOT / "input" / name).read_bytes()
        pages = json.loads((ROOT / "manifest.json").read_bytes())["files"][name]["pages"]
        pages[1]["text_sha256"] = pages[0]["text_sha256"]
        with self.assertRaisesRegex(ingest.Rejected, "physical page 2"):
            ingest.pdf_units(raw, pages)

    def test_normalization_is_narrow(self):
        self.assertEqual(ingest.normalize("e\u0301 \r\nx\ry  "), "é \nx\ny  ")


class ReplayTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.first = ingest.project(ROOT)
        cls.revisions = cls.first["revisions"]

    def test_parser_failure_quarantines_without_a_manifest(self):
        with patch("docling_parse.pdf_parser.DoclingPdfParser.load", side_effect=KeyError("pages")):
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertNotEqual(ingest.main(ROOT), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertEqual(json.loads(err.getvalue())["status"], "quarantined")

    def test_real_docling_replay(self):
        self.assertEqual(ingest.canonical(self.first), ingest.canonical(ingest.project(ROOT)))
        self.assertEqual(len(self.revisions), 3)
        self.assertEqual(
            sha256(ingest.canonical(self.first)).hexdigest(),
            "82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d",
        )
        self.assertNotIn("run_id", ingest.canonical(self.first).decode())

    def test_manual_moves_but_reference_stays(self):
        first, second, _ = self.revisions
        self.assertEqual(first["document_id"], second["document_id"])
        self.assertNotEqual(first["revision_id"], second["revision_id"])
        self.assertNotEqual(first["raw_sha256"], second["raw_sha256"])
        for revision, page, label in ((first, 2, "A-1"), (second, 3, "A-2")):
            units = revision["units"]
            self.assertEqual([u["physical_page"] for u in units], list(range(1, page + 1)))
            self.assertIsNone(units[0]["printed_label"])
            self.assertIn("indicator drift: see sensor offset.", units[0]["text"])
            hits = [(u["physical_page"], u["printed_label"]) for u in units
                    if "sensor offset: the reading" in u["text"]]
            self.assertEqual(hits, [(page, label)])

    def test_every_evidence_span_reopens_and_ids_do_not_collide(self):
        ids = set()
        for rev in self.revisions:
            raw = (ROOT / "input" / rev["file"]).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(), rev["raw_sha256"])
            for unit in rev["units"]:
                text = unit["text"]
                self.assertEqual(sha256(text.encode()).hexdigest(), unit["text_sha256"])
                self.assertNotIn(unit["source_unit_id"], ids)
                ids.add(unit["source_unit_id"])
                self.assertTrue(unit["passages"])
                for span in unit["passages"]:
                    self.assertEqual(text[span["start"]:span["end"]], span["quote"])
                    line = text[:span["start"]].count("\n") + 1
                    self.assertEqual(span["line"], line)
                    for key in ("passage_id", "evidence_id"):
                        self.assertNotIn(span[key], ids)
                        ids.add(span[key])

    def test_markdown_uses_lines_without_page_numbers(self):
        note, = self.revisions[2]["units"]
        self.assertIsNone(note["physical_page"])
        self.assertIsNone(note["printed_label"])
        self.assertEqual([p["line"] for p in note["passages"]], [1, 3, 4])

    def test_partial_extraction_rejected(self):
        with patch("ingest.pdf_units", side_effect=ingest.Rejected("bad page")):
            out, err = StringIO(), StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                self.assertNotEqual(ingest.main(ROOT), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertIn("bad page", err.getvalue())

    def test_smoke_compares_reruns_and_reports_run_separately(self):
        out, err = StringIO(), StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            self.assertEqual(ingest.main(ROOT, smoke=True), 0)
        report = json.loads(out.getvalue())
        metadata = json.loads(err.getvalue())
        self.assertTrue(metadata["run_id"])
        self.assertEqual(report["passes"], 2)
        self.assertEqual(report["manifest_sha256"], sha256(ingest.canonical(self.first)).hexdigest())
        self.assertEqual(report["targets"], [["r1", 2, "A-1"], ["r2", 3, "A-2"]])

    def test_smoke_rejects_divergent_replays(self):
        out, err = StringIO(), StringIO()
        with patch("ingest.project", side_effect=[self.first, {}]):
            with redirect_stdout(out), redirect_stderr(err):
                self.assertNotEqual(ingest.main(ROOT, smoke=True), 0)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("replay", err.getvalue())
