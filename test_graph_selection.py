"""Policy checks independent of the frozen benchmark and of first-pass rank."""
from contextlib import nullcontext
import unittest
from unittest.mock import Mock

from retrieval import nlq


PIN = ("lab", "spring", 3)
RULES = {"entry": "glossary", "route": "glossary", "book": "glossary", "hints": "prose"}


def sample(key, quote):
    return {"document": key, "scope": PIN[0], "release": PIN[1], "revision_id": key,
            "quote": quote, "evidence_id": key, "line": 1, "source_unit_id": key}


START = sample("entry", "river key: see moss lane.")
MIDDLE = sample("route", "moss lane: see bench rest.")
END = sample("book", "bench rest: a stop after the ascent.")
PATH = {"steps": ["SEE_ALSO", "SEE_ALSO", "DEFINES"], "rows": [START, MIDDLE, END],
        "seed": {"origin": "hit", "evidence_id": "entry", "rank": 1}}
QUESTION = "How are river keys defined?"


class ScopedSelection(unittest.TestCase):
    def test_inflection_needs_ordered_complete_label(self):
        for q in (QUESTION, "What do river keys signify?", "What is meant by river-key?",
                  "What does a river key stand for?", "What does the river key refer to?"):
            self.assertEqual(nlq.select_scoped(q, [START], [PATH["rows"]], RULES), PATH["rows"])
        for q in ("What does a key river mean?", "Where is the river key?",
                  "What is the price of river keys?", "Define river keys and moss lane.",
                  "Do river keys never open?", "What is the key?", "What is a river keyring?"):
            self.assertEqual(nlq.select_scoped(q, [START], [PATH["rows"]], RULES), [])
        self.assertTrue(nlq.names_label(["berries"], "berry"))
        self.assertTrue(nlq.names_label(["boxes"], "box"))
        self.assertFalse(nlq.names_label(["keys", "red"], "key red"))

    def test_no_shortcut_around_missing_support_or_ambiguity(self):
        echo = sample("hints", "River key indicates a nearby hill.")
        self.assertEqual(nlq.select_scoped("What is a river key?", [START, END, echo], [], RULES), [])
        self.assertEqual(nlq.select_scoped(QUESTION, [START, END], [[MIDDLE, END]], RULES), [])
        second = sample("route", "river keys: see bench rest.")
        self.assertEqual(nlq.select_scoped(QUESTION, [START, second],
                                          [PATH["rows"], [second, END]], RULES), [])
        self.assertEqual(nlq.select_scoped("What is a bench rest?", [END], [], RULES), [END])

    def test_location_requires_an_explicit_place(self):
        where = "Where should I put the yellow flag?"
        for q, valid in (("Put the yellow flag beneath the arch.", True),
                         ("Put the yellow flag near the bridge.", True),
                         ("Wash the yellow flag near the bridge.", False),
                         ("Put the yellow flag aside.", False)):
            row = sample("hints", q)
            self.assertEqual(nlq.select_scoped(where, [row], [], RULES), [row] if valid else [])

    def test_context_lines_and_article_locations_keep_their_source(self):
        wrap = sample("book", "Wrap the brass mask in linen after rehearsal.")
        self.assertEqual(nlq.select_scoped("How should I wrap the brass mask?", [wrap], [], RULES),
                         [wrap])
        for subject in ("The enamel pin", "A tin pin", "An enamel pin"):
            row = sample("book", f"{subject} is inside the cedar case.")
            self.assertEqual(nlq.select_scoped(f"Where is {subject.lower()}?", [row], [], RULES),
                             [row])
        row = sample("hints", "The spare pegs belong in the cloth pouch.")
        question = "Where do the spare pegs belong?"
        self.assertEqual(nlq.select_scoped(question, [row], [], RULES), [row])
        other = sample("book", "Spare pegs belong under the counter.")
        self.assertEqual(nlq.select_scoped(question, [row, other], [], RULES), [])
        for quote in ("Spare pegs belong in the.", "Spare pegs do not belong in the pouch.",
                      "Wash the spare pegs in the pouch.", "Spare pegs belong elsewhere."):
            self.assertEqual(nlq.select_scoped(question, [sample("book", quote)], [], RULES), [])

    def test_markdown_location_requires_both_adjacent_and_authorized_lines(self):
        from di_text import source_unit

        def rows(gap, step="Put it near the bridge."):
            unit = source_unit("guide", None, None, "# Yellow flag" + gap + step)
            return [{**p, "scope": PIN[0], "release": PIN[1], "revision_id": "guide",
                     "document": "hints", "file": "guide.md", "source_unit_id": unit["source_unit_id"]}
                    for p in unit["passages"]]

        where = "Where should I put the yellow flag?"
        for gap in ("\n", "\n\n"):
            pair = rows(gap)
            self.assertEqual(nlq.select_scoped(where, pair[::-1], [], RULES), pair)
        title, step = pair
        for field in ("revision_id", "scope", "release", "source_unit_id", "file", "document"):
            other = "book" if field == "document" else "another"
            self.assertEqual(nlq.select_scoped(where, [dict(title, **{field: other}), step], [], RULES),
                             [], field)
        for gap in ("\n \n", "\n\n\n", "\nAnother instruction.\n"):
            first, *_, last = rows(gap)
            self.assertEqual(nlq.select_scoped(where, [first, last], [], RULES), [])
        for bad in ([title], [step], [dict(title, quote="Yellow flag"), step],
                    rows("\n", "Wash it near the bridge."), rows("\n", "Put it aside."),
                    [title, step, sample("book", "Put the yellow flag under the arch.")]):
            self.assertEqual(nlq.select_scoped(where, bad, [], RULES), [])
        for reopened in (pair, [None, step], [title, None], [title, dict(step, start=0)]):
            repo = self.backend()
            repo.ranked.return_value = pair
            repo.reopen.side_effect = reopened
            answer = nlq.ask(None, where, graph=False, backend=repo)
            self.assertEqual(answer["evidence"], pair if reopened == pair else [])

    def backend(self):
        repo = Mock(cfg={"rules": RULES, "version": "1.5"})
        repo.request.side_effect = lambda *args: nullcontext(PIN)
        repo.ranked.return_value = [{**START, "score": 1, "lanes": {}}]
        repo.paths.return_value = [PATH]
        repo.reopen.side_effect = PATH["rows"]
        return repo

    def test_second_snapshot_covers_every_hop_and_suppresses_entire_result(self):
        from unittest.mock import patch
        with patch.object(nlq, "seed_aliases", return_value=[]):
            repo = self.backend()
            answer = nlq.ask(None, QUESTION, backend=repo)
            self.assertEqual(answer["evidence"], PATH["rows"])
            self.assertEqual(answer["path"], PATH["steps"])
            self.assertEqual(answer["seed"], PATH["seed"])
            self.assertEqual(repo.request.call_count, 2)
            self.assertEqual([c.args[2] for c in repo.reopen.call_args_list],
                             ["entry", "route", "book"])
            for i in range(3):
                for replacement in (None, dict(PATH["rows"][i], start=123)):
                    for search in (True, False):
                        repo = self.backend()
                        rows = list(PATH["rows"])
                        rows[i] = replacement
                        repo.reopen.side_effect = rows
                        result = nlq.ask(None, QUESTION, passages=search, backend=repo)
                        self.assertEqual(result, {"status": "search_results", "passages": [], "paths": []}
                                         if search else {"status": "abstained", "evidence": []})
            repo = self.backend()
            repo.request.side_effect = [nullcontext(PIN), nullcontext(("lab", "spring", 4))]
            self.assertEqual(nlq.ask(None, QUESTION, backend=repo)["evidence"], [])
            repo.reopen.assert_not_called()
