"""No database, encoder or model downloads in the host tests."""
import json
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

import ingest
from retrieval import search


class SearchTests(unittest.TestCase):
    def test_deeper_shared_candidate_wins_before_final_slice(self):
        # Shared B is second in both lists and invisible to a per-lane LIMIT 1.
        pools = {search.LEXICAL: "AB", search.VECTOR: "CB"}
        limits = []

        def execute(statement, args):
            limits.append(args[-1])
            rows = [({"evidence_id": key}, 1.0) for key in pools[statement][:args[-1]]]
            return Mock(fetchall=lambda: rows)

        conn = Mock(execute=execute)
        with patch.object(search, "query_vector", return_value="unused"):
            winners = search.ranked(conn, ("scope", "r2", 1), "fusion", "term", 1)
            self.assertEqual(len(winners), 1)
            hit = winners[0]
            self.assertEqual({lane: data["rank"] for lane, data in hit["lanes"].items()},
                             {"lexical": 2, "vector": 2})
            self.assertEqual(hit["evidence_id"], "B")
            self.assertEqual(hit["score"], 2 / 62)
            results = search.ranked(conn, ("scope", "r2", 1), "fusion", "term", 20)
            self.assertEqual([r["evidence_id"] for r in results], ["B", "A", "C"])
            search.ranked(conn, ("scope", "r2", 1), "lexical", "term", 1)
        self.assertEqual(limits, [4, 4, 80, 80, 1])

    def test_every_empty_result_withholds_pin(self):
        pin = ("scope", "r2", 1)
        for route in ("lexical", "graph", "vector", "fusion"):
            expected = dict(scope=None, release=None, generation=None, evidence=[], path=[], route=route)
            with patch.object(search, "ranked", return_value=[]), patch.object(search, "graph", return_value=[]):
                for current, text in [(None, "example"), (pin, " "), (pin, "unmatched")]:
                    self.assertEqual(search.retrieve(None, current, route, text, 1), expected)

    def test_reopen_rejects_links_at_every_level_before_reading_asset(self):
        root = ingest.ROOT
        name = "mica-r2.pdf"
        for target in (root, root / "manifest.json", root / "input", root / "input" / name):
            for check in ("is_symlink", "is_junction"):
                with self.subTest(path=target, check=check), patch.object(
                        Path, check, lambda path: path == target):
                    with self.assertRaises(ingest.Rejected):
                        ingest.verified_inputs(root)
                    with self.assertRaises(ingest.Rejected):
                        search.verify({"file": name}, ("scope", "r2", 1))


class Requests(unittest.TestCase):
    def test_strict_search_schema(self):
        from retrieval.web import parse
        for body in ({}, {"text": None}, {"text": "  "}, {"text": "x" * 513},
                     {"text": "x", "route": "fusion"}, {"text": "x", "expect": "r3"},
                     {"text": "x", "role": "reader"}, {"text": "x", "scope": "a"},
                     {"text": "x", "k": 0}, {"text": "x", "k": 21}, {"text": "x", "k": True}):
            with self.subTest(body=body), self.assertRaises(ValueError):
                parse("/v1/search", json.dumps(body).encode())
        with self.assertRaises(ValueError):
            parse("/v1/search", b'{"text":"a","text":"b"}')

    def test_evidence_requires_complete_pin_and_id(self):
        from retrieval.web import parse
        pin = {"scope": "scope:" + "1"*64, "release": "r2", "generation": 3,
               "evidence_id": "evidence:" + "2"*64}
        for field in pin:
            bad = dict(pin)
            del bad[field]
            with self.assertRaises(ValueError):
                parse("/v1/evidence", json.dumps(bad).encode())
        for update in ({"evidence_id": "../x"}, {"generation": False}, {"principal": "reader"}):
            with self.assertRaises(ValueError):
                parse("/v1/evidence", json.dumps({**pin, **update}).encode())
