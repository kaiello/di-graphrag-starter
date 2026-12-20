"""Validator fixtures only. No language model is loaded by these tests."""
import unittest
from unittest.mock import Mock, patch
from contextlib import redirect_stdout
from io import StringIO
import json

import demo

from answer import ask, parse, validate


class CitationChecks(unittest.TestCase):
    def setUp(self):
        self.row = {"release": "r2", "revision_id": "rev2", "evidence_id": "example",
                    "physical_page": 3, "printed_label": "A-2", "start": 9, "end": 70,
                    "quote": "sensor offset: the reading shown when the vane rests at zero."}
        self.result = {"release": "r2", "evidence": [self.row]}
        self.exact = "[E1] " + self.row["quote"]

    def test_match_and_withholding(self):
        check = validate(self.exact, self.result, self.row)
        self.assertEqual(check["citation"]["evidence_id"], "example")
        empty = {"release": None, "evidence": []}
        self.assertEqual(validate("ABSTAIN", empty, None)["status"], "abstained")
        self.assertEqual(validate(self.exact, empty, None)["status"], "rejected")

    def test_false_citations_and_changed_locator_are_rejected(self):
        for text in ("[E2] " + self.row["quote"], self.exact + " more",
                     self.exact + " [E1]", "[E1] made up", "ABSTAIN"):
            self.assertEqual(validate(text, self.result, self.row)["status"], "rejected")
        for change in ({"release": "r1"}, {"start": 10}, {"physical_page": 2},
                       {"evidence_id": "other"}, {"revision_id": "wrong"}):
            actual = validate(self.exact, self.result, {**self.row, **change})
            self.assertEqual(actual["status"], "rejected")

    def test_labels_are_bounded_and_one_based(self):
        rows = [{**self.row, "evidence_id": str(i)} for i in range(1, 21)]
        result = {**self.result, "evidence": rows}
        for index in (1, 10, 20):
            self.assertEqual(parse(f"[E{index}] " + self.row["quote"], result), rows[index-1])
        for bad in ("0", "01", "21", "9" * 5000):
            self.assertIsNone(parse(f"[E{bad}] " + self.row["quote"], result))
        self.assertIsNone(parse("[E2] " + self.row["quote"], self.result))

    def test_authentic_quote_is_not_necessarily_an_answer(self):
        other = {**self.row, "quote": "indicator drift: see sensor offset."}
        result = {**self.result, "evidence": [other]}
        copied = "[E1] " + other["quote"]
        self.assertEqual(validate(copied, result, other)["status"], "verified")
        check = validate(copied, result, other, predicate=lambda row: row == self.row)
        self.assertEqual(check["status"], "rejected")

    def test_cli_abstains_before_initializing_qwen_or_opening_a_source(self):
        redirect = {**self.row, "quote": "indicator drift: see sensor offset."}
        cases = [({"release": None, "evidence": []}, "no_verified_evidence"),
                 ({"release": "r2", "evidence": []}, "no_verified_evidence"),
                 ({"release": "r2", "evidence": [redirect]}, "insufficient_support")]
        for result, reason in cases:
            with self.subTest(reason=reason), patch("answer.runtime") as factory, \
                    patch("demo.query", return_value=result) as query, redirect_stdout(StringIO()) as out:
                demo.main(["ask", "r2"])
                response = json.loads(out.getvalue())
                self.assertEqual(response["retrieval"], result)
                self.assertEqual(response["validation"], {"status": "abstained", "reason": reason})
                self.assertFalse(response["model_called"])
                for field in ("prompt", "raw", "usage"):
                    self.assertIsNone(response[field])
                factory.assert_not_called()
                query.assert_called_once_with("search", "fusion", "sensor offset",
                                              "--k", "2", "--expect", "r2")

    def test_answer_checks_reopened_row_and_rejects_fabrication(self):
        ranked = {**self.row, "lanes": {}, "score": 1}
        result = {**self.result, "evidence": [ranked]}
        for raw, source, status in (
            (self.exact, self.row, "verified"),
            (self.exact, {**self.row, "physical_page": 2}, "rejected"),
            (self.exact, None, "rejected"),
            ("[E1] fabricated", None, "rejected"),
        ):
            with self.subTest(raw=raw, source=source):
                factory = Mock()
                factory.return_value.create_completion.return_value = {
                    "choices": [{"text": raw}], "usage": {}}
                query = Mock(side_effect=[result, source])
                response = ask(query, factory, "r2")
                self.assertTrue(response["model_called"])
                self.assertEqual(response["validation"]["status"], status)
                factory.assert_called_once_with()
                if raw == self.exact:
                    query.assert_called_with("source", "r2", self.row["evidence_id"])
                else:
                    self.assertEqual(query.call_count, 1)

    def test_model_cannot_substitute_a_verified_redirect(self):
        redirect = {**self.row, "evidence_id": "ref", "quote": "indicator drift: see sensor offset."}
        result = {**self.result, "evidence": [self.row, redirect]}
        factory = Mock()
        factory.return_value.create_completion.return_value = {
            "choices": [{"text": "[E2] " + redirect["quote"]}], "usage": {}}
        reply = ask(Mock(side_effect=[result, redirect]), factory, "r2")
        self.assertEqual(reply["validation"], {"status": "rejected"})

    def test_failures_are_not_abstentions(self):
        factory = Mock()
        with self.assertRaisesRegex(OSError, "database"):
            ask(Mock(side_effect=OSError("database")), factory, "r2")
        with self.assertRaises(ValueError):
            ask(Mock(return_value=self.result), factory, "r1")
        factory.assert_not_called()
        with self.assertRaisesRegex(OSError, "runtime"):
            ask(Mock(return_value=self.result), Mock(side_effect=OSError("runtime")), "r2")
        factory.return_value.create_completion.return_value = {
            "choices": [{"text": self.exact}], "usage": {}}
        with self.assertRaisesRegex(OSError, "source"):
            ask(Mock(side_effect=[self.result, OSError("source")]), factory, "r2")
