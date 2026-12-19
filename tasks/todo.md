# Retrieval v1 verification checklist

- [ ] Freeze the executable requirements in `acceptance.py`. Run the v0.1 smoke.
- [ ] Verify public model artifacts, migrate and replay with `python -B demo.py setup`.
- [ ] Check release lineage, publication races, rollback, graph support and
  eligibility via `python -B demo.py check` against a separate database.
- [ ] Inspect all four search routes and authorize a source re-open using
  the [spec commands](../specs/retrieval-v1.md). Check the original 18 tests.
- [ ] Use `python -B demo.py gate` once. Save the two raw transcripts and report
  citation compliance independently of retrieval correctness.
