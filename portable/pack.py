"""Versioned, closed-world text pack. Query only opens a grant-checked file."""
import json
from pathlib import Path
import re

from di_text import (BASIS, Rejected, canonical, digest, identifier, native_pages,
                     normalize, source_unit)
from retrieval.nlq import phrase

VERSION = "1.4"
SCOPED_VERSION = "1.5"
MAX_CLAIMS = 3
TEAM = Path("/pack")
ROLES = {"reader", "limited", "outsider"}
CLASSES = {"prose", "SEE_ALSO", "DEFINES", "context"}


def require(ok, reason):
    if not ok:
        raise Rejected(reason)


def unique(pairs):
    data = dict(pairs)
    require(len(data) == len(pairs), "duplicate key")
    return data


def read(path):
    require(path.is_file() and not path.is_symlink() and not path.is_junction(), "unsafe file")
    return path.read_bytes()


def utf8(raw):
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise Rejected("invalid UTF-8") from exc
    require(not text.startswith("\ufeff"), "UTF-8 BOM")
    require("\0" not in text, "NUL in text")
    return text


def decode(raw):
    def invalid_constant(_):
        # Python accepts NaN and Infinity by default, but neither is JSON.
        raise Rejected("invalid JSON")

    text = utf8(raw)
    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_constant)
    except Rejected:
        raise
    except (ValueError, RecursionError) as exc:
        raise Rejected("invalid JSON") from exc


def generation(value):
    """Accept decimal PostgreSQL bigint pins. Zero is the unpublished state."""
    require(re.fullmatch("[0-9]{1,19}", value) and int(value) < 2**63, "invalid generation")
    return int(value)


def exact(obj, keys):
    require(isinstance(obj, dict) and set(obj) == set(keys.split()), "invalid fields")


def key(value):
    require(isinstance(value, str) and re.fullmatch("[a-z][a-z0-9-]{0,62}", value),
            "invalid key")
    return value


def config(root=TEAM):
    require(not any(p.is_symlink() or p.is_junction() for p in (root, root / "sources")),
            "linked pack")
    raw = {k: read(root / (k + ".json")) for k in ("manifest", "mapping", "grants")}
    manifest, mapping, grants = (decode(v) for v in raw.values())
    exact(manifest, "version scope releases")
    exact(mapping, "version documents")
    exact(grants, "version releases")
    version = manifest["version"]
    require(version in (VERSION, SCOPED_VERSION)
            and version == mapping["version"] == grants["version"], "pack version")
    scope = identifier("scope", key(manifest["scope"]))
    releases, rules, access = manifest["releases"], mapping["documents"], grants["releases"]
    require(isinstance(releases, dict) and releases and isinstance(access, dict)
            and releases.keys() == access.keys() and isinstance(rules, dict), "pack coverage")
    files, revisions, documents = {}, {}, set()
    for rel, entries in releases.items():
        key(rel)
        require(isinstance(entries, list) and entries, "empty release")
        seen = set()
        for item in entries:
            exact(item, "document revision file format sha256 labels")
            doc, rev = key(item["document"]), key(item["revision"])
            name, labels = item["file"], item["labels"]
            require(doc not in seen and isinstance(item["sha256"], str)
                    and re.fullmatch("[0-9a-f]{64}", item["sha256"]),
                    "ambiguous document or digest")
            require(isinstance(name, str) and re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,90}\.(pdf|md)", name)
                    and isinstance(labels, list), "invalid source")
            if name.endswith(".pdf"):
                require(item["format"] == "pdf" and labels and all(
                    x is None or (isinstance(x, str) and re.fullmatch(r"[A-Za-z0-9-]+", x))
                    for x in labels), "PDF labels")
            else:
                require(item["format"] == "markdown" and not labels, "Markdown format")
            require(files.setdefault(name, item) == item and revisions.setdefault(
                (doc, rev), item) == item, "revision collision")
            seen.add(doc)
            documents.add(doc)
        require(isinstance(access[rel], dict) and access[rel].keys() == ROLES, "invalid roles")
        for values in access[rel].values():
            if version == SCOPED_VERSION and isinstance(values, dict):
                exact(values, "classes exclude_documents")
                excluded = values["exclude_documents"]
                require(isinstance(excluded, list) and all(isinstance(d, str) for d in excluded)
                        and set(excluded) <= seen and len(set(excluded)) == len(excluded),
                        "invalid excluded documents")
                values = values["classes"]
            require(isinstance(values, list) and all(isinstance(v, str) for v in values)
                    and (values == ["*"] or
                         set(values) <= CLASSES and len(set(values)) == len(values)), "invalid grant")
    require(rules.keys() == documents and all(v in ("glossary", "prose") for v in rules.values()),
            "unknown or missing mapping")
    return {"version": version, "scope": scope, "files": files,
            "releases": releases, "rules": rules,
            "access": access, "inputs": {k: digest(v) for k, v in raw.items()}}


