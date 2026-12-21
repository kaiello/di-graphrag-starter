# Goal · A self-serve terminal GraphRAG starter

A delivery team should be able to bring text PDFs and Markdown, supply its
own manifest and mappings, and run the same reference images without editing
Python or SQL. Operators should be able to ask free-form questions about the
authorized corpus, inspect passages and get source-grounded answers to some
questions. When the evidence is insufficient, conflicting, stale or withheld,
the application should abstain. No frontend is planned.

**Measure the graph's contribution.** For [v1.5](specs/graph-v1.5.md),
allow at most three verified claims across documents in one release. Compare
the same ranked hits with no traversal, literal redirects and hit-seeded
traversal. Report complete support separately from exact answers. The
[internal Lantern run](specs/graph-receipt-v1.5.md) recovered all 21 held
support sets but answered only 16. A fresh independent trial remains open.

**Next review.** Start at [the README](README.md). The local implementation
includes a [rehearsal](docs/acceptance.md#engineering-rehearsal). Have a separate
team follow the [acceptance guide](docs/acceptance.md) without coaching,
using an unrelated two-revision corpus. Record whether they rebuilt from
source or verified the exact reviewed image IDs.
Review portability, isolation, promotion, rollback and exact evidence
separately from paraphrase quality. The earlier Mica holdout yielded
only 2 exact answers among 11 supported questions.

DI owns the versioned contract, reference images and conformance tests.
ATOM handles approved distribution if designated.
Delivery teams own their documents, mappings, access configuration and
expected answers.

## Local starter stages

1. Ingest native text with Docling for PDF and a deterministic Markdown reader.
   Produce a versioned manifest, passages, source locators and file digests.
2. Embed by evidence and model ID using pinned E5 assets and a compatible
   query encoder.
3. Build and validate a typed graph independently of the database loader.
   Load an immutable candidate into PostgreSQL with pgvector, read it back,
   then promote it atomically. Support identical reruns and rollback.
4. Query through a read-only terminal worker. Filter by access and release
   before ranking or traversal. Reopen the exact quote, revision, page or
   Markdown line and span for each factual claim.

Start locally with two OCI images, pipeline and query, plus Compose, local
files and PostgreSQL. See the [starter specification](specs/starter-v1.4.md)
for the handoff gate and the deferred AWS profile. No infrastructure or
real-corpus onboarding is part of this change.

## Prior baseline and limits

[Terminal v1.3](specs/nlq-v1.3.md) is tied to the synthetic Mica fixtures,
their pinned inventory and one authored glossary relationship. It combines
local E5 with keyword search, follows authorized references and can return
one exact line. `--passages` exposes ranked excerpts independently. The
v1.3 CLI cannot accept arbitrary team corpora or mappings.

The first held-out evaluation retrieved all 11 target passages. Graph
expansion supplied two more complete paths but added no held-out answers.
The selector answered 2 of 11 supported questions and abstained on all four
negatives. Keep measuring retrieval and answer quality separately against
the same baseline without graph expansion. See the [results](specs/run-nlq-v1.3.md#measured-results)
and [plan](tasks/plan.md).
