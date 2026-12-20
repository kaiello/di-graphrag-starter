"""Bounded English retrieval and verbatim line selection. No text generation."""
import re

def _repository(backend):
    if backend is None:
        from . import search
        return search
    return backend


K = 5
MAX_SEEDS = 4
# Normalization is independent of the fixture answers. Unknown content words
# must still be supported, even if the nearest vector happens to be close.
FILLER = set("""a an the is are was were be been do does did what which how when can could
would should i we you it me my your this that there please tell give show find explain
define definition meaning mean means term called about of to at by in on from for with
perform carry out use supposed kind type according says say""".split())
REFERENCE = {"see", "reference", "refer", "refers", "redirect", "redirects", "lookup",
             "consult", "point", "points"}
FORMS = {word: group[0] for group in (
    ("turn", "rotate", "twist", "turning", "rotating"),
    ("dot", "spot"), ("appear", "appears", "visible"),
    ("rest", "rests", "resting", "stationary"), ("zero", "0"),
    ("reading", "readout", "value"), ("shown", "shows", "displayed"),
    ("manual", "manuals", "guide", "guides"), ("edition", "revision"),
    ("describe", "describes", "describing"), ("move", "moves", "moved", "shift", "shifted"),
    ("fictional", "imaginary"), ("two", "2"), ("check", "test"),
    ("color", "colour"), ("second", "2nd"),
) for word in group}
COLORS = set("red orange yellow green blue violet purple white gray black brown".split())


def words(text):
    return re.findall(r"[^\W_]+", text.casefold())


def phrase(text):
    """Spaces on both sides keep matches on whole, ordered token boundaries."""
    return " " + " ".join(words(text)) + " "


def concepts(tokens):
    return {FORMS.get(w, w) for w in tokens if w not in FILLER and w not in REFERENCE}


def _heading_key(row):
    # An unchanged file can keep its unit and evidence IDs across releases.
    return row.get("scope"), row.get("release"), row["revision_id"], row["source_unit_id"]


def _adjacent(heading, step):
    if step["line"] == 2:
        return True
    # Two LF characters between spans prove that line 2 was empty, even
    # when an intervening passage would be absent from the eligible hits.
    return (step["line"] == 3 and step["file"].endswith(".md")
            and re.match(r"#{1,6}[ \t]+\S", heading["quote"])
            and step["start"] == heading["end"] + 2)


def select(question, rows, chains):
    """Require explicit content coverage in one line or one supported relation."""
    tokens = set(words(question))
    asks_reference = bool(tokens & REFERENCE)
    needed = concepts(tokens)
    if not needed or tokens & {"why", "not", "never", "and", "or", "who", "where", "without"}:
        return []
    # Adjacent headings qualify a step only when both lines are eligible.
    headings = {_heading_key(r): r for r in rows
                if r["line"] == 1 and not r["quote"].endswith(".")}
    matches = {}
    for support in [[r] for r in rows] + chains:
        row = support[-1]
        quote = row["quote"]
        quote_words = words(quote)
        if not quote_words:
            continue
        label, colon, rest = quote.partition(":")
        redirect = rest.strip().casefold().startswith("see ")
        if redirect != asks_reference:
            continue
        if redirect and (needed != concepts(words(label)) or phrase(label) not in phrase(question)):
            continue
        if not quote.endswith(".") and not ("revision" in quote_words and "edition" in needed):
            continue
        have = concepts(quote_words)
        if have & COLORS:
            have.add("color")
        if "how" in tokens and "many" not in tokens:
            if colon or quote_words[0] in {"a", "an", "the"}:
                continue
        if "many" in needed:
            if not have & {"one", "two", "three"}:
                continue
            have.add("many")
        if len(support) > 1:
            # The graph supplies the alias, not arbitrary words from a neighbor.
            alias = concepts(words(support[0]["quote"].partition(":")[0]))
            if not alias <= needed:
                continue
            have |= alias
        elif row["line"] in (2, 3) and not needed <= have and not colon:
            heading = headings.get(_heading_key(row))
            if heading and _adjacent(heading, row):
                have |= concepts(words(heading["quote"]))
                support = [heading, row]
        if not needed <= have:
            continue
        if len(needed) < 2 and not (colon and needed == concepts(words(label))):
            continue
        matches[row["evidence_id"]] = support
    # A ranking score cannot resolve contradictory or ambiguous statements.
    return next(iter(matches.values())) if len(matches) == 1 else []


