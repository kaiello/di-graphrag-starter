# Retrieval v1 verification checklist

- [x] Freeze the executable requirements in `acceptance.py`. Run the v0.1 smoke.
- [x] Verify public model artifacts, migrate and replay with `python -B demo.py setup`.
- [x] Check release lineage, publication races, rollback, graph support and
  eligibility via `python -B demo.py check` against a separate database.
- [x] Inspect all four search routes and authorize a source re-open using
  the [spec commands](../specs/retrieval-v1.md). Check the original 18 tests.
- [x] Use `python -B demo.py gate` once. Save the two raw transcripts and report
  citation compliance independently of retrieval correctness.

The gate was executed and stopped on the required abstention format. See the
[test record](../specs/run-v1.md#test-record-for-implementation-a5c6786).
