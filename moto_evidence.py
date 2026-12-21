"""Host-side staging and verified readback for the synthetic versioning rehearsal."""
from dataclasses import asdict, dataclass
from pathlib import Path

from di_text import canonical, digest, identifier
from moto_local import LocalError
from portable import pack


def check(condition, reason):
    if not condition:
        raise LocalError(reason)


@dataclass(frozen=True)
class Pin:
    bucket: str
    key: str
    version_id: str
    sha256: str


def key(item):
    return item["document"] + Path(item["file"]).suffix


def upload(store, cfg, root, *, order):
    """The caller supplies the publication chronology, independent of JSON key order."""
    check(isinstance(order, (list, tuple)) and len(order) == len(cfg["releases"])
          and set(order) == cfg["releases"].keys(), "invalid_release_order")
    # Digest authority is the trusted inventory, never an ETag or GET response.
    raw = {name: pack.original(root, item) for name, item in cfg["files"].items()}
    store.create()
    pins = {}
    for rel in order:
        for item in cfg["releases"][rel]:
            name = item["file"]
            if name not in pins:
                version = store.put(key(item), raw[name])
                pins[name] = Pin(store.bucket, key(item), version, item["sha256"])
    return pins


def download(store, pins, item):
    pin = pins.get(item["file"])
    check(pin is not None and pin.bucket == store.bucket and pin.key == key(item)
          and pin.sha256 == item["sha256"], "invalid_object_binding")
    return store.get(pin.key, pin.version_id, item["sha256"])


def materialize(store, cfg, pins, original, target):
    # No original bytes from the fixture directory are copied into the stage.
    # The launcher sees this private temporary directory only after success.
    check(cfg["inputs"].keys() == {"manifest", "mapping", "grants"}, "config_changed")
    configs = {}
    for field, expected in cfg["inputs"].items():
        name = field + ".json"
        data = pack.read(original / name)
        check(digest(data) == expected, "config_changed")
        configs[name] = data
    files = {name: download(store, pins, item) for name, item in cfg["files"].items()}
    for name, data in configs.items():
        (target / name).write_bytes(data)
    (target / "sources").mkdir()
    for name, raw in files.items():
        (target / "sources" / name).write_bytes(raw)


def bindings(cfg, pins):
    """Describe every release association, including an unchanged Markdown revision."""
    result = []
    for rel, items in cfg["releases"].items():
        for item in items:
            doc = identifier("document", cfg["scope"], item["document"])
            result.append({"scope": cfg["scope"], "release": rel, "file": item["file"],
                           "document_id": doc, "revision_id": identifier("revision", doc, item["sha256"]),
                           **asdict(pins[item["file"]])})
    return result


class Evidence:
    """The caller supplies a fixed, role-scoped worker, never an actor from a question."""

    def __init__(self, store, cfg, pins, query):
        self.store, self.cfg, self.pins, self.query = store, cfg, pins, query

    def reopen(self, rel, generation, ids, *, claimed=None):
        if not ids:
            return []
        opts = ("--expect", rel, "--generation", str(generation))

        def authorize():
            return [self.query("source", eid, *opts) for eid in ids]

        rows = authorize()
        if any(row is None for row in rows):
            return []
        if claimed is not None:
            check(canonical(rows) == canonical(claimed), "changed_evidence")
        # Check the entire required set before reading any object.
        for row, eid in zip(rows, ids, strict=True):
            item = self.cfg["files"].get(row["file"])
            check(row["scope"] == self.cfg["scope"] and row["release"] == rel
                  and row["evidence_id"] == eid and item in self.cfg["releases"][rel]
                  and row["raw_sha256"] == item["sha256"], "unbound_evidence")

        verified = []
        for row in rows:
            item = self.cfg["files"][row["file"]]
            raw = download(self.store, self.pins, item)
            matches = [r for r in pack.extract(self.cfg, rel, item, raw)
                       if r["evidence_id"] == row["evidence_id"]]
            check(canonical(matches) == canonical([row]), "source_mismatch")
            verified.append({**row, "object": asdict(self.pins[item["file"]])})
        # No partial support if the grant or active generation changed during I/O.
        return verified if canonical(authorize()) == canonical(rows) else []

    def ask(self, question, rel, generation, *, graph=True):
        result = self.query("ask", question, "--expect", rel, "--generation", str(generation),
                            *([] if graph else ["--no-graph"]))
        empty = {"status": "abstained", "evidence": []}
        if result == empty:
            return empty
        rows = result["evidence"]
        check(result["status"] == "answered" and rows and result["scope"] == self.cfg["scope"]
              and result["release"] == rel and result["generation"] == generation
              and result["answer"] == rows[-1]["quote"]
              and result["answer_evidence_id"] == rows[-1]["evidence_id"], "invalid_answer")
        evidence = self.reopen(rel, generation, [r["evidence_id"] for r in rows], claimed=rows)
        return {**result, "evidence": evidence} if evidence else empty
