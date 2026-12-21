# Self-serve terminal GraphRAG starter · v1.4

Runtime v1.4.2 keeps the v1.4 pack and stage versions. See the
[patch receipt](starter-receipt-v1.4.2.md) for the current images.

Local acceptance contract. Preserve the [v1.3 Mica baseline](run-nlq-v1.3.md).
Each pack must run by itself on a new project, empty storage and a dedicated
database. No other pack, expected answers or evaluation code may enter the
image build context or worker mounts. Compare the two independent receipts
only after both runs. Require exact identities, typed endpoints, model pairs
and zero cross-project corpus overlap. Different teams may use the same
local filename. Original digests and semantic IDs must remain disjoint.
Compare every running image by configuration ID and platform and retain
the manifest digests as transport provenance. Publication and an
independent team's clean run remain separate gates.

## Team handoff

DI maintains the versioned schemas, supported mapping rules, reference OCI
images, migration contract, sample configuration and conformance suite.
Delivery teams supply the text corpus, source inventory, declarative mappings,
access policy and independent expected answers. Teams should only have to
change inputs and configuration. New semantics outside the supported mapping
vocabulary require an explicit contract revision.

The input manifest identifies the contract version, scope, candidate
release, source files, document and revision keys, format, original byte
digest and mapping version. The mapping describes how supported headings,
terms, references, procedures and explicit labels become typed records.
Keep access grants separate from document text. Reject unknown rule types,
missing or swapped files, invalid links and ambiguous identities. Treat
scanned pages without usable native text as unsupported. Never guess a
printed label.

## Local pack contract

Use the [Briar example](../examples/briar/manifest.json) as a structural
example. Each project snapshots one pack into its own directory at init.
Do not mix in another team's files or truth. All three UTF-8 JSON objects
require `"version": "1.4"`. Unknown fields and duplicate keys fail closed.
Keys for scopes, releases, documents and revisions start with an ASCII
lowercase letter and use up to 63 lowercase letters, digits and hyphens.

- `manifest.json` declares `scope` and `releases`. Each release lists one
  record per document with `document`, `revision`, `file`, `format`,
  `sha256` of the original bytes and `labels`. Repeat an unchanged record
  exactly. Under `sources/` use flat lowercase filenames with letters,
  numbers, underscores and hyphens plus `.md` or `.pdf`. The full inventory
  must equal the union of the declared filenames before parsing.
- Use UTF-8 without a BOM or NUL for JSON and Markdown. Malformed text
  and duplicate JSON keys fail closed. Use `markdown` with `[]` for Markdown.
  Use `pdf` with one entry per physical page in order. Use null when no
  label is printed. A declared
  label must match the only explicit `Page TOKEN` line on that page.
  The token contains ASCII letters, digits or hyphens. A full label-shaped
  line with different case or spacing fails validation. Longer prose such
  as `Page breaks are ignored.` retains its original place in the text.
  Check every normalized LF line within multiline Docling cells. Unsupported
  standalone labels such as `Page A/1` or `Page 1 of 2` fail validation.
  Native text only. Unsupported layouts, scanned pages, tables and OCR
  are outside the handoff.
- [mapping.json](../examples/briar/mapping.json) assigns exactly one
  `documents` rule per document. `prose` keeps each nonblank line, including
  Markdown headings. `glossary` maps `name: definition.` and
  `name: see target.` lines, keeping non-colon lines as `context`.
  Keep each statement on one line with a final period. Separate a
  colon-free term from its body with `: `. Definition bodies may contain
  further colons, as in `dial ratio: set to 2:1 when idle.` Redirects
  require lowercase `see ` followed by a nonempty, colon-free target
  without surrounding whitespace. Keys use ordered case-folded word tokens.
  Duplicate keys across a release, unresolved targets, cycles and
  cross-revision joins fail the whole graph. A procedure is ordinary prose.
- [grants.json](../examples/briar/grants.json) maps each release under
  `releases` to the fixed local logins `reader`, `limited` and `outsider`.
  Give each an explicit list drawn from `prose`, `context`, `SEE_ALSO` and
  `DEFINES`. Use `[]` for no access and `["*"]` for all. This is a class
  policy. A two-hop claim requires both grants in the same snapshot.

Preserve v0.1 identities for raw documents and normalized units, passages
and evidence. Offsets are zero-based, half-open Python character positions
within the normalized page or Markdown file. Physical pages and lines start
at one. Store both the raw and quote SHA-256. This graph version uses
`HAS_PASSAGE` from the revision to the passage through its unit.
`DEFINES` goes from passage to revision-local term, `SEE_ALSO` from alias term to target term
and `SUPPORTED_BY` from each assertion ID to its evidence ID. Use the
v0.1 identifier function with kinds `term` and `edge` over revision ID and
token key, or kind and endpoint IDs respectively. The release partitions
all rows. Read [the runnable steps](run-starter-v1.4.md) for the operator
boundary and limitations.

### PDF labels

Declare every printed label in physical order. Only one exact `Page TOKEN`
line is valid on a labeled page. Detection examines normalized lines and
preserves the full source text and offsets. A word declared anywhere in
the PDF is reserved case-insensitively, so a misplaced `Page Delta`
fails even on an otherwise unnumbered page.

For an undeclared single word after `Page` or `Page:`, accept a heading
or prose when it has at least two ASCII letters, lower or initial-capital
case and optionally one final period. Examples include `Page Layout`,
`Page notes.` and `page: verso.`. Reserve Roman numerals and the
[listed English number words](../portable/pack.py). Reject undeclared
codes, numeric forms and stand-alone pagination including `Page One`,
`Page A/1` and `Page 1 of 2`. This grammar cannot infer the intent of an
undeclared alphabetic heading or recognize arbitrary pagination layouts.
Inspect the originals when authoring the manifest. Exclude ambiguous layouts.

## Four independently runnable stages

Use Compose to run two application images pinned by local ID against a local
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

Only ingest creates missing stage directories. Reject parent traversal,
symbolic links and junctions in the stage path before reading or writing.
The local operator controls the directory tree during a run.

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

A read may pin a published generation in the range 1 through 2^63−1.
Source lookup requires both the release and generation. Writers can also
compare against 0 before first publication. The selector may use a first-line
Markdown heading with one empty line before the instruction. Both spans
must be eligible and reopened under the same pin. Require matching scope,
release, revision and source unit, with exactly two LF characters between
spans. A filtered intervening instruction cannot count as a blank line.

## Local acceptance gate

A second team starts from an empty database using the approved Linux
amd64 pair and verifies both running configuration IDs.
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
