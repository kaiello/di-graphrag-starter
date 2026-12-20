# Local evidence search v1.2

> Historical scope. The [terminal v1.3 specification](nlq-v1.3.md) and
> [current runbook](run-nlq-v1.3.md) supersede this as the main application
> path. The original commands and test records below remain for replay.

## Outcome and boundary

A local operator can search the synthetic Mica manual, follow an explicit
reference and inspect a verified citation. This card extends the CLI in
[retrieval v1](retrieval-v1.md) with a loopback-only page and read-only API.
The database remains socket-only. Preserve the [bounded answer policy](answers-v1.1.md)
and the [failed model-compliance record](run-v1.md#test-record-for-implementation-a5c6786).
No generation, model calls from the web service, PDF server, production identity,
real data, cloud deployment or shared multi-scope database.

## Review commitments

1. For reciprocal rank fusion, fetch up to min(4K, 80) eligible rows per lane
   before combining by evidence ID. Slice only after deterministic sorting by
   descending fused score and ascending ID. With K=1 a second-place candidate
   in both lanes must be able to beat two different single-lane winners.
2. All valid empty results have the same keys. Return null scope, release and
   generation, echo the requested route and return empty path and evidence
   arrays. Treat a missing pin, wrong edition, blank CLI text and no matches
   identically. Reject missing or blank API queries as invalid input.
3. Reuse ingest's link and junction checks on the fixture root, manifest,
   input directory and authorized file. Read only authorized source bytes.
   Verify the pinned manifest, digest and locator on every reopen.
4. Apply an additive migration for statement-level TRUNCATE guards on frozen
   tables, preserving migration 001's digest. Exercise actual PostgreSQL logins,
   view permissions and immutability. Document owner-checked views. Index
   reverse edge lookups. Revisit a release-first permit index before adding
   release-wide grant scans, since the existing key starts with principal
   and release. Make no speed claims from 8 or 11 passages.
5. PR #1 already describes the v1.1 answer policy, application gate, host CI
   and historical model failure. Continue distinguishing those test boundaries
   in this card and the next draft.

## HTTP contract

Serve only the page and its named assets at http://127.0.0.1:8765. Accept
same-origin browser requests and direct local JSON clients. Reject foreign
hosts, cross-origin requests and caller-supplied identity fields. A fixed
reader login represents everyone with local access. Anyone controlling the
checkout or Podman is trusted. No raw source download.

- POST `/v1/search` takes a JSON object with `text` (1–512 characters),
  optional `route` (lexical by default or graph), optional integer `k`
  (1–20) and optional expected edition `expect` (r1 or r2). A graph hit
  always returns the full redirect and definition pair. Reuse the CLI's
  scoped search and source verification.
- POST `/v1/evidence` requires the returned `scope`, `release`, `generation`
  and `evidence_id`. These are preconditions only. Independently derive
  the reader and current pin. Return the rechecked evidence row or the
  same 404 for unavailable, stale or unauthorized rows, including after
  reactivating the same release.
- Limit request bodies to 4 KiB. Refuse malformed, duplicate or unknown
  fields. Return a generic service error on a database or integrity failure.
  Never carry an old citation forward into new results.

## Delivery and acceptance

1. Write failing unit checks for rank pools, ties, empty shapes, paths and API
   validation. Run `python -B -m unittest -v` and `python -B -m ingest --smoke`.
2. Rebuild from the verified sealed v1 database. Exercise role boundaries,
   rollback and denied reopens in a disposable database with stored vectors.
   Keep the original model-backed integration suite separate.
3. Run `python -B demo.py web` and `python -B demo.py check-app`.
   Check the published port, malformed requests, real keyword and graph
   hits, source reopens, unavailable results and desktop/mobile browser flows.
   Keep the local app and database out of hosted CI.
4. Review the synthetic diff, publish the verified branch and open a draft
   without reviewer requests or a second merge.
