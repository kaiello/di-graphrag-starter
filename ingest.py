"""Synthetic-only ingest worker for the v0.1 contract."""
import argparse
from datetime import datetime, timezone
from hashlib import sha256
from importlib.metadata import version
from io import BytesIO
import json
from pathlib import Path
import platform
import re
import sys
import unicodedata
from uuid import uuid4

ROOT = Path(__file__).parent / "fixtures"
MANIFEST_SHA256 = "dadd843516790fcc47d726de861d0ab32411687a81f1c0a2504851c048e78d95"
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


def verified_manifest(root):
    manifest = root / "manifest.json"
    inputs = root / "input"
    if any(p.is_symlink() or p.is_junction() for p in (root, manifest, inputs)):
        raise Rejected("linked fixture path")
    raw = manifest.read_bytes()
    if digest(raw) != MANIFEST_SHA256:
        raise Rejected("unrecognized fixture manifest")
    return json.loads(raw)


def verified_file(root, name, inventory):
    """Only a filename from the pinned manifest may be opened."""
    if name not in inventory["files"]:
        raise Rejected("unknown fixture")
    path = root / "input" / name
    if path.is_symlink() or path.is_junction() or not path.is_file():
        raise Rejected(f"expected regular file: {name}")
    data = path.read_bytes()
    if digest(data) != inventory["files"][name]["sha256"]:
        raise Rejected(f"fixture digest mismatch: {name}")
    return data


def verified_inputs(root):
    """Verify the entire inventory before handing any bytes to either parser."""
    inventory = verified_manifest(root)
    names = {p.name for p in (root / "input").iterdir()}
    if len(names) != inventory["file_count"] or names != inventory["files"].keys():
        raise Rejected("fixture inventory mismatch")
    return inventory, {name: verified_file(root, name, inventory) for name in sorted(names)}


def check_ordinals(ordinals, count):
    if any(type(n) is not int for n in ordinals) or ordinals != list(range(1, count + 1)):
        raise Rejected("missing, duplicated or reordered physical pages")


def printed_label(lines, expected):
    labels = [m[1] for line in lines if (m := re.fullmatch(r"Page (A-[0-9]+)", line))]
    if labels != ([] if expected is None else [expected]):
        raise Rejected("missing, ambiguous or unexpected printed page label")
    return labels[0] if labels else None


def pdf_units(raw, expected):
    from docling_parse.pdf_parser import DoclingPdfParser

    parser = DoclingPdfParser()
    doc = parser.load(BytesIO(raw))
    try:
        if doc.number_of_pages() != len(expected):
            raise Rejected("physical page count mismatch")
        pages = list(doc.iterate_pages())
        check_ordinals([n for n, _ in pages], len(expected))
        units = []
        for (number, page), pin in zip(pages, expected, strict=True):
            lines = [cell.text for cell in page.textline_cells]
            label = printed_label(lines, pin["printed_label"])
            text = normalize("\n".join(lines))
            if digest(text.encode()) != pin["text_sha256"]:
                raise Rejected(f"unexpected text on physical page {number}")
            units.append((number, label, text))
        return units
    finally:
        doc.unload()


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


def project(root):
    inventory, data = verified_inputs(root)
    scope_id = identifier("scope", inventory["scope"])
    revisions = []
    for name, raw in data.items():
        entry = inventory["files"][name]
        document_id = identifier("document", scope_id, entry["document"])
        revision_id = identifier("revision", document_id, entry["sha256"])
        if name.endswith(".pdf"):
            try:
                units = pdf_units(raw, entry["pages"])
            except Exception as error:
                # Convert third-party failures at the parser boundary into a rejected batch.
                raise Rejected(f"{name}: {type(error).__name__}: {error}") from error
        else:
            units = [(None, None, normalize(raw.decode("utf-8")))]
        revisions.append({
            "file": name, "raw_sha256": entry["sha256"], "document": entry["document"],
            "document_id": document_id, "edition": entry["edition"], "revision_id": revision_id,
            "units": [source_unit(revision_id, *unit) for unit in units],
        })
    return {
        "contract": CONTRACT, "scope": inventory["scope"], "scope_id": scope_id,
        "fixture_manifest_sha256": MANIFEST_SHA256, "basis": BASIS, "revisions": revisions,
    }


def smoke_report(projection, checksum):
    manuals = [r for r in projection["revisions"] if r["document"] == "mica-vane"]
    if len({r["revision_id"] for r in manuals}) != 2:
        raise Rejected("expected two distinct manual revisions")
    targets = []
    for rev in manuals:
        for unit in rev["units"]:
            for passage in unit["passages"]:
                if passage["quote"].startswith("sensor offset:"):
                    targets.append([rev["edition"], unit["physical_page"], unit["printed_label"]])
    if targets != [["r1", 2, "A-1"], ["r2", 3, "A-2"]]:
        raise Rejected("unexpected definition locators")
    return {
        "passes": 2, "files": len(projection["revisions"]),
        "manifest_sha256": checksum, "targets": targets,
    }


def main(root=ROOT, *, smoke=False):
    run = {
        "run_id": str(uuid4()), "started_utc": datetime.now(timezone.utc).isoformat(),
        "python": platform.python_version(),
    }
    try:
        projection = project(root)
        output = canonical(projection)
        run["docling_parse"] = version("docling-parse")
        run["docling_core"] = version("docling-core")
        run["manifest_sha256"] = digest(output)
        if smoke:
            if canonical(project(root)) != output:
                raise Rejected("manifest replay mismatch")
            output = canonical(smoke_report(projection, run["manifest_sha256"]))
    except (OSError, ValueError, ImportError, RuntimeError) as error:
        print(json.dumps({**run, "status": "quarantined", "error": str(error)}), file=sys.stderr)
        return 1
    print(json.dumps({**run, "status": "ok"}), file=sys.stderr)
    print(output.decode())
    return 0


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--smoke", action="store_true", help="compare two passes and show targets")
    raise SystemExit(main(smoke=cli.parse_args().smoke))
