# Bounded application answers v1.1

> Historical scope. The [terminal v1.3 specification](nlq-v1.3.md) and
> [current runbook](run-nlq-v1.3.md) supersede this as the main application
> path. The original commands and test records below remain for replay.

This amendment to [retrieval v1](retrieval-v1.md) covers the single question
“What is sensor offset?” in the synthetic manual. Preserve the frozen corpus,
release policy, graph semantics and [original failure](run-v1.md#test-record-for-implementation-a5c6786).

## Decision rules

1. Retrieve eligible evidence through the existing fusion query. An empty
   list means `no_verified_evidence`, including a withheld edition. Do not
   disclose which access control caused it.
2. If authentic rows are present but none gives the exact authored definition,
   return `insufficient_support`. A redirect alone cannot answer the question.
   Keep its evidence visible to the authorized reader. For both abstentions,
   return status `abstained`, model_called false and null prompt, raw and usage.
   Do not initialize or download Qwen, generate a reply or look up a citation.
3. When a definition is available, invoke the lazy Qwen factory once. Accept
   only an in-range evidence label with the verbatim answer-bearing quote.
   Reopen its evidence ID under the expected edition and compare all original
   evidence fields. Reject fabricated labels, altered quotes, non-answering
   evidence, missing or changed source rows and unjustified abstention.
   Operational failures must propagate as errors, never as empty results.
4. Keep `demo.py gate` as the two-generation compliance experiment. Preserve
   the failed v1 transcript byte-for-byte. Give every future report a new
   name under ignored `out/`. The distinct `demo.py app-gate` must exercise
   one real, verified r2 answer and deterministic withholding of r1. It must
   never claim that the model passed its abstention test.

## Tasks and acceptance

- Run `python -B -m unittest -v` and `python -B -m ingest --smoke`. Exercise
  both abstentions, lazy CLI wiring, exact citation versus answer relevance,
  labels through K=20, malformed citations and operational errors. Verify
  manual selection by document and edition, independent of input order.
  Reject missing, duplicate or lookalike manual records.
- Download assets to unique same-directory temporary files. Test concurrent
  attempts, a broken stream, digest failure, replacement failure and cleanup
  without touching a different caller's file.
- Run `python -B demo.py setup` to rebuild and `python -B demo.py check`
  to verify persisted candidate IDs and active r2 redirect-only permissions
  in a disposable database. Retain normal cleanup to surface connection leaks.
- Run `python -B demo.py app-gate` with the local model. Skip the historical
  compliance rerun. Compare the archived transcript digest before and after.
- Limit hosted CI to read-only checkout, Python 3.12 host unit tests and
  synthetic ingest smoke. Keep weights, raw reports and local paths out of Git.
