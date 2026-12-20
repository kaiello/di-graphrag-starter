"""Semantic v0.1 identities and native page extraction for generic packs."""
from hashlib import sha256
from io import BytesIO
import json
import unicodedata

CONTRACT = "v0.1"
BASIS = "lines-nfc-lf-v1"


class Rejected(ValueError):
    """No partial manifest may be published."""


def digest(data):
    return sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()


def identifier(kind, *parts):
    return kind + ":" + digest(canonical([CONTRACT, kind, *parts]))


def normalize(text):
    return unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))


def check_ordinals(ordinals, count):
    if any(type(n) is not int for n in ordinals) or ordinals != list(range(1, count + 1)):
        raise Rejected("missing, duplicated or reordered physical pages")


def source_unit(revision_id, page, label, text):
    kind = "markdown" if page is None else "pdf-page"
    unit_id = identifier("unit", revision_id, kind, page)
    text_hash = digest(text.encode())
    passages = []
    start = 0
    for line, quote in enumerate(text.split("\n"), 1):
        end = start + len(quote)
        if quote.strip():
            pid = identifier("passage", unit_id, BASIS, text_hash, start, end)
            passages.append({
                "passage_id": pid, "line": line, "start": start, "end": end, "quote": quote,
                "evidence_id": identifier("evidence", pid, start, end, digest(quote.encode())),
            })
        start = end + 1
    if not passages:
        raise Rejected("empty source unit")
    return {
        "source_unit_id": unit_id, "kind": kind, "physical_page": page,
        "printed_label": label, "text": text, "text_sha256": text_hash,
        "passages": passages,
    }


def native_pages(raw, count):
    from docling_parse.pdf_parser import DoclingPdfParser

    doc = DoclingPdfParser().load(BytesIO(raw))
    try:
        if doc.number_of_pages() != count:
            raise Rejected("physical page count mismatch")
        pages = list(doc.iterate_pages())
        check_ordinals([n for n, _ in pages], count)
        return [(n, [cell.text for cell in page.textline_cells]) for n, page in pages]
    finally:
        doc.unload()
