# Local retrieval v1

> Historical scope. The [terminal v1.3 specification](nlq-v1.3.md) and
> [current runbook](run-nlq-v1.3.md) supersede this as the main application
> path. The original commands and test records below remain for replay.

## Objective and scope
Give a local operator verified text and PDF page links for the selected Mica
edition. A final optional, bounded CPU language model test follows retrieval.
The v0.1 ingest contract and corpus stay byte-identical. PostgreSQL 16 with
pgvector is the sole store. No hosted inference, actual manuals, UI, OCR,
infrastructure work or deployment. Limit writes to this project and its
dedicated local Podman resources. Stop after recording the two LLM cases.

## User surface and boundaries

Run from the checkout, using Python 3.12 and the local Podman Compose provider.

```
python -B demo.py setup
python -B demo.py check
python -B demo.py search graph "indicator drift"
python -B demo.py search lexical "sensor offset" --k 1
python -B demo.py search vector "instrument calibration bias" --k 1
python -B demo.py search fusion "sensor offset" --k 2
python -B demo.py gate
```

Queries accept text, a route, a bounded limit and optionally an expected edition
as a fail-closed precondition. Derive identity from the configured PostgreSQL
reader and resolve its grant and the active release once in a read-only
repeatable-read transaction. The CLI cannot choose a principal or scope.
Use no TCP listener or published port. Local operators who control Podman and
the checkout are trusted. They can see all original synthetic files. This is
a test of application authorization rather than isolation from the operator.

## Design and tasks
Use small typed rows with composite release keys, explicit joins and parameterized
SQL. Keep stable JSON and CLI diagnostics separate. For example, a page locator
contains `{"physical_page":3,"printed_label":"A-2","start":9,"end":70}`.
Use Python snake_case and standard unittest assertions. See [plan](../tasks/plan.md)
and [checklist](../tasks/todo.md). The executable contract is
[acceptance.py](../acceptance.py) and the command-level gate below.

1. Verify all three files and the pinned v0.1 projection, then persist its JSON,
   digest, scope and original revision hashes. Derive immutable r1 and r2 releases
   with the note shared. Project typed HAS_PASSAGE, DEFINES, SEE_ALSO and
   SUPPORTED_BY assertions with exact evidence. Accept only the authored
   redirect and definition spans for semantic support. Repeated or competing
   transactions must leave one exact set of IDs. No incomplete publication.
   Activate a sealed candidate with a generation compare-and-swap. Reject stale
   writers even after rollback. A request pinned before rollback retains its view.
2. Graph mode resolves one exact normalized alias, one directed redirect and one
   incoming definition with independent evidence. It must not load lexical or
   embedding scores. For each revision require page 1 with unknown printed label
   and glossary page 2/A-1 or 3/A-2 respectively. Reject redirect, footer and
   partial/neighbor spans as definition support. Unresolved aliases return empty.
3. PostgreSQL full-text ranking and exhaustive cosine search over eligible rows
   run independently. Fuse by reciprocal rank (constant 60) with stable ID ties.
   Materialize eligible rows before limits and graph joins. Prove that at least two
   higher-scored excluded hits cannot displace an allowed top-one result, an
   excluded graph target cannot leak and no grant or failed precondition yields
   no evidence. Demonstrate semantic recall on a query without lexical matches.
   Use intfloat/e5-small-v2 on CPU with 384 dimensions, query/passage prefixes,
   attention-mask mean pooling, L2 normalization and a 512-token limit.
4. Return a revision-bound, digest-checked relative PDF link with physical page,
   printed label, quote, offsets, original IDs and scores or graph path. Re-open
   by expected release and evidence ID, rechecking authorization and bytes.
   No file server. Old links must never resolve to a replacement edition.
5. Run two real local Qwen2.5-0.5B-Instruct CPU generations via the same retrieval
   entry point. Record the raw prompt, reply, evidence and validation result.
   Require verbatim evidence with a valid citation on the positive and abstention
   on the withheld case. Reject fabricated or mismatched citations independently
   of model self-report. Do not retry or tune after this gate. Keep the structured
   evidence authoritative and report model compliance separately.
