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


# Recognize the question frame separately from its subject. A content word
# inside a label must never disappear just because it is also a stop word.
_DEFINITION_PREFIX = re.compile(
    r"^(?:(?:please|can you|could you|would you) )?"
    r"(?:(?:what|which) (?:is|are|does|do)|how (?:is|are)|"
    r"define|explain|describe|tell me about|give me|show me|look up) "
)
_DEFINITION_SUFFIX = re.compile(
    r" (?:mean|means|refer to|refers to|stand for|stands for|"
    r"represent|denote|signify|defined|defined as|short for)$"
)


def subject(question):
    text = " ".join(words(question))
    text = _DEFINITION_PREFIX.sub("", text)
    text = re.sub(r"^(?:(?:the )?(?:definition|meaning) of|meant by) ", "", text)
    text = re.sub(r"^(?:the |a |an )?(?:term )?", "", text)
    return _DEFINITION_SUFFIX.sub("", text).split()


def names_label(tokens, label):
    """Preserve order and only allow a regular plural of the final noun."""
    name = words(label)
    if not name or not tokens or name[:-1] != tokens[:-1]:
        return False
    last = name[-1]
    if tokens[-1] == last:
        return True
    if len(last) < 3 or not last.isalpha():
        return False
    if re.search("[^aeiou]y$", last):
        plural = last[:-1] + "ies"
    else:
        plural = last + ("es" if last.endswith(("s", "x", "ch", "sh", "z")) else "s")
    return tokens[-1] == plural


_LOCATION = {"in", "on", "under", "above", "below", "beside", "behind", "beneath",
             "between", "inside", "outside", "near", "at", "into"}


def _without_articles(tokens):
    return [w for w in tokens if w not in {"a", "an", "the"}]


def _location_support(tokens, rows):
    """Match an ordered subject and predicate before an explicit location."""
    need = _without_articles(tokens[1:])
    if len([w for w in need if w not in FILLER]) < 2:
        return []
    # Keep the requested action. A location next to another verb is insufficient.
    if need[0] in {"is", "are"}:
        need = need[1:] + need[:1]
    elif need[0] in {"do", "does", "should", "can"}:
        need = need[1:]
        if need[0] in {"i", "we", "you"}:
            need = need[1:]

    headings = {_heading_key(r): r for r in rows
                if r["line"] == 1 and r.get("file", "").endswith(".md")
                and re.match(r"#{1,6}[ \t]+\S", r["quote"]) and not r["quote"].endswith(".")}
    matches = []
    for row in rows:
        quote = row["quote"]
        line = _without_articles(words(quote))
        if (not quote.endswith(".") or ":" in quote or quote.startswith("#")
                or set(line) & {"not", "never", "without", "or", "instead", "except"}):
            continue
        place = next((i for i, w in enumerate(line) if w in _LOCATION), None)
        if place is None or place + 1 >= len(line):
            continue
        prefix = line[:place]
        if prefix == need:
            matches.append([row])
            continue
        # Resolve just one explicit pronoun against the adjacent ATX heading.
        # Both rows must be ranked, and confirm() will reopen both originals.
        heading = headings.get(_heading_key(row))
        if (not heading or heading["file"] != row["file"]
                or heading["document"] != row["document"] or not _adjacent(heading, row)
                or row["start"] != heading["end"] + row["line"] - 1):
            continue
        pronouns = [i for i, w in enumerate(prefix) if w in {"it", "them", "they"}]
        if len(pronouns) == 1:
            i, = pronouns
            title = _without_articles(words(heading["quote"]))
            if title and prefix[:i] + title + prefix[i + 1:] == need:
                matches.append([heading, row])
    return matches[0] if len(matches) == 1 else []


def select_scoped(question, rows, chains, rules):
    """Only a complete visible chain can explain a redirected subject."""
    tokens = words(question)
    if set(tokens) & {"why", "not", "never", "and", "or", "who", "without"}:
        return []
    target = subject(question)
    if not target:
        return []
    definitions = {}
    redirects = set()
    candidates = [path for path in chains if len(path) > 1]
    prose = []
    for row in rows:
        if rules[row["document"]] == "prose":
            prose.append(row)
        else:
            label, sep, body = row["quote"].partition(": ")
            if sep and body.startswith("see "):
                if names_label(target, label):
                    redirects.add(row["evidence_id"])
            elif sep:
                candidates.append([row])
            elif ":" not in row["quote"]:
                prose.append(row)
    for path in candidates:
        label = path[0]["quote"].partition(": ")[0]
        if names_label(target, label):
            # Distinct full paths (including two different sources for the
            # same terminal) cannot break a tie on each other's behalf.
            definitions[tuple(r["evidence_id"] for r in path)] = path
    # A missing hop cannot be replaced by prose about the same subject
    # or by another hit whose singular form happens to match.
    if redirects - {ids[0] for ids in definitions}:
        return []
    if definitions:
        return next(iter(definitions.values())) if len(definitions) == 1 else []

    if tokens[:1] == ["where"]:
        return _location_support(tokens, prose)
    return select(question, prose, [])


def paths_for(c, pin, question, search, hits, literal_only):
    if hasattr(search, "paths"):
        return search.paths(c, pin, seed_aliases(c, pin, question), [] if literal_only else hits)
    # Preserve the original API for the archived v1.3 application.
    return [{"steps": ["SEE_ALSO", "DEFINES"], "rows": path}
            for path in expand(c, pin, question, search)]


def ask(c, question, *, expect=None, generation=None, graph=True, trace=None, passages=False,
        backend=None, literal_only=False):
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
        paths = paths_for(c, pin, question, search, hits, literal_only) if graph else []
        chains = [path["rows"] for path in paths]
        cfg = getattr(search, "cfg", {})
        scoped = cfg.get("version") == "1.5"
        # Evaluation only. Never expose ranked neighbors as citations.
        if trace is not None:
            trace.update(ranked=[r["evidence_id"] for r in rows],
                         expanded=[[r["evidence_id"] for r in path] for path in chains])
        if passages:
            support = rows + [r for path in chains for r in path if r not in rows]
        elif scoped:
            support = select_scoped(question, rows, chains, cfg["rules"])
        else:
            support = select(question, rows, chains)
    if not support or not confirm(c, pin, support, search):
        return withheld
    if passages:
        return {"status": "search_results", "scope": pin[0], "release": pin[1],
                "generation": pin[2], "passages": hits,
                "paths": paths}
    matched = next((path for path in paths if path["rows"] == support), None)
    return {"status": "answered", "answer": support[-1]["quote"],
            "answer_evidence_id": support[-1]["evidence_id"], "evidence": support,
            "scope": pin[0], "release": pin[1], "generation": pin[2],
            "path": matched["steps"] if matched else [],
            **({"seed": matched["seed"]} if scoped and matched else {})}
