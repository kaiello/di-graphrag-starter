"""Reader interface. Every data access is through a grant-filtered database view."""
from contextlib import contextmanager
import json

import ingest
from . import store


@contextmanager
def request(c, expect):
    with c.transaction():
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        pin = c.execute("SELECT scope,rel,generation FROM eligible LIMIT 1").fetchone()
        yield pin if pin and expect in (None, pin[1]) else None


def inventory():
    raw = (ingest.ROOT / "manifest.json").read_bytes()
    if ingest.digest(raw) != ingest.MANIFEST_SHA256:
        raise ValueError("Fixture inventory changed")
    return json.loads(raw)["files"]


def verify(row, pin):
    """Re-open only the authorized asset and bind the link to its checked bytes."""
    scope, rel, _ = pin
    name = row["file"]
    entry = inventory()[name]
    path = ingest.ROOT / "input" / name
    if path.is_symlink() or path.parent.is_symlink() or path.parent.is_junction():
        raise ValueError("Linked asset")
    digest = ingest.digest(path.read_bytes())
    doc = ingest.identifier("document", scope, entry["document"])
    revision = ingest.identifier("revision", doc, digest)
    page = row["physical_page"]
    if entry.get("pages"):
        if type(page) is not int or page < 1 or entry["edition"] != rel:
            raise ValueError("Unexpected physical page")
        unit = entry["pages"][page - 1]
        if any(row[key] != unit[key] for key in ("printed_label", "text_sha256")):
            raise ValueError("Wrong source unit")
        suffix = f"#page={page}"
    else:
        if page is not None or row["printed_label"] is not None or row["text_sha256"] != digest:
            raise ValueError("Unexpected Markdown locator")
        suffix = f"#L{row['line']}"
    uid = ingest.identifier("unit", revision, "pdf-page" if page else "markdown", page)
    start, end = row["start"], row["end"]
    pid = ingest.identifier("passage", uid, ingest.BASIS, row["text_sha256"], start, end)
    eid = ingest.identifier("evidence", pid, start, end, ingest.digest(row["quote"].encode()))
    expected = {"scope": scope, "release": rel, "raw_sha256": digest, "manifest": store.PIN,
                "revision_id": revision, "document_id": doc, "basis": ingest.BASIS,
                "source_unit_id": uid, "passage_id": pid, "evidence_id": eid,
                "source": f"fixtures/input/{name}{suffix}"}
    if digest != entry["sha256"] or any(row[k] != v for k, v in expected.items()):
        raise ValueError("Evidence lineage mismatch")
    return row


def graph(c, pin, text):
    scope, rel, _ = pin
    digest = inventory()[f"mica-{rel}.pdf"]["sha256"]
    revision = ingest.identifier("revision", ingest.identifier("document", scope, "mica-vane"),
                                 digest)
    alias = store.term(revision, " ".join(text.casefold().split()))
    hits = c.execute("""
        WITH visible AS MATERIALIZED (
            SELECT * FROM claim WHERE (scope,rel,generation)=(%s,%s,%s)
        )
        SELECT r.data, d.data, r.dst FROM visible r
        JOIN visible d ON r.dst=d.dst AND d.kind='DEFINES'
        WHERE r.kind='SEE_ALSO' AND r.src=%s
        LIMIT 2
    """, (*pin, alias)).fetchall()
    if len(hits) != 1:
        return []
    ref, definition, target = hits[0]
    if target != store.term(revision, "sensor offset"):
        return []
    for kind, row in (("SEE_ALSO", ref), ("DEFINES", definition)):
        if row["revision_id"] != revision:
            raise ValueError("Cross-revision support")
        store.support(kind, row, row)
    return [ref, definition]


VISIBLE = """
    WITH visible AS MATERIALIZED (
        SELECT * FROM eligible WHERE (scope,rel,generation)=(%s,%s,%s)
    )
"""
LEXICAL = VISIBLE + """
    SELECT data, ts_rank_cd(words,q) AS score
    FROM visible, plainto_tsquery('simple',%s) q
    WHERE words @@ q ORDER BY score DESC,eid LIMIT %s
"""
VECTOR = VISIBLE + """
    SELECT data, 1-(vec <=> %s::vector) AS score
    FROM visible ORDER BY score DESC,eid LIMIT %s
"""


def ranked(c, pin, route, text, k):
    lanes = {}
    if route in ("lexical", "fusion"):
        lanes["lexical"] = c.execute(LEXICAL, (*pin, text, k)).fetchall()
    if route in ("vector", "fusion"):
        from .encoder import encode
        lanes["vector"] = c.execute(VECTOR, (*pin, encode(text, query=True), k)).fetchall()
    results = {}
    for lane, hits in lanes.items():
        for rank, (item, score) in enumerate(hits, 1):
            result = results.setdefault(item["evidence_id"], {**item, "score": 0, "lanes": {}})
            result["lanes"][lane] = {"rank": rank, "score": score}
            result["score"] += 1 / (60 + rank) if route == "fusion" else score
    return sorted(results.values(), key=lambda d: (-d["score"], d["evidence_id"]))[:k]


def retrieve(c, pin, route, text, k):
    if not pin or not text.strip():
        return {"release": None, "evidence": []}
    if not 1 <= k <= 20 or len(text) > 512:
        raise ValueError("Use 1..20 hits and at most 512 characters")
    hits = graph(c, pin, text) if route == "graph" else ranked(c, pin, route, text, k)
    return {"release": pin[1], "generation": pin[2], "scope": pin[0], "route": route,
            "path": ["SEE_ALSO", "DEFINES"] if route == "graph" and hits else [],
            "evidence": [verify(row, pin) for row in hits]}


def read(c, route, text, k=5, expect=None):
    with request(c, expect) as pin:
        return retrieve(c, pin, route, text, k)


def source(c, expect, eid):
    with request(c, expect) as pin:
        if not pin or not expect:
            return None
        row = c.execute("""SELECT data FROM eligible
                           WHERE (scope,rel,generation,eid)=(%s,%s,%s,%s)""",
                        (*pin, eid)).fetchone()
        return verify(row[0], pin) if row else None
