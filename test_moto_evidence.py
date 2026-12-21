"""Re-extract synthetic Markdown while mocking only object I/O and the reader."""
from dataclasses import asdict, replace
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, call

from di_text import digest, identifier
from moto_evidence import Evidence, Pin, materialize, upload
from moto_local import LocalError, Store
from portable import pack


class CitationChecks(unittest.TestCase):
    def setUp(self):
        self.raw = b"dawn call: see sail signal.\nsail signal: two blue flags.\n"
        item = {"file": "calls-r1.md", "document": "calls", "revision": "r1",
                "format": "markdown", "labels": [], "sha256": digest(self.raw)}
        scope = identifier("scope", "sailing")
        self.cfg = {"scope": scope, "files": {item["file"]: item},
                    "releases": {"r1": [item], "r2": [item]}}
        self.rows = list(pack.extract(self.cfg, "r1", item, self.raw))
        self.answer = {"status": "answered", "scope": scope, "release": "r1", "generation": 3,
                       "path": ["SEE_ALSO", "DEFINES"], "evidence": self.rows,
                       "answer": self.rows[1]["quote"], "answer_evidence_id": self.rows[1]["evidence_id"]}
        self.pin = Pin("di-briar-1234", "calls.md", "3915002c-50c2-4313-b8b5-607e05aa1c62",
                       item["sha256"])
        self.pins = {item["file"]: self.pin}
        self.store, self.query = Mock(bucket=self.pin.bucket), Mock()
        self.store.get.return_value = self.raw
        self.reader = Evidence(self.store, self.cfg, self.pins, self.query)

    def ask(self, *reopens):
        self.query.side_effect = [self.answer, *reopens]
        return self.reader.ask("What does dawn call mean?", "r1", 3)

    def test_exact_version_and_both_rows_authorized_twice_at_rollback_pin(self):
        actual = self.ask(*self.rows, *self.rows)
        expected = [dict(r, object=asdict(self.pin)) for r in self.rows]
        self.assertEqual(actual, dict(self.answer, evidence=expected))
        checks = [call("source", row["evidence_id"], "--expect", "r1", "--generation", "3")
                  for row in self.rows]
        self.assertEqual(self.query.call_args_list[1:], checks * 2)
        self.assertEqual(self.store.get.call_args_list,
                         [call("calls.md", self.pin.version_id, digest(self.raw))] * 2)

    def test_second_row_denied_before_any_read(self):
        self.assertEqual(self.ask(self.rows[0], None), {"status": "abstained", "evidence": []})
        self.store.get.assert_not_called()

    def test_final_grant_or_generation_change_withholds_whole_answer(self):
        for final in ([self.rows[0], None], [None, None], [dict(self.rows[0], release="r2"), self.rows[1]]):
            with self.subTest(final_release=final[0] and final[0]["release"]):
                self.assertEqual(self.ask(*self.rows, *final), {"status": "abstained", "evidence": []})

    def test_second_read_failure_does_not_return_first_row_or_retry(self):
        self.store.get.side_effect = [self.raw, LocalError("object_http_404")]
        with self.assertRaisesRegex(LocalError, "object_http_404"):
            self.ask(*self.rows)
        self.assertEqual(self.store.get.call_count, 2)

    def test_matching_worker_rows_cannot_override_original_locator(self):
        self.rows[1]["start"] += 1
        with self.assertRaisesRegex(LocalError, "source_mismatch"):
            self.ask(*self.rows)

    def test_source_must_still_match_prior_answer_before_fetch(self):
        with self.assertRaisesRegex(LocalError, "changed_evidence"):
            self.ask(self.rows[0], dict(self.rows[1], line=3))
        self.store.get.assert_not_called()

    def test_out_of_scope_or_previous_release_even_for_same_markdown(self):
        for change in ({"scope": identifier("scope", "elsewhere")}, {"release": "r2"}):
            with self.subTest(change=change), self.assertRaisesRegex(LocalError, "unbound_evidence"):
                self.query.side_effect = [self.rows[0], dict(self.rows[1], **change)]
                self.reader.reopen("r1", 3, [r["evidence_id"] for r in self.rows])
        self.store.get.assert_not_called()

    def test_missing_or_unrelated_binding_is_rejected_before_get(self):
        for bad in (None, replace(self.pin, key="other.md"), replace(self.pin, bucket="di-briar-9876"),
                    replace(self.pin, sha256=digest(b"other bytes"))):
            self.pins.clear()
            if bad:
                self.pins["calls-r1.md"] = bad
            with self.subTest(pin=bad), self.assertRaisesRegex(LocalError, "invalid_object_binding"):
                self.ask(*self.rows)
        self.store.get.assert_not_called()


