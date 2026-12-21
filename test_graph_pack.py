"""Synthetic v1.5 contract tests. No benchmark files, database or model required."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from di_text import Rejected, canonical, digest, identifier
from portable import pack, pipeline


class GraphPackTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))
        sources = self.root / "sources"
        sources.mkdir()
        self.entries = []
        for name, text in (("index", "moon key: see shell-mark."),
                           ("bridge", "Shell Mark: see bead notch."),
                           ("legend", "bead notch: the hollow in the rim.")):
            raw = (text + "\n").encode()
            (sources / (name + ".md")).write_bytes(raw)
            self.entries.append(dict(document=name, revision="a", file=name + ".md",
                                     sha256=digest(raw), format="markdown", labels=[]))
        self.manifest = dict(version="1.5", scope="tokens",
                             releases={"red": self.entries, "blue": self.entries})
        self.mapping = dict(version="1.5", documents={e["document"]: "glossary" for e in self.entries})
        self.grants = dict(version="1.5", releases={
            rel: dict(reader=["*"], limited=["SEE_ALSO"], outsider=[]) for rel in ("red", "blue")})

    def config(self):
        for name, value in (("manifest", self.manifest), ("mapping", self.mapping),
                            ("grants", self.grants)):
            (self.root / (name + ".json")).write_bytes(canonical(value))
        return pack.config(self.root)

    def test_three_claims_have_exact_typed_endpoints_and_individual_support(self):
        cfg = self.config()
        self.assertEqual(cfg["version"], "1.5")
        projection = pack.project(cfg, "red", self.root)
        rows = {r["document"]: r for r in projection["rows"]}
        self.assertEqual(len({r["revision_id"] for r in rows.values()}), 3)
        a, b, c = (identifier("term", cfg["scope"], "red", name)
                   for name in ("moon key", "shell mark", "bead notch"))
        edges = []

        def edge(kind, src, dst):
            key = identifier("edge", kind, src, dst)
            edges.append([key, kind, src, dst])
            return key

        for doc, kind, src, dst in (("index", "SEE_ALSO", a, b),
                                    ("bridge", "SEE_ALSO", b, c),
                                    ("legend", "DEFINES", rows["legend"]["passage_id"], c)):
            row = rows[doc]
            edge("HAS_PASSAGE", row["revision_id"], row["passage_id"])
            edge("SUPPORTED_BY", edge(kind, src, dst), row["evidence_id"])
            self.assertEqual(pack.links(row, "glossary", "1.5"), (kind, (src, dst)))
        self.assertEqual(pack.graph(cfg, projection)["edges"], sorted(edges))
        self.assertNotEqual(pack.term(rows["index"], "moon key", "1.5"),
                            pack.term({**rows["index"], "release": "blue"}, "moon key", "1.5"))

    def test_exclusions_remove_only_requested_hops_even_with_wildcard(self):
        for excluded in ("index", "bridge", "legend"):
            with self.subTest(excluded=excluded):
                self.grants["releases"]["red"]["limited"] = dict(
                    classes=["*"], exclude_documents=[excluded])
                cfg = self.config()
                for rel in ("red", "blue"):
                    projection = pack.project(cfg, rel, self.root)
                    grants = pack.graph(cfg, projection)["permits"]
                    for row in projection["rows"]:
                        eid = row["evidence_id"]
                        self.assertIn(["reader", eid], grants)
                        self.assertNotIn(["outsider", eid], grants)
                        denied = excluded if rel == "red" else "legend"
                        self.assertEqual(["limited", eid] in grants, row["document"] != denied)

    def test_grant_keys_and_classes_are_closed_and_release_local(self):
        self.manifest["releases"]["red"] = self.entries[:-1]
        for grant in ({"classes": ["*"]}, {"exclude_documents": []},
                      {"classes": ["*"], "exclude_documents": [], "role": "reader"},
                      *({"classes": ["*"], "exclude_documents": excluded} for excluded in
                        (["legend"], ["bridge", "bridge"], "index", [None], [[]])),
                      *({"classes": classes, "exclude_documents": []} for classes in
                        (["bad"], ["*", "prose"], ["prose", "prose"], None))):
            self.grants["releases"]["red"]["limited"] = grant
            with self.subTest(grant=grant), self.assertRaises(Rejected):
                self.config()

    def test_legacy_contract_has_no_chains_cross_document_links_or_object_grants(self):
        self.mapping["version"] = "1.4"
        with self.assertRaisesRegex(Rejected, "pack version"):
            self.config()
        self.manifest["version"] = self.grants["version"] = "1.4"
        cfg = self.config()
        with self.assertRaisesRegex(Rejected, "unresolved"):
            pack.graph(cfg, pack.project(cfg, "red", self.root))
        self.grants["releases"]["red"]["limited"] = dict(classes=["*"], exclude_documents=[])
        with self.assertRaisesRegex(Rejected, "invalid grant"):
            self.config()

    def test_foreign_rows_rejected_even_if_the_bytes_are_shared(self):
        cfg = self.config()
        projection = pack.project(cfg, "red", self.root)
        row = projection["rows"][0]
        for change in ({"release": "blue"}, {"scope": "other"}, {"revision_id": "stale"}):
            with self.subTest(change=change), self.assertRaisesRegex(Rejected, "foreign revision"):
                pack.graph(cfg, {**projection, "rows": [{**row, **change}, *projection["rows"][1:]]})

    def test_no_cycles_dangling_or_over_depth_paths(self):
        for bad in ("bead notch: see bead notch.", "bead notch: see shell mark.",
                    "bead notch: see moon key.", "bead notch: see absent.",
                    "bead notch: see final.\nfinal: another mark.",
                    "bead notch: a mark.\nMOON-KEY: another mark."):
            with self.subTest(text=bad), self.assertRaises(Rejected):
                raw = bad.encode()
                (self.root / "sources/legend.md").write_bytes(raw)
                self.entries[-1]["sha256"] = digest(raw)
                cfg = self.config()
                pack.graph(cfg, pack.project(cfg, "red", self.root))

    def test_handoffs_follow_pack_version_and_reject_downgrade(self):
        self.config()
        work = self.root / "work"
        for stage in ("ingest", "graph"):
            pipeline.execute(stage, "red", None, self.root, work)
            body = pack.decode((work / "red" / (stage + ".json")).read_bytes())
            self.assertEqual(body["version"], "1.5")
        path = work / "red/ingest.json"
        old = pipeline.envelope("ingest", pack.decode(path.read_bytes())["payload"], None, "1.4")
        pipeline.save(path, old)
        with self.assertRaisesRegex(Rejected, "ingest mismatch"):
            pipeline.execute("graph", "red", None, self.root, work)
