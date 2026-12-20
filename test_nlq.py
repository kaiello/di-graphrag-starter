"""Host checks for extractive policy. Integration uses real pgvector and E5."""
from contextlib import nullcontext
import unittest
from unittest.mock import patch

from retrieval import nlq, search


def row(key, quote):
    return {"evidence_id": key, "quote": quote, "line": 2, "source_unit_id": key,
            "file": "sample.pdf", "revision_id": "a"}


class Selection(unittest.TestCase):
    def test_new_term_and_graph_without_question_lookup(self):
        target = row("t", "guide mark: a stripe painted on the hub.")
        alias = row("r", "index stripe: see guide mark.")
        self.assertEqual(nlq.select("Could you define guide mark?", [target], []), [target])
        q = "What does index stripe mean?"
        self.assertEqual(nlq.select(q, [alias, target], []), [])
        self.assertEqual(nlq.select(q, [alias], [[alias, target]]), [alias, target])
        self.assertEqual(nlq.select("Who patented the guide mark?", [target], []), [])

    def test_redirect_is_directional(self):
        ref = row("r", "index stripe: see guide mark.")
        self.assertEqual(nlq.select("Which term does index-stripe reference?", [ref], []), [ref])
        self.assertEqual(nlq.select("Which term does guide mark reference?", [ref], []), [])

    def test_conflicting_definitions_never_pick_by_rank(self):
        a = row("one", "dial finish: red.")
        b = row("two", "dial finish: green.")
        self.assertEqual(nlq.select("What is dial finish?", [a, b], []), [])
        self.assertEqual(nlq.select("What is dial finish?", [], []), [])
        self.assertEqual(nlq.select("What is dial finish?", [a, a], []), [a])

    def test_heading_cannot_authorize_an_unrelated_instruction(self):
        heading = dict(row("a", "Field check"), line=1)
        step = row("b", "Turn the paper dial until the blue dot appears.")
        q = "How do I perform the field check?"
        self.assertEqual(nlq.select(q, [heading, step], []), [])
        heading["source_unit_id"] = step["source_unit_id"]
        self.assertEqual(nlq.select(q, [heading, step], []), [heading, step])

    def test_invalid_and_stale_preconditions_skip_ranking(self):
        for q in ("", "   ", "x"*513, "a\0b"):
            with self.assertRaises(ValueError):
                nlq.ask(None, q)
        for pin in (None, ("scope", "r2", 3)):
            with patch.object(search, "request", return_value=nullcontext(pin)), \
                    patch.object(search, "ranked", side_effect=AssertionError):
                result = nlq.ask(None, "What is the term?", expect="r1", generation=2)
                self.assertEqual(result, {"status": "abstained", "evidence": []})

    def test_search_output_never_asserts_support_and_fails_closed(self):
        pin = ("scope", "r2", 1)
        hit = row("a", "A passage about a different topic.")
        with patch.object(search, "request", return_value=nullcontext(pin)), \
                patch.object(search, "ranked", return_value=[{**hit, "lanes": {}, "score": 1}]), \
                patch.object(search, "reopen", side_effect=[hit, None]):
            args = dict(graph=False, passages=True)
            result = nlq.ask(None, "Unknown example?", **args)
            self.assertEqual(result["passages"][0]["quote"], hit["quote"])
            self.assertNotIn("answer", result)
            self.assertEqual(nlq.ask(None, "Unknown example?", **args),
                             {"status": "search_results", "passages": [], "paths": []})

    def test_fresh_snapshot_rechecks_the_whole_chain(self):
        pin = ("scope", "r2", 1)
        a, b = row("a", "index stripe: see guide mark."), row("b", "guide mark: a stripe.")
        for current, reopened in [(None, []), (("scope", "r2", 3), []),
                                  (pin, [None, b]), (pin, [a, {**b, "line": 3}])]:
            with patch.object(search, "request", return_value=nullcontext(current)), \
                    patch.object(search, "reopen", side_effect=reopened):
                self.assertFalse(nlq.confirm(None, pin, [a, b]))
