"""Host checks for validating returned SQL paths. Live traversal needs PostgreSQL."""
import unittest
from unittest.mock import Mock

from di_text import Rejected
from portable import pack, query

PIN = ("test-scope", "edition", 8)


def hop(doc, quote):
    row = {"document": doc, "revision_id": "rev-" + doc, "evidence_id": doc,
           "passage_id": "p-" + doc, "scope": PIN[0], "release": PIN[1], "quote": quote}
    kind, (src, dst) = pack.links(row, "glossary", "1.5")
    return [kind, src, dst, row]


class PathValidation(unittest.TestCase):
    def setUp(self):
        self.repo = query.Repository()
        self.repo.cfg = {"version": "1.5", "rules": dict.fromkeys(("a", "b", "c"), "glossary")}
        self.db = Mock()
        self.chain = [hop("a", "vine stripe: see oak stripe."),
                      hop("b", "oak stripe: see gold leaf."),
                      hop("c", "gold leaf: a badge sewn on the jacket.")]
        self.hits = [self.chain[i][-1] for i in (2, 1, 0)]

    def test_ranked_and_literal_seeds_are_distinct_and_ordered(self):
        self.db.execute.return_value.fetchall.return_value = [
            (self.chain[1:],), (self.chain,), (self.chain[2:],)]
        paths = self.repo.paths(self.db, PIN, ["vine stripe"], self.hits)
        self.assertEqual(self.db.execute.call_args.args[1], (*PIN, ["vine stripe"], ["c", "b", "a"]))
        self.assertEqual([path["seed"] for path in paths], [
            {"origin": "literal", "rank": 3, "evidence_id": "a"},
            {"origin": "hit", "rank": 1, "evidence_id": "c"},
            {"origin": "hit", "rank": 2, "evidence_id": "b"}])
        self.assertEqual(paths[0]["rows"], self.hits[::-1])
        self.assertEqual(paths[0]["steps"], ["SEE_ALSO", "SEE_ALSO", "DEFINES"])
        self.assertEqual(paths[1]["steps"], ["DEFINES"])
        self.assertEqual(paths[2]["steps"], ["SEE_ALSO", "DEFINES"])

    def test_unverified_or_incomplete_chain_fails_closed(self):
        a, b, c = self.chain
        for path in ([a, c], [a, b], [a, [b[0], "wrong", *b[2:]], c],
                     [a, b, [*c[:-1], dict(c[-1], release="stale")]],
                     [a, [*b[:-1], dict(b[-1], scope="other")], c]):
            with self.subTest(path=path), self.assertRaises(Rejected):
                self.db.execute.return_value.fetchall.return_value = [(path,)]
                self.repo.paths(self.db, PIN, [], self.hits)
        self.db.execute.return_value.fetchall.return_value = [(self.chain,), (self.chain,)]
        with self.assertRaisesRegex(Rejected, "ambiguous graph path"):
            self.repo.paths(self.db, PIN, [], self.hits)

    def test_legacy_hits_do_not_seed_and_input_is_bounded(self):
        self.repo.cfg["version"] = "1.4"
        self.assertEqual(self.repo.paths(self.db, PIN, [], self.hits), [])
        self.repo.cfg["version"] = "1.5"
        with self.assertRaisesRegex(Rejected, "seed limit"):
            self.repo.paths(self.db, PIN, [], self.hits * 2)
        self.db.execute.assert_not_called()
