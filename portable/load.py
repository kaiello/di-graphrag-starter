"""One dedicated local database per pack. Only the loader has writer credentials."""
import json
from pathlib import Path
import struct

import psycopg
from psycopg.types.json import Jsonb

from di_text import canonical, digest
from .model import PROFILE_ID
from .pack import require

SCHEMA = Path(__file__).with_name("schema.sql").read_bytes()


def migrate(c):
    if not c.execute("SELECT to_regclass('public.migration')").fetchone()[0]:
        c.execute(SCHEMA.decode())
        c.execute("INSERT INTO migration VALUES (true,%s)", (digest(SCHEMA),))
    require(c.execute("SELECT checksum FROM migration").fetchall() == [(digest(SCHEMA),)],
            "migration checksum mismatch")


def insert(c, rel, projection, graph, vectors, provenance):
    c.execute("INSERT INTO candidate VALUES (%s,%s,%s)",
              (rel, projection["scope"], Jsonb(provenance)))
    with c.cursor() as cur:
        cur.executemany("INSERT INTO item(rel,eid,data) VALUES (%s,%s,%s)",
                        [(rel, r["evidence_id"], Jsonb(r)) for r in projection["rows"]])
        cur.executemany("INSERT INTO edge VALUES (%s,%s,%s,%s,%s)",
                        [(rel, *e) for e in graph["edges"]])
        cur.executemany("INSERT INTO permit VALUES (%s,%s,%s)",
                        [(role, rel, eid) for role, eid in graph["permits"]])
        cur.executemany("INSERT INTO embedding VALUES (%s,%s,%s,%s::vector)",
                        [(rel, *v) for v in vectors])


def readback(c, rel, projection, graph, vectors, provenance):
    def fetch(sql):
        return c.execute(sql, (rel,)).fetchall()

    def binary(vector):
        return struct.pack("!384f", *json.loads(vector))

    scope, meta = fetch("SELECT scope,provenance FROM candidate WHERE rel=%s")[0]
    rows = [r for r, in fetch("SELECT data FROM item WHERE rel=%s ORDER BY eid COLLATE \"C\"")]
    edges = sorted(fetch("SELECT id,kind,src,dst FROM edge WHERE rel=%s"))
    permits = sorted(fetch("SELECT principal,eid FROM permit WHERE rel=%s"))
    embedded = sorted(fetch("SELECT eid,model,vec::text FROM embedding WHERE rel=%s"))
    require(canonical([scope, meta, rows, edges, permits]) ==
            canonical([projection["scope"], provenance, projection["rows"],
                       graph["edges"], graph["permits"]]), "readback mismatch")
    require([(e, m, binary(v)) for e, m, v in embedded] ==
            [(e, m, binary(v)) for e, m, v in vectors], "stored vectors mismatch")
    return {"scope": scope, "provenance": meta, "rows": rows, "edges": edges,
            "permits": permits, "pairs": [[e, m] for e, m, _ in embedded],
            "profile_id": PROFILE_ID,
            "stored_vectors_sha256": digest(b"".join(binary(v) for _, _, v in embedded))}


def apply(action, rel, generation, projection, graph, vectors, provenance):
    with psycopg.connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(14001)")
        migrate(c)
        current, epoch = c.execute("SELECT rel,generation FROM active FOR UPDATE").fetchone()
        require(generation == epoch, "stale generation")
        known = dict(c.execute("SELECT rel,scope FROM candidate").fetchall())
        require(all(scope == projection["scope"] for scope in known.values()), "foreign scope")
        if rel not in known:
            require(action == "load", "unsealed release")
            insert(c, rel, projection, graph, vectors, provenance)
        result = readback(c, rel, projection, graph, vectors, provenance)
        seal = digest(canonical(result))
        if rel not in known:
            c.execute("INSERT INTO seal VALUES (%s,%s)", (rel, seal))
        require(c.execute("SELECT checksum FROM seal WHERE rel=%s", (rel,)).fetchone()
                == (seal,), "seal mismatch")
        if action == "promote" and current != rel:
            current, epoch = c.execute("""
                UPDATE active SET rel=%s,generation=generation+1 WHERE generation=%s
                RETURNING rel,generation""", (rel, generation)).fetchone()
        state = {"release": current, "generation": epoch, "sealed": sorted(
            x for x, in c.execute("SELECT rel FROM seal").fetchall())}
        return {"state": state, "seal": seal, "readback": result}


def status():
    with psycopg.connect() as c:
        c.execute("SELECT pg_advisory_xact_lock(14001)")
        migrate(c)
        rel, epoch = c.execute("SELECT rel,generation FROM active").fetchone()
        return {"release": rel, "generation": epoch,
                "sealed": sorted(x for x, in c.execute("SELECT rel FROM seal").fetchall())}
