"""Shared exact lexical and vector lanes on the grant-filtered view."""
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


def ranked(c, pin, route, text, k, *, keywords=None, vectorize=query_vector):
    # A shared candidate below K in both lanes can still win after fusion.
    pool = min(4 * k, 80) if route == "fusion" else k
    lanes = {}
    if route in ("lexical", "fusion"):
        sql, query = (LEXICAL, text) if keywords is None else (LEXICAL_ANY, " OR ".join(keywords))
        lanes["lexical"] = c.execute(sql, (*pin, query, pool)).fetchall()
    if route in ("vector", "fusion"):
        lanes["vector"] = c.execute(VECTOR, (*pin, vectorize(text), pool)).fetchall()
    results = {}
    for lane, hits in lanes.items():
        for rank, (item, score) in enumerate(hits, 1):
            result = results.setdefault(item["evidence_id"], {**item, "score": 0, "lanes": {}})
            result["lanes"][lane] = {"rank": rank, "score": score}
            result["score"] += 1 / (60 + rank) if route == "fusion" else score
    return sorted(results.values(), key=lambda d: (-d["score"], d["evidence_id"]))[:k]
