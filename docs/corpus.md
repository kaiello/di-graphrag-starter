# Bring your own text pack

[Start here](../README.md) · [Operate the stack](operations.md) · [Team acceptance](acceptance.md)

A pack is a directory containing `manifest.json`, `mapping.json`,
`grants.json` and a flat `sources/` directory. Start with a short synthetic
example in your domain. The same images can process supported packs
without Python or SQL edits. Use UTF-8 without a BOM or NUL for Markdown and all
three JSON files. Keep team data and answer keys outside Git.

The tutorial uses the 1.4 pack contract, also accepted by the v1.5
source build. For redirects across documents, switch all three configurations
together. Follow [author a v1.5 pack](../specs/run-graph-v1.5.md#author-a-v15-pack)
for the release-wide key, chain limit and optional document exclusions.

## Build a new pack from scratch

After preparing the images and E5 files in the README, run the blocks
below from the checkout root in PowerShell 7. Use a new directory and an
unused project name. This example creates only fictional sailing-club text
under the ignored `out/` directory.

```powershell
$pack = 'out/own-pack142'
if (Test-Path -LiteralPath $pack) { throw 'Choose an unused pack directory' }
New-Item -ItemType Directory -Path "$pack/sources" -Force | Out-Null
$terms = "harbor wink: see mooring signal.`nmooring signal: two silver pennants above the pier.`n"
$care = "Fold the canvas sail along the copper seam.`n"
Set-Content -LiteralPath "$pack/sources/terms.md" -Value $terms -Encoding utf8NoBOM -NoNewline
Set-Content -LiteralPath "$pack/sources/care.md" -Value $care -Encoding utf8NoBOM -NoNewline
$termsHash = (Get-FileHash -Algorithm SHA256 -LiteralPath "$pack/sources/terms.md").Hash.ToLowerInvariant()
$careHash = (Get-FileHash -Algorithm SHA256 -LiteralPath "$pack/sources/care.md").Hash.ToLowerInvariant()
@"
{
  "version":"1.4", "scope":"pennant-club",
  "releases":{"r1":[
    {"document":"signals","revision":"r1","file":"terms.md","format":"markdown","labels":[],"sha256":"$termsHash"},
    {"document":"care","revision":"r1","file":"care.md","format":"markdown","labels":[],"sha256":"$careHash"}
  ]}
}
"@ | Set-Content -LiteralPath "$pack/manifest.json" -Encoding utf8NoBOM
'{"version":"1.4","documents":{"signals":"glossary","care":"prose"}}' |
    Set-Content -LiteralPath "$pack/mapping.json" -Encoding utf8NoBOM
'{"version":"1.4","releases":{"r1":{"reader":["*"],"limited":["SEE_ALSO"],"outsider":[]}}}' |
    Set-Content -LiteralPath "$pack/grants.json" -Encoding utf8NoBOM
```

## Check the answer against both original lines

Stop on any nonzero exit. `init` snapshots the pack. The initial generation
is 0 and the first successful promotion advances it to 1.

```powershell
python -B starter.py ownpack142 init out/own-pack142
python -B starter.py ownpack142 replay r1 0
$answer = python -B starter.py ownpack142 ask "What does harbor wink mean?" --expect r1 --generation 1 | ConvertFrom-Json
$answer.answer
$answer.path
if ($answer.status -ne 'answered' -or $answer.evidence.Count -ne 2) { throw 'Missing support' }
foreach ($row in $answer.evidence) {
    python -B starter.py ownpack142 source $row.evidence_id --expect r1 --generation 1
}
python -B starter.py ownpack142 ask "What does harbor wink mean?" --no-graph
python -B starter.py ownpack142 ask "How should I fold the canvas sail?"
python -B starter.py ownpack142 ask "What is the harbor fee?"
python -B starter.py ownpack142 stop
```

| Probe | Expected result |
| --- | --- |
| Harbor wink | `SEE_ALSO` then `DEFINES`. Reopen `terms.md` lines 1 and 2. The answer is `mooring signal: two silver pennants above the pier.` |
| Same question without graph | `abstained`. Both lines may rank, but the required relationship is absent. |
| Sail care | `Fold the canvas sail along the copper seam.` from `care.md` line 1. |
| Harbor fee | `abstained` with no evidence. |

This one-release exercise checks the input format. Use the
[acceptance guide](acceptance.md) for the separate two-release team trial.

## Replace the example with your own files

1. **Inventory.** Choose a stable scope and document keys. For each release,
   list one revision per document. Scope, document, revision and release
   keys begin with a lowercase ASCII letter and use up to 63 lowercase
   letters, digits or hyphens. Use file stems of 1–91 lowercase ASCII
   letters, digits, underscores or hyphens, beginning with a letter or
   digit. Append `.md` or `.pdf`. Supply exactly the union of all files in
   `sources/`. Exclude links, extra files and test answers.
2. **Original bytes.** Hash each final file as above. Line-ending conversion
   changes this hash. Use UTF-8 Markdown with `"format":"markdown"` and
   `"labels":[]`. Each nonblank line becomes a passage, including headings.
   Keep complete statements on one line. Markdown markup stays in the quote.
   A leading `# Heading` can qualify a procedure on line 3 only when line 2
   is empty. Both lines must be retrieved, authorized and verified.
3. **Mapping.** Assign every document key exactly one rule. Use `prose` for
   ordinary text. Use `glossary` only when every colon-bearing line follows
   `term: definition.` or `alias: see term.`. Definition bodies can contain
   colons. Redirect targets cannot. Keys use ordered, case-folded word tokens,
   so `self-check` collides with `self check`. Keys must be unique within a
   release. In 1.4, redirects must point directly to definitions in the same
   document revision. A prose-only pack has no glossary edges.
4. **Access.** Give every release all three login entries. Use `[]` for
   no access, `["*"]` for all, or a list drawn from `prose`, `context`
   (glossary lines without colons), `SEE_ALSO` and `DEFINES`. Every claim
   in a redirect path requires access. The CLI uses `reader`.
5. **Revisions.** For changed bytes, give the file a new name and revision
   key under the same document key. Repeat unchanged file records exactly.
   Declare both releases and grants before initialization. If you change the
   pack later, initialize a new project. Follow [operations](operations.md)
   for promotion and rollback.

### Check native PDF labels

Inspect physical pages in the original, including unnumbered covers. Set
`"format":"pdf"` and list one label per physical page in order. This
read-only example checks the [Briar manifest](../examples/briar/manifest.json)
against the original bytes and prints its declared page order.

```powershell
$inventory = Get-Content -Raw -LiteralPath examples/briar/manifest.json | ConvertFrom-Json
$pdf = $inventory.releases.r2 | Where-Object format -eq 'pdf'
$hash = (Get-FileHash -Algorithm SHA256 -LiteralPath "examples/briar/sources/$($pdf.file)").Hash.ToLowerInvariant()
if ($hash -ne $pdf.sha256) { throw 'Original digest mismatch' }
ConvertTo-Json -InputObject $pdf.labels
```

The expected array is `[null,"B-1","B-2"]`. Verify the first page has no
printed label and pages 2 and 3 each have exactly one standalone line
`Page B-1` and `Page B-2` respectively. Labels use ASCII letters, digits
and hyphens. A standalone line such as `Page One` counts as a label.
Use `null` only for absent labels. A multiline Docling cell is checked line
by line. Unsupported standalone forms such as `Page A/1` and `Page 1 of 2`
are rejected. Retain ordinary prose such as `Page breaks are ignored.`
Ordinary headings like `Page Summary` and definitions like `page: verso.`
stay in the text. The [label rules](../specs/starter-v1.4.md#pdf-labels)
reserve declared words across the whole PDF. Check alphabetic labels
against the original manually, since an undeclared word can resemble a heading.
Never infer a printed label from a page number. Every page needs usable
native text in addition to any label. After ingest, inspect the page, line,
quote and offsets in `out/di14<project>/work/<release>/ingest.json`.
Lines and physical pages start at 1. Offsets count characters from 0 and
exclude the end position in NFC/LF text within the page or Markdown file.

## When the source shape differs

For scans, images, tables with layout-dependent meaning or other formats,
plan a parser or OCR adapter that preserves original bytes, stable locators
and independent source reopening. A converted Markdown file is a new
source and its line citations apply only to that file. New relationships
or cross-document links require a versioned mapping, validation, access
and retrieval changes plus conformance tests. See the
[pack contract](../specs/starter-v1.4.md) and
[semantic identities](../contracts/semantic/v0.1/README.md).
