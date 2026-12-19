# Semantic contract v0.1

This version defines replayable text and evidence. `ingest.py` emits a JSON
projection of a single scope. Each revision nests its source units, each
unit nests its passages, and each passage carries one exact evidence span.
The graph rules below govern a later consumer. This worker emits no graph.

## Identity and serialization

Use lowercase hexadecimal SHA-256. Canonical JSON is UTF-8 with sorted object
keys, no optional whitespace, unescaped Unicode, and no trailing newline.
Values here are strings, integers, nulls, arrays and objects. Order revisions
by fixture filename, units by source order and passages by increasing start.

`ID(kind, ...parts)` is `kind` followed by a colon and the SHA-256 of the
canonical JSON array `["v0.1", kind, ...parts]`. Each row below supplies
the tag and the ordered remaining array elements. Parent IDs include their tags.

| Field | Tag | Ordered parts |
| --- | --- | --- |
| `scope_id` | `scope` | fixed namespace key `lantern-vale` |
| `document_id` | `document` | scope ID, durable document key (`mica-vane` or `workshop`) |
| `revision_id` | `revision` | document ID, `raw_sha256` of the entire original file |
| `source_unit_id` | `unit` | revision ID, kind (`pdf-page` or `markdown`), physical page or JSON null |
| `passage_id` | `passage` | source unit ID, basis name, unit text SHA-256, start, end |
| `evidence_id` | `evidence` | passage ID, start, end, SHA-256 of the UTF-8 quote |

Original bytes decide revision identity **before** extraction, decoding or
normalization. An identical file in the same document retains its revision
ID. The filename, display edition and printed label are metadata. A byte
change yields a different revision even if extracted text is unchanged.
A change to extraction that affects unit text changes passage and evidence
IDs. A change to the normalization or segmentation rules requires a new
basis name. Incompatible identity or relationship changes require a new
contract version.

The stable projection includes the frozen inventory digest and relative
filename for provenance. Store the run UUID, UTC start, implementation
versions, status and diagnostics separately. Exclude host paths, clocks,
run order, dependency versions and transient parser handles from identity.

## Locator basis and replay

`lines-nfc-lf-v1` uses the following rules.

1. Start with the exact bytes named by the revision under `fixtures/input`.
   Check both the inventory and the raw SHA-256 before parsing anything.
2. For PDF use Docling textline cells in the order returned on each original
   page. Join cells with one LF, including the visible footer. Require the
   original, contiguous, one-based integer page ordinals and expected count.
   A printed label is a separate string taken only from an explicit
   `Page A-<digits>` line matching the frozen source. Preserve null when
   absent. Never derive a label from an ordinal or renumber after filtering.
   Markdown is one unit decoded as strict UTF-8, including any trailing LF.
   Both page fields are null for Markdown.
3. Convert CRLF and lone CR to LF, then apply Unicode NFC. Preserve case,
   whitespace and blank lines. `text_sha256` hashes UTF-8 of this unit text.
   A passage is one nonblank line, excluding its LF. Count lines from one,
   including blank lines. Offsets count Unicode code points from zero in the
   unit text. Start is inclusive and end is exclusive. These are not byte
   offsets in the PDF.
4. To reopen evidence, match the scope, document, revision and source unit.
   Recheck the original hash and open the physical page or Markdown line.
   Reproduce its basis, check the unit hash, then require
   `text[start:end] == quote` and recompute both span IDs. A quote alone
   cannot disambiguate repeated text or editions.

For example, both definitions use line 2 and span `[9, 70)`. In r1 the
definition belongs to physical page 2, printed A-1. In r2 it belongs to
physical page 3, printed A-2. Their evidence IDs differ even though the
two quotes are identical.

## Directed relationships for a later graph

Only PostgreSQL with pgvector is planned. Store typed adjacency in PostgreSQL,
with scope and revision on each assertion and a stable assertion key for
attaching supporting evidence. Use revision-local term senses. A spelling
match never authorizes crossing scope or revision boundaries.

| Relationship | From → to | Meaning and required support |
| --- | --- | --- |
| `HAS_PASSAGE` | revision → passage | Structural containment through the passage's one source unit. Derived only from the verified lineage. Each passage has one owning revision. |
| `DEFINES` | passage → term sense | The passage explicitly gives the term's meaning. A mention or a redirect is insufficient. Require supporting evidence from the defining passage. |
| `SEE_ALSO` | term sense → term sense | An explicit directed reference. Preserve the source wording in evidence. This implies neither equivalence nor a reverse link. |
| `SUPPORTED_BY` | semantic assertion → evidence | Link a specific assertion to each exact supporting span in the same revision. At least one verified span is mandatory for each accepted `DEFINES` or `SEE_ALSO`. |

For a later graph-only acceptance test, start at the requested revision's
*indicator drift*, follow `SEE_ALSO` to *sensor offset*, then follow incoming
`DEFINES` to the glossary passage. Check containment and return evidence
for the redirect and the definition. The first reference is on unnumbered
physical page 1 in both revisions. The answer must use that revision's
definition page, without vector search.

## Unresolved and quarantine

- A missing or ambiguous term target remains unresolved. Preserve its
  literal wording, source evidence ID, revision, candidate IDs if known
  and reason for review. Omit the semantic edge from traversal. Never
  silently pick the newest revision or the nearest text match.
- Broken lineage, unverified bytes, missing or inconsistent page provenance,
  extraction failure, mismatched text or an invalid evidence span make the
  affected result ineligible for publication. Quarantine it with the failing
  check, source identifier when known and run identifier. Retry from the
  verified source after correction.
- The current worker rejects the entire fixture batch on verification or
  extraction failure. It emits a diagnostic on stderr, exits nonzero and
  emits no projection on stdout. This is a logical quarantine. There is no
  persistent review queue or semantic resolver yet.
