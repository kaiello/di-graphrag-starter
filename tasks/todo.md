# Terminal GraphRAG verification

Use the [current runbook](../specs/run-nlq-v1.3.md). The first two suites below
run locally in Podman. Hosted CI covers only host units and ingest smoke.

- [x] Check the real PostgreSQL and E5 paths with `python -B demo.py check`.
- [x] Compare the graph and no-graph baselines with `python -B demo.py eval-nlq`.
  Score the target, complete support and exact answer separately.
- [x] Reopen the r2 redirect and definition from the terminal. Confirm the
  same request without graph abstains. Check r1, wrong pins, denied readers,
  revocation, a changed span and conflicting synthetic definitions.
- [x] Inspect a held-out miss using `--passages` without an answer claim.
- [ ] Improve support selection on a new blind set. Preserve the original
  15 held-out cases as regression data after this first measurement.
- [ ] Demonstrate graph-specific recall beyond the tiny Mica corpus.

## Historical retrieval v1 verification checklist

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