class StagingChecks(unittest.TestCase):
    def test_wrong_version_bytes_never_use_the_good_local_pack(self):
        source = Path(__file__).resolve().parent / "examples/briar"
        cfg = pack.config(source)
        store = Store("http://127.0.0.1:56147", "di-briar-1234")
        version = "3915002c-50c2-4313-b8b5-607e05aa1c62"
        item = cfg["files"]["briar-r1.pdf"]
        pins = {item["file"]: Pin(store.bucket, "stage-calls.pdf", version, item["sha256"])}
        newer = pack.original(source, cfg["files"]["briar-r2.pdf"])
        # The response claims the old version but actually contains the newer PDF.
        store._request = Mock(return_value=(version, newer))
        with TemporaryDirectory() as target:
            with self.assertRaisesRegex(LocalError, "object_digest_mismatch"):
                materialize(store, cfg, pins, source, Path(target))
            self.assertEqual(list(Path(target).iterdir()), [])
        store._request.assert_called_once()

    def test_explicit_upload_order_handles_reversed_manifest_and_reused_files(self):
        source = Path(__file__).resolve().parent / "examples/briar"
        cfg = pack.config(source)
        # Release keys can be arbitrary. Neither JSON nor lexical order defines latest.
        first, second = cfg["releases"]["r1"], cfg["releases"]["r2"]
        cfg["releases"] = {"april": second, "march": first}
        store = Mock(bucket="di-briar-1234")
        store.put.side_effect = ["first", "shared", "second"]
        pins = upload(store, cfg, source, order=("march", "april"))
        store.create.assert_called_once_with()
        self.assertEqual(store.put.call_args_list, [
            call("stage-calls.pdf", pack.original(source, first[0])),
            call("prop-care.md", pack.original(source, first[1])),
            call("stage-calls.pdf", pack.original(source, second[0])),
        ])
        self.assertEqual(set(pins), set(cfg["files"]))
        self.assertEqual(pins["briar-r2.pdf"].version_id, "second")

    def test_upload_rejects_incomplete_duplicate_or_unknown_releases_before_store(self):
        source = Path(__file__).resolve().parent / "examples/briar"
        cfg = pack.config(source)
        store = Mock()
        for order in (("r1",), ("r1", "r1", "r2"), ("r1", "r3"), {"r1", "r2"}):
            with self.subTest(order=order), self.assertRaisesRegex(LocalError, "release_order"):
                upload(store, cfg, source, order=order)
        self.assertEqual(store.mock_calls, [])

    def test_all_config_digests_checked_before_any_stage_writes(self):
        source = Path(__file__).resolve().parent / "examples/briar"
        cfg = pack.config(source)
        store = Mock(bucket="di-briar-1234")
        pins = upload(store, cfg, source, order=("r1", "r2"))
        for changed in ("manifest", "mapping", "grants"):
            with self.subTest(field=changed), TemporaryDirectory() as directory:
                bad = dict(cfg, inputs={**cfg["inputs"], changed: digest(b"altered")})
                missing = dict(cfg, inputs={k: v for k, v in cfg["inputs"].items() if k != changed})
                target = Path(directory)
                for invalid in (bad, missing):
                    with self.assertRaisesRegex(LocalError, "config_changed"):
                        materialize(store, invalid, pins, source, target)
                    self.assertEqual(list(target.iterdir()), [])
        store.get.assert_not_called()
