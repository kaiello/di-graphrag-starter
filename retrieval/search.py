"""Reader interface. Every data access is through a grant-filtered database view."""
from contextlib import contextmanager

import ingest
from .rank import LEXICAL, VECTOR, query_vector, ranked as rank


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


def ranked(c, pin, route, text, k, *, keywords=None):
    return rank(c, pin, route, text, k, keywords=keywords, vectorize=query_vector)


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
