"""Original synthetic source. Reproduce the frozen bytes with ReportLab 4.4.9."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path

from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).parent
NOTE = b"""# Lantern Vale workshop

The two Mica vane manuals describe a fictional tabletop display.
A new field check moves the glossary in the second edition.
"""
REFERENCE = "indicator drift: see sensor offset."
DEFINITION = "sensor offset: the reading shown when the vane rests at zero."
MANUALS = {
    "r1": [
        (None, "Mica vane manual / Revision 1", REFERENCE),
        ("A-1", "Glossary", DEFINITION),
    ],
    "r2": [
        (None, "Mica vane manual / Revision 2", REFERENCE),
        ("A-1", "Field check", "Turn the paper dial until the blue dot appears."),
        ("A-2", "Glossary", DEFINITION),
    ],
}


def digest(data):
    return sha256(data).hexdigest()


def render(pages):
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(612, 792), invariant=1, pageCompression=0)
    pdf.setTitle("Mica vane manual")
    pdf.setAuthor("Lantern Vale (fictional)")
    expected = []
    for label, heading, body in pages:
        pdf.setFont("Helvetica-Bold", 18)
        pdf.drawString(60, 710, heading)
        pdf.setFont("Helvetica", 12)
        pdf.drawString(60, 660, body)
        lines = [heading, body]
        if label:
            lines.append("Page " + label)
            pdf.drawString(60, 52, lines[-1])
        pdf.showPage()
        expected.append({
            "printed_label": label,
            "text_sha256": digest("\n".join(lines).encode()),
        })
    pdf.save()
    return stream.getvalue(), expected


def originals():
    files = {"notes.md": NOTE}
    entries = {
        "notes.md": {"document": "workshop", "edition": "r1", "sha256": digest(NOTE)}
    }
    for edition, pages in MANUALS.items():
        name = f"mica-{edition}.pdf"
        data, expected = render(pages)
        files[name] = data
        entries[name] = {
            "document": "mica-vane",
            "edition": edition,
            "sha256": digest(data),
            "pages": expected,
        }
    manifest = {"scope": "lantern-vale", "file_count": len(files), "files": entries}
    yield ROOT / "manifest.json", (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    for name, data in files.items():
        yield ROOT / "input" / name, data


if __name__ == "__main__":
    for path, expected in originals():
        if path.read_bytes() != expected:
            raise SystemExit(f"Fixture mismatch: {path.name}")
        print(digest(expected), path.name)
