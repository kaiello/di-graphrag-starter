"""Executable v1 acceptance criteria. Run only via demo.py check on a disposable DB."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from threading import Barrier
import unittest
from uuid import uuid4

import psycopg
from psycopg import sql

import answer
import ingest
from retrieval import store, search


def race(*jobs):
    barrier = Barrier(len(jobs))

    def run(job):
        with store.connect() as c:
            barrier.wait(timeout=30)
            return job(c)

    with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
        return list(pool.map(run, jobs))


class Acceptance(unittest.TestCase):
    def test_sequence(self):
        with store.connect() as db:
            store.migrate(db)
            store.migrate(db)
            projection = ingest.project(ingest.ROOT)
            self.assertEqual(ingest.digest(ingest.canonical(projection)), store.PIN)
            store.ingest_batch(db, projection)
            store.ingest_batch(db, projection)
            bad = json.loads(json.dumps(projection))
            bad["revisions"][0]["units"][1]["passages"][1]["start"] += 1
            with self.assertRaises(ValueError):
                store.ingest_batch(db, bad)
            self.assertEqual(db.execute("SELECT body FROM manifest").fetchall(), [(projection,)])
            self.assertEqual(self.query()["evidence"], [])
            # An interrupted load cannot leave a partially visible candidate.
            with self.assertRaises(RuntimeError), db.transaction():
                store.project(db)
                raise RuntimeError("simulated failure")
            self.assertEqual(db.execute("SELECT count(*) FROM candidate").fetchone(), (0,))
            race(store.project, store.project)
            self.assertFalse(store.publish(db, "r1", 0))
            self.assertEqual(self.query()["evidence"], [])
            print("PASS verified ingest, rollback, concurrent load, incomplete withheld")

            with db.transaction():
                store.index(db)
                with store.connect() as other:
                    self.assertFalse(store.publish(other, "r1", 0))
            store.project(db)
            store.index(db)
            for rel, n in (("r1", 8), ("r2", 11)):
                data, edges = store.rows(projection, rel)
                self.assertEqual(len(data), n)
                manual, = [r for r in projection["revisions"] if r["file"] == f"mica-{rel}.pdf"]
                stored = db.execute("SELECT revision FROM candidate WHERE rel=%s", (rel,))
                self.assertEqual(stored.fetchone(), (manual["revision_id"],))
                actual = db.execute("SELECT data FROM item WHERE rel=%s", (rel,)).fetchall()
                self.assertCountEqual([d for d, in actual], data)
                actual = db.execute("SELECT id,kind,src,dst FROM edge WHERE rel=%s", (rel,))
                self.assertCountEqual(actual.fetchall(), edges)
                self.assertEqual(db.execute("SELECT count(*) FROM embedding WHERE rel=%s",
                                            (rel,)).fetchone(), (n,))
                definition = next(x for x in data if x["quote"].startswith("sensor offset:"))
                redirect = next(x for x in data if x["quote"].startswith("indicator drift:"))
                footer = next(x for x in data if x["quote"].startswith("Page "))
                fragment = {**definition, "start": 10, "quote": definition["quote"][1:]}
                fragment["passage_id"] = ingest.identifier(
                    "passage", fragment["source_unit_id"], ingest.BASIS, fragment["text_sha256"],
                    fragment["start"], fragment["end"])
                fragment["evidence_id"] = ingest.identifier(
                    "evidence", fragment["passage_id"], fragment["start"], fragment["end"],
                    ingest.digest(fragment["quote"].encode()))
                for wrong in (redirect, footer, fragment,
                              {**definition, "quote": definition["quote"][1:]}):
                    with self.assertRaises(ValueError):
                        store.support("DEFINES", wrong, definition)
            with self.assertRaises(psycopg.Error):
                db.execute("UPDATE item SET data='{}' WHERE rel='r2'")
            wins = race(lambda c: store.publish(c, "r1", 0),
                        lambda c: store.publish(c, "r2", 0))
            self.assertCountEqual(wins, [True, False])
            self.assertTrue(store.publish(db, "r1", 1))
            self.assertFalse(store.publish(db, "r2", 1))
            print("PASS exact graph/item IDs, sealed replay, bad supports, competing CAS")
            self.check_graph(db)
            self.check_routes(db)

    def query(self, route="graph", text="indicator drift", k=5, expect=None, role="reader"):
        with store.connect(role) as c:
            return search.read(c, route, text, k, expect)

    def check_graph(self, db):
        old = self.query()
        self.assertEqual(self.query(text="unknown")["evidence"], [])
        with store.connect("reader") as c, search.request(c, None) as pin:
            self.assertTrue(store.publish(db, "r2", 2))
            self.assertEqual(search.retrieve(c, pin, "graph", "indicator drift", 5), old)
        new = self.query()
        for doc, rel, page, label in ((old, "r1", 2, "A-1"), (new, "r2", 3, "A-2")):
            self.assertEqual(doc["release"], rel)
            ref, target = doc["evidence"]
            self.assertEqual(doc["path"], ["SEE_ALSO", "DEFINES"])
            self.assertEqual((ref["physical_page"], ref["printed_label"]), (1, None))
            self.assertEqual((ref["start"], ref["end"]), (30, 65))
            self.assertEqual((target["start"], target["end"]), (9, 70))
            self.assertEqual((target["physical_page"], target["printed_label"]), (page, label))
            self.assertTrue(target["source"].endswith(f"mica-{rel}.pdf#page={page}"))
            self.assertNotEqual(target["evidence_id"], ref["evidence_id"])
            self.assertEqual(target["revision_id"], ref["revision_id"])
        self.assertNotEqual(old["evidence"][1]["revision_id"], new["evidence"][1]["revision_id"])
        eid = new["evidence"][1]["evidence_id"]
        with store.connect("reader") as c, store.connect("outsider") as denied:
            self.assertEqual(search.source(c, "r2", eid), new["evidence"][1])
            self.assertIsNone(search.source(denied, "r2", eid))
            self.assertIsNone(search.source(c, "r2", old["evidence"][1]["evidence_id"]))
            self.assertTrue(store.publish(db, "r1", 3))
            self.assertIsNone(search.source(c, "r2", eid))
            self.assertFalse(store.publish(db, "r2", 2))
            self.assertTrue(store.publish(db, "r2", 4))
        print("PASS graph-only evidence, pinned snapshot, links, denied source and rollback")

    def check_redirect_only(self, ref):
        def limited_query(command, route, text, k_flag, k, expect_flag, edition):
            self.assertEqual((command, k_flag, expect_flag), ("search", "--k", "--expect"))
            return self.query(route, text, int(k), edition, role="limited")

        case = answer.ask(limited_query, lambda: self.fail("Qwen must stay unloaded"), "r2")
        hit, = case["retrieval"]["evidence"]
        self.assertEqual(hit["evidence_id"], ref["evidence_id"])
        self.assertEqual(case["retrieval"]["release"], "r2")
        self.assertFalse(case["model_called"])
        self.assertEqual(case["validation"], {"status": "abstained", "reason": "insufficient_support"})
        print("PASS active r2 redirect-only reader abstains before Qwen")

    def check_routes(self, db):
        for route in ("graph", "lexical", "vector", "fusion"):
            self.assertEqual(self.query(route, expect="r1")["evidence"], [])
            self.assertEqual(self.query(route, role="outsider")["evidence"], [])
        ref = self.query()["evidence"][0]
        db.execute("INSERT INTO permit VALUES ('limited','r2',%s)", (ref["evidence_id"],))
        self.assertEqual(self.query(role="limited")["evidence"], [])
        self.check_redirect_only(ref)
        definition = self.query()["evidence"][1]
        db.execute("UPDATE permit SET eid=%s WHERE principal='limited'", (definition["evidence_id"],))
        self.assertEqual(self.query(role="limited")["evidence"], [])
        with store.connect("reader") as c, self.assertRaises(psycopg.errors.InsufficientPrivilege):
            c.execute("SELECT * FROM item")
        for route in ("lexical", "vector", "fusion"):
            results = self.query(route, "the", 20)["evidence"]
            self.assertGreaterEqual(len(results), 3)
            self.assertGreater(results[1]["score"], results[-1]["score"])
            allowed = results[-1]["evidence_id"]
            db.execute("DELETE FROM permit WHERE principal='limited'")
            db.execute("INSERT INTO permit VALUES ('limited','r2',%s)", (allowed,))
            hit, = self.query(route, "the", 1, role="limited")["evidence"]
            self.assertEqual(hit["evidence_id"], allowed)
            print("PASS", route, "eligible top-1 with two stronger excluded hits")
        query = "instrument calibration bias"
        self.assertEqual(self.query("lexical", query)["evidence"], [])
        semantic = self.query("vector", query, 3)["evidence"]
        self.assertTrue(semantic[0]["quote"].startswith("sensor offset:"), semantic)
        self.assertEqual(self.query("fusion"), self.query("fusion"))
        print("Semantic top hit", semantic[0]["source"], semantic[0]["score"])
        self.assertTrue(self.query("lexical", "sensor offset")["evidence"])
        print("PASS independent lexical and semantic recall, stable fusion, denied lanes")


if __name__ == "__main__":
    name = "accept_" + uuid4().hex
    with store.connect() as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            os.environ["PGDATABASE"] = name
            unittest.main(verbosity=2)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