def visible_aliases(c, pin):
    """Stream only permitted labels in the caller's pinned read transaction."""
    with c.cursor(name="nlq_aliases") as cur:
        cur.itersize = 64
        cur.execute("""
            SELECT DISTINCT split_part(data->>'quote', ':', 1) AS label
            FROM claim WHERE (scope,rel,generation)=(%s,%s,%s) AND kind='SEE_ALSO'
            ORDER BY label
        """, pin)
        for label, in cur:
            yield label


def seed_aliases(c, pin, question):
    # Use the same case folding and token boundaries on both sides. Never
    # turn a matching token sequence into a new punctuation-free graph key.
    text = phrase(question)
    seeds = {}
    for label in visible_aliases(c, pin):
        key = phrase(label)
        if not key.strip() or key not in text:
            continue
        if key in seeds or len(seeds) == MAX_SEEDS:
            return []  # Ambiguous normalized spelling or too many exact seeds.
        seeds[key] = label
    return list(seeds.values())


def expand(c, pin, question, backend=None):
    search = _repository(backend)
    return [path for alias in seed_aliases(c, pin, question)
            if (path := search.graph(c, pin, alias))]


def confirm(c, pin, support, backend=None):
    """One new snapshot prevents combining grants or editions across reopens."""
    search = _repository(backend)
    with search.request(c, pin[1]) as current:
        if current != pin:
            return False
        return all(search.reopen(c, current, row["evidence_id"]) == row for row in support)


def ask(c, question, *, expect=None, generation=None, graph=True, trace=None, passages=False,
        backend=None):
    search = _repository(backend)
    if (not question.strip() or len(question) > 512 or "\0" in question
            or generation is not None and not 1 <= generation < 2**63):
        raise ValueError("Expected a nonblank question up to 512 characters and a positive generation")
    withheld = ({"status": "search_results", "passages": [], "paths": []} if passages else
                {"status": "abstained", "evidence": []})
    with search.request(c, expect) as pin:
        if not pin or (generation is not None and generation != pin[2]):
            return withheld
        tokens = words(question)
        keywords = sorted((set(tokens) - FILLER) | concepts(tokens),
                          key=lambda word: (-len(word), word))[:32]
        if not keywords:
            return withheld
        hits = search.ranked(c, pin, "fusion", question, K, keywords=keywords)
        rows = [{k: v for k, v in hit.items() if k not in ("score", "lanes")} for hit in hits]
        chains = expand(c, pin, question, search) if graph else []
        # Evaluation only. Never expose ranked neighbors as citations.
        if trace is not None:
            trace.update(ranked=[r["evidence_id"] for r in rows],
                         expanded=[[r["evidence_id"] for r in path] for path in chains])
        if passages:
            support = rows + [r for path in chains for r in path if r not in rows]
        else:
            support = select(question, rows, chains)
    if not support or not confirm(c, pin, support, search):
        return withheld
    if passages:
        return {"status": "search_results", "scope": pin[0], "release": pin[1],
                "generation": pin[2], "passages": hits,
                "paths": [{"steps": ["SEE_ALSO", "DEFINES"], "rows": path} for path in chains]}
    return {"status": "answered", "answer": support[-1]["quote"],
            "answer_evidence_id": support[-1]["evidence_id"], "evidence": support,
            "scope": pin[0], "release": pin[1], "generation": pin[2],
            "path": ["SEE_ALSO", "DEFINES"] if support in chains else []}
