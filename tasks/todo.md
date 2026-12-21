# Terminal GraphRAG verification

## Self-serve handoff

See the [engineering receipt](../specs/starter-receipt-v1.4.2.md) and
[team trial checklist](../docs/acceptance.md). Follow the
[local acceptance gate](../specs/starter-v1.4.md#local-acceptance-gate).
DI supplies the contract, reference images and conformance suite. A delivery
team supplies the corpus, mappings, grants and independent answer key.

- [x] Run the unchanged pipeline and query images via local Compose with a
  second synthetic corpus and two revisions. No Python or SQL edits.
- [x] Inspect the versioned manifest, evidence IDs, source digests and
  locators, E5 index and matching query profile. Validate the typed graph
  separately from the database load.
- [x] Verify an empty-database load, identical rerun, failed load, competing
  promotion and rollback by comparing readback, counts and generations.
- [x] Demonstrate one graph-dependent answer against a no-graph comparison,
  one non-glossary answer and an unsupported question that abstains.
- [x] Independently reopen every citation. Verify authorization, removed
  grants, edition changes, stale references and original page or line spans.
- [x] Record image digests, commands and separate retrieval and answer scores.
  Keep cloud provisioning deferred until the handoff passes and is approved.

- [ ] Confirm licensing and distribution approval with the owner before
  transferring images or other artifacts.
- [ ] A delivery team independently repeats the gate on its own two-revision
  pack without editing the starter or using another team's data. Review its
  receipt and record any assistance needed.

## v1.5 bounded graph

- [x] Demonstrate graph-specific recall beyond Mica with frozen [Lantern](../specs/graph-receipt-v1.5.md)
  questions. Distinguish ranked, literal-alias and hit-seeded support at K=5.
- [x] Reopen all hops and withhold first, middle and last grants separately.
  Check rollback and the stale pin. Repeat v1.4 pack conformance.
- [x] Separate direct definitions from traversal, verify both real v1.5
  stores, inspect evaluation images and check location and context citations.
  See the [review checks](../specs/graph-review-v1.5.md).
- [ ] Leave morphology, number-word attributes, analytic phrases, negation
  and semantic roles for separate approval and a fresh question split.
- [ ] Have an independent evaluator author and run another blind set. Keep
  the 30 Lantern held cases and the original 15 Mica cases for regression.

## Mica v1.3 regression evidence

Use the [v1.3 runbook](../specs/run-nlq-v1.3.md). The first two suites below
run locally in Podman. Hosted CI covers only host units and ingest smoke.

- [x] Check the real PostgreSQL and E5 paths with `python -B demo.py check`.
- [x] Compare the graph and no-graph baselines with `python -B demo.py eval-nlq`.
  Score the target, complete support and exact answer separately.
- [x] Reopen the r2 redirect and definition from the terminal. Confirm the
  same request without graph abstains. Check r1, wrong pins, denied readers,
  revocation, a changed span and conflicting synthetic definitions.
- [x] Inspect a held-out miss using `--passages` without an answer claim.
- [x] Exercise punctuated aliases in a disposable PostgreSQL session, preserve
  the original Mica graph key and reject partial and reversed labels. Check
  keyword ordering, empty token handling and normalized split overlap.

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
