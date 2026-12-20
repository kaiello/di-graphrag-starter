# Self-serve terminal GraphRAG starter · proposed v1.4

**Design only.** These are requirements for the next milestone.
The [v1.3 runbook](run-nlq-v1.3.md) describes the executable Mica baseline.
This proposal adds no runtime commands, loader, images or cloud resources.

## Team handoff

DI maintains the versioned schemas, supported mapping rules, reference OCI
images, migration contract, sample configuration and conformance suite.
Delivery teams supply the text corpus, source inventory, declarative mappings,
access policy and independent expected answers. Teams should only have to
change inputs and configuration. New semantics outside the supported mapping
vocabulary require an explicit contract revision.

The proposed input manifest identifies the contract version, scope, candidate
release, source files, document and revision keys, format, original byte
digest and mapping version. The mapping describes how supported headings,
terms, references, procedures and explicit labels become typed records.
Keep access grants separate from document text. Reject unknown rule types,
missing or swapped files, invalid links and ambiguous identities. Treat
scanned pages without usable native text as unsupported. Never guess a
printed label.

## Four independently runnable stages

Use Compose to run two digest-pinned application images against a local
filesystem and PostgreSQL with pgvector. The pipeline image runs stages 1–3.
The query image runs stage 4 with a read-only login. The database runs as a
separate service. Persist versioned outputs between stages so a team can
validate and retry a failed step without changing code.

### 1. Ingest

Verify the exact inventory and original digests before parsing. Use Docling
for native text PDFs and deterministic text extraction for Markdown.
Emit the versioned projection and a passage inventory with stable scope,
document, revision, source unit, passage and evidence identifiers. Preserve
the original source identity, physical page and explicit printed label or
Markdown line, normalized text basis, span and quote digest. Separate run
timestamps from stable identity. Extend the [semantic contract](../contracts/semantic/v0.1/README.md)
through versioning. Quarantine incomplete or ambiguous batches before loading.

### 2. Embed

Produce one embedding per evidence ID and pinned model ID. Record the model
revision, tokenizer, dimensions, pooling, normalization and text prefixes.
Start with E5-small-v2, 384 dimensions, masked mean pooling and L2 normalization.
Use `passage: ` at index time and `query: ` at query time. Reuse only matching
artifacts. Reject mismatched profiles, missing vectors, duplicates or extra
IDs before publication.

### 3. Build, validate and load

Keep two operations independently testable within this stage.

- **Graph construction** reads the projection and declared mapping without
  database credentials. Emit a portable typed graph with HAS_PASSAGE,
  SEE_ALSO, DEFINES and SUPPORTED_BY relations. Resolve endpoints within the
  intended scope and revision. Verify direction, exact supporting spans and
  unambiguous alias keys. Withhold or quarantine unresolved claims.
- **Database loading** consumes the validated graph, projection, grants and
  embeddings. Apply checked migrations and load a candidate transactionally.
  Compare the stored identifiers, typed edges, source locators, vector
  coverage and digests with the input artifacts. Seal only a complete match.
  Require an unchanged generation to advance the active release pointer.
  A failed or competing load cannot publish partial state. Reapplying the
  same artifacts must create no duplicates or change the active generation.
  Rollback selects a previously verified release with a new generation.

### 4. Query

Derive identity, scope and active release from trusted runtime state. Caller
preconditions can only narrow access. Apply the same eligibility filters
before top-K, fusion and every graph hop. Use the release's encoder profile,
bounded typed expansion and a no-graph baseline. Distinguish ranked search
results from answer claims. For each claim, reauthorize the complete support
set at the same release generation and verify the original bytes, locator
and verbatim quote. Reject stale, contradictory or unsupported evidence.
Keep operational failures distinct from a normal abstention.

## Local acceptance gate

A second team starts from an empty database using the published image digests.
It supplies a different synthetic text corpus with two revisions, its own
manifest, mapping and access configuration, without changing either image
or editing Python or SQL. Record the image and input digests, exact commands,
readback counts and independent expected locators. Require all of the following.

1. Run the four stages from scratch. Repeat them unchanged and verify stable
   identifiers, row counts and release generation. A corrupt input or missing
   embedding must leave the active release intact.
2. Check one graph-dependent answer against independently authored source
   truth. Show the same question with expansion disabled and identify the
   missing support. Verify every hop and citation. Check one non-glossary
   answer, such as a procedural step, against its exact source.
3. Withhold an unsupported question and a question lacking one required
   grant. Confirm denied readers cannot reopen evidence. Distinguish genuine
   but non-answering passages from support for an answer.
4. Promote revision two, verify a changed fact or moved source locator and
   reject stale and wrong-release reads. Roll back and verify the prior
   content, access rules and locators. Old generations remain invalid.
5. Report target retrieval, complete support, exact answers, false answers
   and abstentions separately. Use fresh questions for new generalization
   claims. Prior Mica scores cannot satisfy this handoff.

## Deferred AWS profile

After local acceptance and separate approval, use versioned S3 objects for
source and stage artifacts, ECR for the same immutable images, private ECS
tasks on Fargate and an approved PostgreSQL service with a compatible
pgvector version. Keep pipeline and query permissions separate. Step
Functions may orchestrate the stages if needed. Consider Terraform or
OpenTofu for provisioning only after local conformance and approval.
No AWS resources, hosted inference, frontend or deployment are required
for the local gate.
