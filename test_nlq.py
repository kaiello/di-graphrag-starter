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

    def test_how_skips_punctuation_without_losing_the_valid_step(self):
        step = row("step", "Turn the paper dial.")
        for symbol in ("...", "---", " . . ."):
            self.assertEqual(nlq.select("How do I turn the dial?",
                                         [row("s", symbol), step], []), [step])

    def test_alias_boundaries_and_graph_key(self):
        pin = ("scope", "r2", 1)
        for question in ("Define SELF-check", "How about self_check?", "self / check"):
            with patch.object(nlq, "visible_aliases", return_value=iter(["SELF-Check"])), \
                    patch.object(search, "graph", return_value=["pair"]) as graph:
                self.assertEqual(nlq.expand(None, pin, question), [["pair"]])
                graph.assert_called_once_with(None, pin, "SELF-Check")
        for question in ("myself check", "self checklist", "check self", "self and check"):
            with patch.object(nlq, "visible_aliases", return_value=iter(["self-check", "..."])), \
                    patch.object(search, "graph", side_effect=AssertionError):
                self.assertEqual(nlq.expand(None, pin, question), [])
        ref = row("r", "self-check: see guide mark.")
        self.assertEqual(nlq.select("Which term does check self reference?", [ref], []), [])

    def test_normalized_alias_collision_and_overflow_withhold_traversal(self):
        pin = ("scope", "r2", 1)
        four = ["one", "two", "three", "four"]
        with patch.object(nlq, "visible_aliases", return_value=iter(four)):
            self.assertEqual(nlq.seed_aliases(None, pin, "one two three four"), four)
        with patch.object(nlq, "visible_aliases", return_value=iter(["Straße-Test"])):
            self.assertEqual(nlq.seed_aliases(None, pin, "STRASSE test"), ["Straße-Test"])
        for names in (["self-check", "self/check"], ["one", "two", "three", "four", "five"]):
            with patch.object(nlq, "visible_aliases", return_value=iter(names)), \
                    patch.object(search, "graph", side_effect=AssertionError):
                self.assertEqual(nlq.expand(None, pin, "self check one two three four five"), [])

    def test_keyword_budget_prioritizes_length_then_lexical_order(self):
        terms = [f"aa{i:02d}" for i in range(35)]
        pin = ("scope", "r2", 1)
        for order in (terms, reversed(terms)):
            question = " ".join([*order, "the", "indicator", "drift", "drift", "vane", "id"])
            with patch.object(search, "request", return_value=nullcontext(pin)), \
                    patch.object(search, "ranked", return_value=[]) as ranked:
                nlq.ask(None, question, graph=False)
                keys = ranked.call_args.kwargs["keywords"]
                self.assertEqual(keys, ["indicator", "drift", *terms[:30]])
                self.assertEqual(len(keys), 32)
                self.assertNotIn("vane", keys)  # Length cannot guarantee retention.

    def test_split_guard_uses_ordered_tokens_and_keeps_all_cases(self):
        from nlq_eval import check_splits
        dev = [("Define SELF-check?", "definition")]
        held = [["  define   self_CHECK! ", "definition"]]
        with self.assertRaisesRegex(ValueError, "overlap"):
            check_splits(dev, held)
        self.assertEqual(len(held), 1)
        check_splits(dev, [["Define check self?", None]])
