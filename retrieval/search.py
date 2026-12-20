"""Reader interface. Every data access is through a grant-filtered database view."""
from contextlib import contextmanager

import ingest


@contextmanager
def request(c, expect):
    with c.transaction():
        c.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ READ ONLY")
        pin = c.execute("SELECT scope,rel,generation FROM eligible LIMIT 1").fetchone()
        yield pin if pin and expect in (None, pin[1]) else None


def verify(row, pin):
    """Re-open only the authorized asset and bind the link to its checked bytes."""
    scope, rel, _ = pin
    name = row["file"]
    inventory = ingest.verified_manifest(ingest.ROOT)
    raw = ingest.verified_file(ingest.ROOT, name, inventory)
    if scope != ingest.identifier("scope", inventory["scope"]):
        raise ValueError("Unexpected source scope")
    entry = inventory["files"][name]
    digest = entry["sha256"]
    from .store import PIN
    doc = ingest.identifier("document", scope, entry["document"])
    revision = ingest.identifier("revision", doc, digest)
    page = row["physical_page"]
    if entry.get("pages"):
        if (type(page) is not int or not 1 <= page <= len(entry["pages"])
                or entry["edition"] != rel):
            raise ValueError("Unexpected physical page")
        # Rebuild the complete authored line from authorized, digest-checked
        # bytes. A self-consistent ID alone cannot prove a correct span.
        number, label, text = ingest.pdf_units(raw, entry["pages"])[page - 1]
        suffix = f"#page={page}"
    else:
        number, label, text = None, None, ingest.normalize(raw.decode("utf-8"))
        suffix = f"#L{row['line']}"
    unit = ingest.source_unit(revision, number, label, text)
    span, = [s for s in unit["passages"] if s["evidence_id"] == row["evidence_id"]]
    expected = {**span, "scope": scope, "release": rel, "raw_sha256": digest, "manifest": PIN,
                "revision_id": revision, "document_id": doc, "basis": ingest.BASIS,
                "source_unit_id": unit["source_unit_id"], "text_sha256": unit["text_sha256"],
                "physical_page": number, "printed_label": label,
                "source": f"fixtures/input/{name}{suffix}"}
    if any(type(row[k]) is not type(v) or row[k] != v for k, v in expected.items()):
        raise ValueError("Evidence lineage mismatch")
    return row


def graph(c, pin, text):
    scope, rel, _ = pin
    from . import store
    digest = ingest.verified_manifest(ingest.ROOT)["files"][f"mica-{rel}.pdf"]["sha256"]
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
    term = definition["quote"].partition(":")[0].casefold()
    if target != store.term(revision, term):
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
LEXICAL_ANY = VISIBLE + """
    SELECT data, ts_rank_cd(words,q) AS score
    FROM visible, websearch_to_tsquery('simple',%s) q
    WHERE words @@ q ORDER BY score DESC,eid LIMIT %s
"""
VECTOR = VISIBLE + """
    SELECT data, 1-(vec <=> %s::vector) AS score
    FROM visible ORDER BY score DESC,eid LIMIT %s
"""


def query_vector(text):
    from .encoder import encode
    return encode(text, query=True)


def ranked(c, pin, route, text, k, *, keywords=None):
    # A shared candidate below K in both lanes can still win after fusion.
    pool = min(4 * k, 80) if route == "fusion" else k
    lanes = {}
    if route in ("lexical", "fusion"):
        sql, query = (LEXICAL, text) if keywords is None else (LEXICAL_ANY, " OR ".join(keywords))
        lanes["lexical"] = c.execute(sql, (*pin, query, pool)).fetchall()
    if route in ("vector", "fusion"):
        lanes["vector"] = c.execute(VECTOR, (*pin, query_vector(text), pool)).fetchall()
    results = {}
    for lane, hits in lanes.items():
        for rank, (item, score) in enumerate(hits, 1):
            result = results.setdefault(item["evidence_id"], {**item, "score": 0, "lanes": {}})
            result["lanes"][lane] = {"rank": rank, "score": score}
            result["score"] += 1 / (60 + rank) if route == "fusion" else score
    return sorted(results.values(), key=lambda d: (-d["score"], d["evidence_id"]))[:k]


def retrieve(c, pin, route, text, k):
    if route not in ("lexical", "vector", "fusion", "graph"):
        raise ValueError("Unknown route")
    if type(k) is not int or not 1 <= k <= 20 or len(text) > 512:
        raise ValueError("Use 1..20 hits and at most 512 characters")
    hits = []
    if pin and text.strip():
        hits = graph(c, pin, text) if route == "graph" else ranked(c, pin, route, text, k)
    if not hits:
        return {"release": None, "generation": None, "scope": None, "route": route,
                "path": [], "evidence": []}
    return {"release": pin[1], "generation": pin[2], "scope": pin[0], "route": route,
            "path": ["SEE_ALSO", "DEFINES"] if route == "graph" else [],
            "evidence": [verify(row, pin) for row in hits]}


def read(c, route, text, k=5, expect=None):
    with request(c, expect) as pin:
        return retrieve(c, pin, route, text, k)


def source(c, expect, eid, *, scope=None, generation=None):
    with request(c, expect) as pin:
        if not pin or not expect or scope not in (None, pin[0]) or generation not in (None, pin[2]):
            return None
        return reopen(c, pin, eid)


def reopen(c, pin, eid):
    """Reauthorize one row in the caller's active read-only snapshot."""
    row = c.execute("""SELECT data FROM eligible
                       WHERE (scope,rel,generation,eid)=(%s,%s,%s,%s)""",
                    (*pin, eid)).fetchone()
    return verify(row[0], pin) if row else None
