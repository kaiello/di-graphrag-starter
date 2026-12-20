"""Run through demo.py check-app. No inference, publication or edits to the live DB."""
from contextlib import contextmanager, redirect_stderr
from io import StringIO
from http.client import HTTPConnection
import json
import os
from threading import Thread
import unittest
from unittest.mock import patch
from uuid import uuid4

from retrieval import search, web


def post(port, body, status=200, path=web.SEARCH, **headers):
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        conn.request("POST", path, raw, {"Content-Type": "application/json", **headers})
        res = conn.getresponse()
        if res.status != status or res.getheader("Cache-Control") != "no-store":
            raise AssertionError(f"Unexpected response to {path}: {res.status}, expected {status}")
        if res.getheader("Referrer-Policy") != "no-referrer":
            raise AssertionError("Missing referrer policy")
        return json.loads(res.read())
    finally:
        conn.close()


def citation(result, row):
    return {"scope": result["scope"], "generation": result["generation"],
            "release": result["release"], "evidence_id": row["evidence_id"]}


def check_published():
    port = web.PUBLIC_PORT
    check = unittest.TestCase()
    conn = HTTPConnection("127.0.0.1", port, timeout=10)
    try:
        conn.request("GET", "/favicon.ico")
        res = conn.getresponse()
        check.assertEqual((res.status, res.read()), (204, b""))
        check.assertEqual(res.getheader("Cache-Control"), "no-store")
        check.assertEqual(res.getheader("Referrer-Policy"), "no-referrer")
    finally:
        conn.close()
    for invalid in ({}, {"text": ""}, {"text": "x", "principal": "reader"},
                    {"text": "x", "k": 42}, b"{", b'{"text":"a","text":"b"}'):
        post(port, invalid, 400)
    post(port, b"x" * 4097, 413)
    post(port, {}, 415, **{"Content-Type": "text/plain"})
    post(port, {}, 403, Host="elsewhere.invalid")
    post(port, {}, 403, Origin="https://elsewhere.invalid")
    post(port, {}, 400, web.EVIDENCE)
    result = post(port, {"text": "indicator drift", "route": "graph"})
    check.assertEqual(result["path"], ["SEE_ALSO", "DEFINES"])
    rel = result["release"]
    page, label = {"r1": (2, "A-1"), "r2": (3, "A-2")}[rel]
    ref, target = result["evidence"]
    check.assertEqual((ref["physical_page"], ref["printed_label"]), (1, None))
    check.assertEqual((target["physical_page"], target["printed_label"]), (page, label))
    for row in (ref, target):
        check.assertEqual(post(port, citation(result, row), path=web.EVIDENCE), row)
    lexical = post(port, {"text": "sensor offset", "expect": rel})
    check.assertIn(target["evidence_id"], [row["evidence_id"] for row in lexical["evidence"]])
    wrong = "r2" if rel == "r1" else "r1"
    empty = post(port, {"text": "sensor offset", "expect": wrong})
    check.assertEqual(empty, post(port, {"text": "unmatched"}))
    check.assertIsNone(empty["release"])
    pin = citation(result, target)
    for change in ({"release": wrong}, {"generation": pin["generation"] + 1},
                   {"scope": "scope:" + "0"*64}, {"evidence_id": "evidence:" + "0"*64}):
        check.assertEqual(post(port, {**pin, **change}, 404, web.EVIDENCE), {"error": "unavailable"})
    print(f"PASS published HTTP search, graph, both citations, invalid input, wrong pin ({rel})")


@contextmanager
def serving(role):
    with web.server(("127.0.0.1", 0), role) as http:
        thread = Thread(target=http.serve_forever, args=(0.05,))
        thread.start()
        try:
            yield http.server_port
        finally:
            http.shutdown()
            thread.join()