def original(root, item):
    raw = read(root / "sources" / item["file"])
    require(digest(raw) == item["sha256"], "original digest")
    return raw


# Reserve number words as well as digits and Roman numerals. A title
# such as "Page Summary" is otherwise indistinguishable from an alphabetic
# label. An explicit declaration anywhere in this PDF takes precedence.
NUMBER_WORDS = set("""
    zero one two three four five six seven eight nine ten eleven twelve thirteen
    fourteen fifteen sixteen seventeen eighteen nineteen twenty thirty forty fifty
    sixty seventy eighty ninety hundred thousand
""".split())


def label_candidate(line, declared):
    match = re.fullmatch(r"(?i)\s*page(?:\s*:\s*|\s+)(\S+)"
                         r"(\s+(?:of\s+\S+|of\d+|[/-]\s*\S+)|(?<=[/-])\s+\S+)?\s*", line)
    if not match:
        return False
    token, suffix = match.groups()
    word = token.removesuffix(".").casefold()
    # Only exempt an ordinary lower/title-case word, optionally ending
    # in a period. Keep codes, punctuation and pagination fail-closed.
    return (suffix is not None or word in declared or word in NUMBER_WORDS
            or re.fullmatch(r"[ivxlcdm]+", word) is not None
            or re.fullmatch(r"[A-Za-z][a-z]+\.?", token) is None)


def units(item, raw):
    if item["format"] == "markdown":
        yield None, None, normalize(utf8(raw))
        return
    labels = item["labels"]
    declared = {label.casefold() for label in labels if label is not None}
    for page, cells in native_pages(raw, len(labels)):
        label = labels[page - 1]
        # A Docling cell can span several lines. Check exactly the lines
        # that source_unit will cite, including CRLF and lone CR boundaries.
        text = normalize("\n".join(cells))
        require("\0" not in text and "\ufeff" not in text, "invalid page text")
        lines = text.split("\n")
        printed = [s for s in lines if label_candidate(s, declared)]
        require(printed == ([] if label is None else ["Page " + label]), "printed label")
        require(any(s.strip() and s not in printed for s in lines), "no native text")
        yield page, label, text


def extract(cfg, rel, item, raw):
    scope, doc, name = cfg["scope"], item["document"], item["file"]
    doc_id = identifier("document", scope, doc)
    rev = identifier("revision", doc_id, item["sha256"])
    for page, label, text in units(item, raw):
        unit = source_unit(rev, page, label, text)
        for span in unit["passages"]:
            suffix = f"#page={page}" if page else f"#L{span['line']}"
            yield {**span, "quote_sha256": digest(span["quote"].encode()), "basis": BASIS,
                   "physical_page": page, "printed_label": label, "file": name,
                   "source": "sources/" + name + suffix, "document_id": doc_id,
                   "document": doc, "revision_id": rev, "revision": item["revision"],
                   "scope": scope, "release": rel, "raw_sha256": item["sha256"],
                   "source_unit_id": unit["source_unit_id"], "text_sha256": unit["text_sha256"]}


def project(cfg, rel, root=TEAM):
    require({p.name for p in (root / "sources").iterdir()} == cfg["files"].keys(), "inventory")
    raw = {n: original(root, f) for n, f in cfg["files"].items()}
    rows = [row for item in cfg["releases"][rel]
            for row in extract(cfg, rel, item, raw[item["file"]])]
    require(len({r["evidence_id"] for r in rows}) == len(rows), "duplicate evidence")
    return {"inputs": cfg["inputs"], "scope": cfg["scope"], "release": rel,
            "rows": sorted(rows, key=lambda r: r["evidence_id"])}


