"""Validator fixtures only. No language model is loaded by these tests."""
import unittest

from answer import validate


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