class DatabaseChecks(unittest.TestCase):
    def test_boundaries(self):
        from retrieval import store
        import psycopg
        from psycopg import sql

        with store.connect() as db:
            store.migrate(db)
            store.migrate(db)
            store.ingest_batch(db, self.projection)
            store.project(db)
            with self.assertRaisesRegex(ValueError, "Missing seal"):
                store.index(db, reuse_only=True)
            # Simulate an incomplete legacy seal without touching the live database.
            with db.transaction(force_rollback=True):
                db.execute("INSERT INTO seal VALUES ('r1',%s)", (store.E5,))
                with self.assertRaisesRegex(ValueError, "Incomplete embeddings"):
                    store.index(db, reuse_only=True)
            with db.transaction(), db.cursor() as cur:
                cur.executemany("INSERT INTO embedding VALUES (%s,%s,%s::vector)", self.vectors)
                cur.execute("INSERT INTO permit SELECT 'reader',rel,eid FROM item")
                cur.execute("INSERT INTO seal SELECT rel,%s FROM candidate", (store.E5,))
            store.index(db, reuse_only=True)
            self.assertTrue(store.publish(db, "r2", 0))
            for table in ("manifest", "candidate", "item", "edge", "embedding", "seal"):
                stmt = sql.SQL("TRUNCATE {} CASCADE").format(sql.Identifier(table))
                with self.assertRaisesRegex(psycopg.errors.RaiseException, "append only"), db.transaction():
                    db.execute(stmt)
            for role in ("reader", "limited", "outsider"):
                with store.connect(role) as c:
                    self.assertEqual(c.execute("SELECT current_user").fetchone(), (role,))
                    for command in ("SELECT * FROM item", "UPDATE edge SET dst=src",
                                    "DELETE FROM permit", "TRUNCATE edge", "DELETE FROM active"):
                        with self.assertRaises(psycopg.errors.InsufficientPrivilege):
                            c.execute(command)
            print("PASS migrations, owner TRUNCATE guards and login restrictions")
            with store.connect("reader") as c, patch.object(
                    search, "query_vector", return_value=self.vectors[0][2]):
                for route in ("vector", "fusion"):
                    result = search.read(c, route, "sensor offset", 1)
                    self.assertEqual(len(result["evidence"]), 1)
                    self.assertEqual(search.read(c, route, "sensor offset", 1), result)
            print("PASS exact vector SQL and repeatable fusion with a stored query vector")
            self.check_reads(db)

    def check_source(self, target, pin):
        import ingest
        shifted = dict(target, start=target["start"] + 1, quote=target["quote"][1:])
        shifted["passage_id"] = ingest.identifier(
            "passage", shifted["source_unit_id"], shifted["basis"],
            shifted["text_sha256"], shifted["start"], shifted["end"])
        shifted["evidence_id"] = ingest.identifier(
            "evidence", shifted["passage_id"], shifted["start"], shifted["end"],
            ingest.digest(shifted["quote"].encode()))
        for bad in (shifted, dict(target, line=3), dict(target, printed_label="A-1")):
            with self.assertRaises(ValueError):
                search.verify(bad, pin)

    def check_reads(self, db):
        from retrieval import store
        query = {"text": "indicator drift", "route": "graph"}
        with serving("reader") as full, serving("limited") as limited, serving("outsider") as denied:
            result = post(full, query)
            ref, target = result["evidence"]
            pin = citation(result, target)
            self.check_source(target, (pin["scope"], pin["release"], pin["generation"]))
            self.assertEqual(post(full, pin, path=web.EVIDENCE), target)
            db.execute("INSERT INTO permit VALUES ('limited','r2',%s)", (ref["evidence_id"],))
            self.assertEqual(post(limited, citation(result, ref), path=web.EVIDENCE), ref)
            hit, = post(limited, {"text": "sensor offset"})["evidence"]
            self.assertEqual(hit["evidence_id"], ref["evidence_id"])
            for port in (limited, denied):
                self.assertEqual(post(port, query), dict(scope=None, release=None, generation=None,
                                                         route="graph", path=[], evidence=[]))
                post(port, pin, 404, web.EVIDENCE)
                post(port, {**pin, "role": "reader"}, 400, web.EVIDENCE)
            db.execute("DELETE FROM permit WHERE principal='limited'")
            post(limited, citation(result, ref), 404, web.EVIDENCE)
            log = StringIO()
            with redirect_stderr(log), patch.object(search, "verify", side_effect=ValueError("private detail")):
                self.assertEqual(post(full, pin, 503, web.EVIDENCE), {"error": "verification_failed"})
            self.assertEqual(log.getvalue().strip(), "ValueError")
            self.assertTrue(store.publish(db, "r1", 1))
            post(full, pin, 404, web.EVIDENCE)
            old = post(full, query)["evidence"][1]
            self.assertEqual((old["physical_page"], old["printed_label"]), (2, "A-1"))
            self.assertTrue(store.publish(db, "r2", 2))
            post(full, pin, 404, web.EVIDENCE)
            fresh = post(full, query)
            self.assertEqual(post(full, citation(fresh, target), path=web.EVIDENCE), target)
            print("PASS partial grants, denial, revocation, integrity error, rollback and reactivation")


if __name__ == "__main__":
    from psycopg import sql
    from retrieval import store

    name = "accept_app_" + uuid4().hex
    with store.connect() as admin:
        DatabaseChecks.projection = store.snapshot(admin)
        DatabaseChecks.vectors = admin.execute("""
            SELECT rel,eid,vec::text FROM embedding JOIN seal USING(rel)
            WHERE model=%s ORDER BY rel,eid""", (store.E5,)).fetchall()
        if len(DatabaseChecks.vectors) != 19:
            raise SystemExit("Expected both complete synthetic editions")
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            os.environ["PGDATABASE"] = name
            unittest.main(verbosity=2)
        finally:
            admin.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))