def verify(cfg, pin, row, root=TEAM):
    scope, rel, _ = pin
    require(scope == cfg["scope"], "scope mismatch")
    require(row["release"] == rel and rel in cfg["releases"], "release mismatch")
    item = cfg["files"].get(row["file"])
    require(item in cfg["releases"][rel], "source outside release")
    matches = [x for x in extract(cfg, rel, item, original(root, item))
               if x["evidence_id"] == row["evidence_id"]]
    require(canonical(matches) == canonical([row]), "source mismatch")
    return row


def term(row, name, version=VERSION):
    label = phrase(name).strip()
    if version == SCOPED_VERSION:
        return identifier("term", row["scope"], row["release"], label)
    require(version == VERSION, "pack version")
    return identifier("term", row["revision_id"], label)


def links(row, rule, version=VERSION):
    if rule == "prose":
        return "prose", None
    quote = row["quote"]
    if ":" not in quote:
        return "context", None
    label, sep, rest = quote.partition(": ")
    require(sep and ":" not in label and rest.endswith("."), "malformed term")
    body = rest[:-1]
    require(phrase(label).strip() and phrase(body).strip(), "malformed term")
    if re.match(r"(?i)^\s*see\b", body):
        # Validate before tokenization can erase a colon or hide extra spaces.
        target = body[4:]
        require(body.startswith("see ") and ":" not in target and target == target.strip()
                and phrase(target).strip(), "invalid reference")
        return "SEE_ALSO", (term(row, label, version), term(row, target, version))
    return "DEFINES", (row["passage_id"], term(row, label, version))


def check_redirects(redirects, definitions, version):
    # Each label is unique. Every walk must terminate at a definition,
    # leaving one claim in the budget for that final edge.
    if version == VERSION:
        require(set(redirects.values()) <= definitions, "unresolved or cross-revision term")
        return
    for start in redirects:
        node, visited = start, set()
        while node in redirects:
            require(node not in visited, "redirect cycle")
            visited.add(node)
            require(len(visited) < MAX_CLAIMS, "redirect depth")
            node = redirects[node]
        require(node in definitions, "unresolved term")


def graph(cfg, projection):
    version = cfg.get("version", VERSION)
    rel = projection["release"]
    edges, permits, labels, definitions, redirects = [], [], set(), set(), {}
    if version == SCOPED_VERSION:
        require(rel in cfg["releases"] and projection["scope"] == cfg["scope"], "foreign release")
        revisions = {}
        for item in cfg["releases"][rel]:
            doc_id = identifier("document", cfg["scope"], item["document"])
            revisions[item["document"]] = identifier("revision", doc_id, item["sha256"])

    def add(kind, src, dst):
        edge = identifier("edge", kind, src, dst)
        edges.append([edge, kind, src, dst])
        return edge

    for row in projection["rows"]:
        doc = row["document"]
        if version == SCOPED_VERSION:
            require(row["scope"] == cfg["scope"] and row["release"] == rel
                    and doc in revisions and row["revision_id"] == revisions[doc], "foreign revision")
        eid = row["evidence_id"]
        add("HAS_PASSAGE", row["revision_id"], row["passage_id"])
        kind, ends = links(row, cfg["rules"][doc], version)
        if ends:
            label = phrase(row["quote"].split(":")[0])
            require(label not in labels, "ambiguous term")
            labels.add(label)
            if kind == "DEFINES":
                definitions.add(ends[1])
            else:
                redirects[ends[0]] = ends[1]
            add("SUPPORTED_BY", add(kind, *ends), eid)
        for role, allow in cfg["access"][rel].items():
            if isinstance(allow, dict):
                if doc in allow["exclude_documents"]:
                    continue
                allow = allow["classes"]
            if "*" in allow or kind in allow:
                permits.append([role, eid])
    check_redirects(redirects, definitions, version)
    return {"edges": sorted(edges), "permits": sorted(permits)}
