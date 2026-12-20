"""Portable ingest and generation boundaries without model or DB dependencies."""
from contextlib import redirect_stderr, redirect_stdout
from functools import partial
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import MagicMock, patch

from di_text import Rejected, canonical, digest
from portable import pack, pipeline, query

ROOT = Path(__file__).resolve().parent


class InputValidation(unittest.TestCase):
    def test_malformed_json_and_markdown_are_quarantined(self):
        for bad in (b"{bad}", b"\xff\xfe", b'\xef\xbb\xbf{"version":"1.4"}',
                    b'{"v":NaN}', b'{"v":Infinity}'):
            with self.subTest(bad=bad), self.assertRaises(Rejected):
                pack.decode(bad)
        for raw in (b"\x80bad", b"\xef\xbb\xbfhello.\n", b"a\x00b"):
            with self.subTest(raw=raw), self.assertRaises(Rejected):
                list(pack.units({"format": "markdown"}, raw))

    def test_ingest_cli_rejects_invalid_config_and_digest_matched_bad_text(self):
        with TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            work = root / "work"
            (root / "sources").mkdir()
            raw = b"\x80bad"
            (root / "sources" / "care.md").write_bytes(raw)
            item = {"file": "care.md", "format": "markdown", "labels": [],
                    "sha256": digest(raw), "document": "care", "revision": "rev"}
            manifest = canonical({"version": "1.4", "scope": "club", "releases": {"r1": [item]}})
            (root / "mapping.json").write_bytes(canonical(
                {"version": "1.4", "documents": {"care": "prose"}}))
            (root / "grants.json").write_bytes(canonical(
                {"version": "1.4", "releases": {"r1": {role: [] for role in pack.ROLES}}}))
            for data, reason in ((b"{bad}", "invalid JSON"), (manifest, "invalid UTF-8")):
                (root / "manifest.json").write_bytes(data)
                output = StringIO()
                run = partial(pipeline.execute, root=root, work=work)
                with patch.object(pipeline, "execute", run), redirect_stdout(output), \
                        patch.object(sys, "argv", ["pipeline", "ingest", "r1"]):
                    self.assertEqual(pipeline.main(), 2)
                self.assertEqual(json.loads(output.getvalue()),
                                 {"status": "quarantined", "reason": reason})
                self.assertFalse((work / "r1/ingest.json").exists())

    def test_labels_use_the_same_normalized_lines_as_passages(self):
        pages = [(1, ["Page breaks are ignored.\r\nBody.\rPage A-1"])]
        item = {"format": "pdf", "labels": ["A-1"]}
        with patch.object(pack, "native_pages", return_value=pages):
            self.assertEqual(list(pack.units(item, b"")),
                             [(1, "A-1", "Page breaks are ignored.\nBody.\nPage A-1")])
        for label, cell in ((None, "Body.\nPage A-1"), (None, "Body.\rpage A-1"),
                            ("A-1", "Body.\nPage A-1\nPage A-1"),
                            ("A-1", "Body.\r\n Page A-1"), ("A-1", "\nPage A-1\n"),
                            (None, "Body.\nPage A/1"), (None, "Body.\nPage 1 of 2")):
            with self.subTest(cell=cell), self.assertRaises(Rejected), \
                    patch.object(pack, "native_pages", return_value=[(1, [cell])]):
                list(pack.units({"format": "pdf", "labels": [label]}, b""))

    def test_unchanged_markdown_cannot_reopen_a_prior_release_row(self):
        root = ROOT / "examples" / "mica"
        cfg = pack.config(root)
        item = cfg["files"]["notes.md"]
        raw = pack.original(root, item)
        old = next(pack.extract(cfg, "r1", item, raw))
        current = next(pack.extract(cfg, "r2", item, raw))
        self.assertEqual(old["evidence_id"], current["evidence_id"])
        pin = (cfg["scope"], "r2", 2)
        self.assertEqual(pack.verify(cfg, pin, current, root), current)
        with self.assertRaises(Rejected):
            pack.verify(cfg, pin, old, root)


class GenerationBoundary(unittest.TestCase):
    def test_malformed_pins_do_not_reach_workers(self):
        actions = (("ask", "question"), ("search", "words"), ("source", "id", "--expect", "r1"),
                   ("load", "r1"), ("promote", "r1"))
        for action, *args in actions:
            write = action in ("load", "promote")
            main = pipeline.main if write else query.main
            for bad in ["-1", "1_0", "+1", "0"*20, str(2**63)] + ([] if write else ["0"]):
                argv = ["cli", action, *args, "--generation", bad]
                db = MagicMock()
                with self.subTest(action=action, bad=bad), redirect_stderr(StringIO()), \
                        patch.object(sys, "argv", argv), patch.object(pipeline, "execute") as run, \
                        patch.dict(sys.modules, {"psycopg": db}):
                    with self.assertRaises(SystemExit) as exc:
                        main()
                    self.assertEqual(exc.exception.code, 2)
                    run.assert_not_called()
                    db.connect.assert_not_called()

    def test_unpublished_generation_only_applies_to_writes(self):
        for action in ("load", "promote"):
            for value in (0, 2**63 - 1):
                argv = ["cli", action, "r1", "--generation", str(value)]
                with patch.object(sys, "argv", argv), redirect_stdout(StringIO()), \
                        patch.object(pipeline, "execute", return_value={}) as run:
                    pipeline.main()
                    run.assert_called_once_with(action, "r1", value)
        for action, expected in (("ask", {"status": "abstained", "evidence": []}),
                                 ("search", {"status": "search_results", "passages": [], "paths": []})):
            db = MagicMock()
            connection = db.connect.return_value.__enter__.return_value
            connection.execute.return_value.fetchone.return_value = None
            output = StringIO()
            with patch.dict(sys.modules, {"psycopg": db}), redirect_stdout(output), \
                    patch.object(sys, "argv", ["cli", action, "question"]), \
                    patch.object(query.Repository, "ranked", side_effect=AssertionError):
                query.main()
            self.assertEqual(json.loads(output.getvalue()), expected)

    def test_source_needs_both_pins_and_rechecks_the_generation(self):
        for options in (["--expect", "r1"], ["--generation", "2"]):
            with patch.object(sys, "argv", ["cli", "source", "eid", *options]), \
                    redirect_stderr(StringIO()), self.assertRaises(SystemExit) as exc:
                query.main()
            self.assertEqual(exc.exception.code, 2)
        for value in (1, 2**63 - 1):
            argv = ["cli", "source", "eid", "--expect", "r1", "--generation", str(value)]
            db = MagicMock()
            output = StringIO()
            with patch.dict(sys.modules, {"psycopg": db}), redirect_stdout(output), \
                    patch.object(sys, "argv", argv), patch.object(query.Repository, "request") as request, \
                    patch.object(query.Repository, "reopen", side_effect=AssertionError):
                request.return_value.__enter__.return_value = ("scope", "r1", 2)
                query.main()
            self.assertIsNone(json.loads(output.getvalue()))
