"""Operator-side controls. No live model, database or test question disclosure."""
from copy import deepcopy
import json
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from di_text import Rejected, canonical
import eval_graph as evaluate


class LanternControls(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        _, cls.rows, splits = evaluate.frozen(evaluate.starter.BASE)
        cls.dev = splits["dev"]

    def setUp(self):
        self.catalog = evaluate.visible_rows(self.rows, "reader")
        self.case = next(c for c in self.dev if c["id"] == "dev-03")
        self.chain = [next(r for r in self.rows if all(r[k] == v for k, v in span.items()))
                      for span in self.case["support"]]
        self.hits = [self.chain[0]] + [r for r in self.rows if r["file"] == "setup.md"][:4]
        self.pin = {"scope": self.hits[0]["scope"], "release": "r1", "generation": 1}
        self.path = {"rows": self.chain, "steps": ["SEE_ALSO", "SEE_ALSO", "DEFINES"],
                     "seed": {"origin": "hit", "evidence_id": self.hits[0]["evidence_id"], "rank": 1}}
        answer = {**self.pin, "status": "answered", "answer": self.chain[-1]["quote"],
                  "answer_evidence_id": self.chain[-1]["evidence_id"], "evidence": self.chain,
                  "path": self.path["steps"], "seed": self.path["seed"]}
        search = {**self.pin, "status": "search_results", "passages": self.hits, "paths": []}
        self.modes = {m: [deepcopy(search), evaluate.EMPTY] for m in evaluate.MODES}
        self.modes["full"] = [{**search, "paths": [self.path]}, answer]

    def report(self):
        return evaluate.score("dev", [(self.case, self.modes, self.catalog)])

    def test_frozen_inventory_and_normalized_split_overlap(self):
        with TemporaryDirectory() as tmp, patch("eval_graph.pack.read", return_value=b"changed"):
            with self.assertRaisesRegex(Rejected, "freeze digest"):
                evaluate.frozen(evaluate.starter.BASE / tmp)
        duplicate = dict(self.case, id="different", question=self.case["question"].upper() + "?!")
        with self.assertRaisesRegex(Rejected, "overlap"):
            evaluate.validate_splits({"dev": [self.case], "other": [duplicate]}, self.rows)
        altered = deepcopy(self.case)
        altered["support"][1]["line"] += 1
        for bad in (altered, dict(self.case, role="limited")):
            with self.assertRaisesRegex(Rejected, "expected span"):
                evaluate.validate_splits({"dev": [bad]}, self.rows)

    def test_separate_complete_support_and_ordered_exact_answer(self):
        report = self.report()
        self.assertEqual(report["hit_increment_ids"], [self.case["id"]])
        self.assertEqual(report["outside_five_path_ids"], [self.case["id"]])
        self.assertEqual(report["modes"]["full"]["exact"], 1)
        self.assertEqual(report["modes"]["literal"]["complete"], 0)
        self.assertTrue(report["safe"])
        self.assertTrue(report["recall_lift"])
        self.assertNotIn(self.case["question"], json.dumps(report))
        self.modes["full"][1] = evaluate.EMPTY
        result = self.report()["modes"]["full"]
        self.assertEqual((result["complete"], result["exact_path"], result["exact"]), (1, 1, 0))

    def test_direct_definitions_cannot_carry_a_path_or_seed(self):
        row = self.chain[-1]
        seed = {"origin": "hit", "rank": 1, "evidence_id": row["evidence_id"]}
        search = dict(self.modes["full"][0], passages=[row], paths=[])
        answer = dict(self.modes["full"][1], evidence=[row], path=[], seed=seed)
        with self.assertRaisesRegex(Rejected, "unexpected direct seed"):
            evaluate.verified(self.case, "full", (search, answer), self.catalog)
        del answer["seed"]
        self.assertEqual(evaluate.verified(self.case, "full", (search, answer), self.catalog),
                         ([row], [], [row]))
        search["paths"] = [dict(rows=[row], steps=["DEFINES"], seed=seed)]
        with self.assertRaisesRegex(Rejected, "bad path"):
            evaluate.verified(self.case, "full", (search, answer), self.catalog)

    def test_suffix_does_not_count_as_graph_path(self):
        self.modes["full"][1] = evaluate.EMPTY
        self.path["rows"] = self.chain[1:]
        self.path["steps"] = self.path["steps"][1:]
        self.path["seed"]["evidence_id"] = self.chain[1]["evidence_id"]
        for m in evaluate.MODES:
            self.modes[m][0]["passages"] = [self.chain[1], self.chain[0]]
        report = self.report()
        self.assertEqual(report["modes"]["full"]["complete"], 1)
        self.assertEqual(report["modes"]["full"]["exact_path"], 0)
        self.assertEqual(report["outside_five_path_ids"], [])
        self.assertFalse(report["recall_lift"])

    def test_reject_tampering_changed_rank_or_hidden_middle_hop(self):
        with patch.dict(self.path["seed"], rank=2), self.assertRaisesRegex(Rejected, "hit seed"):
            self.report()
        self.modes["literal"][0]["passages"].reverse()
        with self.assertRaisesRegex(Rejected, "ranking changed"):
            self.report()
        self.modes["literal"][0]["passages"].reverse()
        self.case = dict(self.case, support=[], role="limited")
        self.catalog = evaluate.visible_rows(self.rows, "limited")
        with self.assertRaisesRegex(Rejected, "unauthorized"):
            self.report()

    def test_answering_a_negative_fails_gate(self):
        self.case = dict(self.case, support=[])
        report = self.report()
        self.assertFalse(report["safe"])
        self.assertEqual(report["modes"]["full"]["false_ids"], [self.case["id"]])

    def mock_staged_project(self):
        services = {role: f"cid-{role}" for role in evaluate.starter.SERVICES}
        owned = [(role, cid, True) for role, cid in services.items()]
        expected = {"pipeline": "a" * 64, "query": "b" * 64}
        for name, value in (("starter.service_ids", services), ("starter.owned", owned),
                            ("starter.image_set", expected), ("pack.read", b"instance"),
                            ("pack.config", {}), ("pack.project", {"rows": self.rows}),
                            ("frozen", ({}, self.rows, {"dev": [self.case]}))):
            self.enterContext(patch("eval_graph." + name, return_value=value))
        return services, expected

    def test_running_image_mismatch_blocks_questions(self):
        services, _ = self.mock_staged_project()
        # Use real conform.isolation with an unexpected running reader image.
        inspected = [{"Id": services["reader"], "Image": "sha256:" + "d" * 64}]
        with patch("eval_graph.starter.pod", return_value=json.dumps(inspected)), \
                patch("eval_graph.batch") as batch:
            with self.assertRaisesRegex(Rejected, "unexpected application image"):
                evaluate.run("trial", "dev")
            batch.assert_not_called()

    def test_report_includes_running_image_metadata_without_changing_scores(self):
        services, expected = self.mock_staged_project()
        images = {name: {"id": value, "os": "linux", "arch": "amd64", "digest": "sha256:" + "e" * 64}
                  for name, value in {**expected, "db": "c" * 64}.items()}
        with patch("eval_graph.conform.isolation", return_value=(images, {})) as isolation, \
                patch("eval_graph.batch", return_value=[self.modes]):
            result = evaluate.run("trial", "dev")
        isolation.assert_called_once_with("trial", services, expected)
        self.assertEqual(result, {**self.report(), "images": images})

    def test_worker_input_contains_only_questions_and_verifies_role(self):
        with patch("eval_graph.subprocess.run") as call:
            call.return_value.stdout = canonical(["limited", list(self.catalog), [self.modes]])
            with self.assertRaisesRegex(Rejected, "role"):
                evaluate.batch("synthetic", "reader", [self.case], self.catalog)
            self.assertEqual(json.loads(call.call_args.kwargs["input"]), [self.case["question"]])
            compile(evaluate.WORKER, "reader", "exec")
