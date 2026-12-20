"""Transactional release loader and deterministic v0.1-to-v1 projection."""
from pathlib import Path

import psycopg
from psycopg.types.json import Jsonb

import ingest
from .assets import E5
from .manual import DEFINITION, manual_revision

PIN = "82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d"
REFERENCE = "indicator drift: see sensor offset."
EDITIONS = {"r1": (2, "A-1"), "r2": (3, "A-2")}


def connect(role=None):
    options = {"user": role} if role else {}
    return psycopg.connect(autocommit=True, connect_timeout=5, **options)


def migrate(c):
    with c.transaction():
        c.execute("SELECT pg_advisory_xact_lock(10000)")
        c.execute("CREATE TABLE IF NOT EXISTS migrations (v int PRIMARY KEY, digest text)")
        for version in (1, 2):
            migration = Path(__file__).with_name(f"{version:03}.sql").read_bytes()
            checksum = ingest.digest(migration)
            row = c.execute("SELECT digest FROM migrations WHERE v=%s", (version,)).fetchone()
            if not row:
                c.execute(migration.decode())
                c.execute("INSERT INTO migrations VALUES (%s,%s)", (version, checksum))
            elif row != (checksum,):
                raise ValueError(f"Migration {version:03} changed")


def validate(body):
    if ingest.digest(ingest.canonical(body)) != PIN:
        raise ValueError("Unrecognized v0.1 projection")
    return body


def ingest_batch(c, body):
    validate(body)
    with c.transaction():
        c.execute("INSERT INTO manifest VALUES (%s,%s) ON CONFLICT DO NOTHING",
                  (PIN, Jsonb(body)))
        if snapshot(c) != body:
            raise ValueError("Manifest readback mismatch")


def snapshot(c):
    row = c.execute("SELECT body FROM manifest WHERE digest=%s", (PIN,)).fetchone()
    if not row:
        raise ValueError("Ingest must finish before projection")
    return validate(row[0])


def term(revision, name):
    return ingest.identifier("term", revision, name)


def support(kind, actual, expected):
    """The signed-off source line is the entire span, including punctuation."""
    page, label = EDITIONS[expected["release"]]
    anchor = {"SEE_ALSO": (REFERENCE, 1, None, 30, 65),
              "DEFINES": (DEFINITION, page, label, 9, 70)}[kind]
    fields = ("quote", "physical_page", "printed_label", "start", "end")
    unit = ingest.identifier("unit", expected["revision_id"], "pdf-page", anchor[1])
    pid = ingest.identifier("passage", unit, ingest.BASIS, expected["text_sha256"], *anchor[3:])
    eid = ingest.identifier("evidence", pid, *anchor[3:], ingest.digest(anchor[0].encode()))
    if (actual != expected or tuple(actual[k] for k in fields) != anchor or actual["line"] != 2
            or actual["source_unit_id"] != unit or actual["passage_id"] != pid
            or actual["evidence_id"] != eid):
        raise ValueError(f"Invalid {kind} evidence")
    return actual["evidence_id"]


def rows(body, rel):
    validate(body)
    data, edges = [], []

    def edge(kind, src, dst):
        key = ingest.identifier("edge", rel, kind, src, dst)
        edges.append((key, kind, src, dst))
        return key

    for rev in body["revisions"]:
        if rev["document"] == "mica-vane" and rev["edition"] != rel:
            continue
        for unit in rev["units"]:
            page = unit["physical_page"]
            for span in unit["passages"]:
                row = {**span, "scope": body["scope_id"], "release": rel,
                       "basis": body["basis"], "manifest": PIN,
                       "source": "fixtures/input/" + rev["file"] +
                                 (f"#page={page}" if page else f"#L{span['line']}")}
                for name in ("document_id", "revision_id", "raw_sha256", "file"):
                    row[name] = rev[name]
                for name in ("source_unit_id", "physical_page", "printed_label", "text_sha256"):
                    row[name] = unit[name]
                data.append(row)
                edge("HAS_PASSAGE", rev["revision_id"], span["passage_id"])

    ref, = [d for d in data if d["quote"] == REFERENCE]
    definition, = [d for d in data if d["quote"] == DEFINITION]
    revision = definition["revision_id"]
    target = term(revision, "sensor offset")
    redirect = edge("SEE_ALSO", term(revision, "indicator drift"), target)
    defines = edge("DEFINES", definition["passage_id"], target)
    edge("SUPPORTED_BY", redirect, support("SEE_ALSO", ref, ref))
    edge("SUPPORTED_BY", defines, support("DEFINES", definition, definition))
    return data, edges


def check_rows(c, rel, data, edges):
    items = c.execute("SELECT eid,data FROM item WHERE rel=%s", (rel,))
    if dict(items) != {d["evidence_id"]: d for d in data}:
        raise ValueError("Evidence readback mismatch")
    stored = c.execute("SELECT id,kind,src,dst FROM edge WHERE rel=%s", (rel,))
    if sorted(stored) != sorted(edges):
        raise ValueError("Graph support readback mismatch")


def project(c):
    with c.transaction():
        c.execute("SELECT pg_advisory_xact_lock(10001)")
        body = snapshot(c)
        for rel in EDITIONS:
            data, edges = rows(body, rel)
            identity = (body["scope_id"], manual_revision(body, rel), PIN)
            prior = c.execute("SELECT scope,revision,digest FROM candidate WHERE rel=%s",
                              (rel,)).fetchone()
            if not prior:
                c.execute("INSERT INTO candidate VALUES (%s,%s,%s,%s)", (rel, *identity))
                with c.cursor() as cur:
                    cur.executemany("INSERT INTO item VALUES (%s,%s,%s)",
                                    [(rel, d["evidence_id"], Jsonb(d)) for d in data])
                    cur.executemany("INSERT INTO edge VALUES (%s,%s,%s,%s,%s)",
                                    [(rel, *e) for e in edges])
            elif prior != identity:
                raise ValueError("Release already bound to different content")
            check_rows(c, rel, data, edges)


def index(c, *, reuse_only=False):
    with c.transaction():
        c.execute("SELECT pg_advisory_xact_lock(10001)")
        body = snapshot(c)
        for rel in EDITIONS:
            data, edges = rows(body, rel)
            check_rows(c, rel, data, edges)
            prior = c.execute("SELECT model FROM seal WHERE rel=%s", (rel,)).fetchone()
            if prior:
                if prior != (E5,):
                    raise ValueError("Embedding lineage mismatch")
                stored = c.execute("SELECT eid FROM embedding WHERE rel=%s", (rel,))
                if {eid for eid, in stored} != {d["evidence_id"] for d in data}:
                    raise ValueError("Incomplete embeddings for sealed release")
                continue
            if reuse_only:
                raise ValueError("Missing seal. Run setup to build the index.")
            from .encoder import encode
            for d in data:
                c.execute("INSERT INTO embedding VALUES (%s,%s,%s::vector)",
                          (rel, d["evidence_id"], encode(d["quote"])))
            c.execute("INSERT INTO permit SELECT 'reader',rel,eid FROM item WHERE rel=%s", (rel,))
            c.execute("INSERT INTO seal VALUES (%s,%s)", (rel, E5))


def publish(c, rel, expected_generation):
    """A missing seal or stale generation affects zero rows, including on rollback."""
    row = c.execute("""
        UPDATE active SET rel=s.rel, generation=generation+1
        FROM seal s WHERE s.rel=%s AND generation=%s AND s.model=%s
        RETURNING generation
    """, (rel, expected_generation, E5)).fetchone()
    return row is not None
