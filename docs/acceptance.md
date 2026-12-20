# Team acceptance and handback

[Start here](../README.md) · [Create a pack](corpus.md) · [Operate](operations.md) · [Private OCI transfer](images.md)

A successful tutorial proves one example on one host. For handoff, give a
delivery team the agreed Git revision, docs and release record. Have it run
without coaching, using its own synthetic files. Record every intervention
and rerun with a different operator after resolving blockers.

| Owner | Responsibility |
| --- | --- |
| DI | Versioned [contract](../specs/starter-v1.4.md), reference images, release metadata, test suite and decisions on new semantics. |
| ATOM, if designated | Approved private distribution, provenance, integrity records and access to artifacts. |
| Delivery team | Rights to the corpus, independent truth, mappings, grants, deployment, backups, costs, support and acceptance evidence. |

## Host checks

Run from the checkout root. The launcher uses the Python standard library.
`conform.py` also extracts the source independently on the host. Install
the pinned Docling dependencies into a dedicated Python 3.12 environment.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
.\.venv\Scripts\python.exe -B -m unittest -v
.\.venv\Scripts\python.exe -B -m ingest --smoke
```

Use the same interpreter for the commands below. Activate the environment
with `.\.venv\Scripts\Activate.ps1` if permitted, or substitute the full
interpreter path for `python`. The legacy smoke must report two passes over
three files and the digest in the [archived guide](../specs/legacy-commands.md#local-smoke).
GitHub Actions runs host unit tests and that smoke only.

## Verify the reference setup

Complete [source build](../README.md#quickstart) or [private import](images.md)
first. Keep the chosen `DI_STARTER_TAG` set and use new project keys.
Each gate creates a disposable project, including deliberate faults on
its **own copy**. Keep the supplied originals unchanged. An exit other
than zero, interrupted run or missing receipt is an incomplete gate.

```powershell
python -B starter.py images
python -B conform.py briarteam14 examples/briar conformance/briar.json
python -B conform.py micateam14 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micateam14/receipt.json out/di14briarteam14/receipt.json
```

Expect `PASS` twice, each ending on r1 generation 3, then `"status": "ok"`.
Across the two releases Briar has 17 evidence/model pairs and 25 edges.
Mica has 19 pairs and 27 edges. Each pack runs independently. The last
command compares only completed receipts for two **distinct** projects.
It requires disjoint corpus identities, including filenames, and identical
image metadata, including local digests. Use receipts from the same
engine and image pair for this isolation test. Compare configuration IDs
separately across OCI transfers where manifest digests may change.

## Independent team trial

1. Choose a new project, scope and unrelated vocabulary. Supply two
   revisions, `r1` and `r2`, in [one pack](corpus.md). The team project
   must use neither sample's files, stage outputs, truth, mounts, graph
   nor embeddings. Use two new native PDFs plus a Markdown procedure
   where possible. Change the answer or move its locator in r2.
2. Assign `reader` all rows and `outsider` none. Give `limited` the
   `SEE_ALSO` and `prose` classes in r1, then only `SEE_ALSO` in r2.
   Keep the definition private to `reader`. See the
   [grants format](../examples/briar/grants.json).
3. Before running, have another reader transcribe expected quotes and
   page or line locations directly from the originals. Keep this key out
   of the pack. Follow the [oracle format](../conformance/briar.json)
   with your own `alias`, `other` and `miss` questions. For each edition
   provide three objects in order for the redirect, definition and
   procedure. Include `file`, `quote`, `physical_page`, `printed_label`,
   `line`, `start` and `end`. Use null page fields for Markdown. Check
   the normalized spans independently. Keep the same question wording
   across editions. The alias must require a graph connection.
4. Run the gate with only your pack and key. For example, with inputs
   held outside the checkout and with a new project name, run

```powershell
python -B conform.py teamcheck14 ../team-pack ../team-truth.json
Get-FileHash -Algorithm SHA256 -LiteralPath out/di14teamcheck14/receipt.json
```

The fixed `r1`/`r2` names, three questions and login transitions are
requirements of this conformance exercise. They do not describe every
pack the regular CLI accepts. Do not weaken a failing oracle or edit
the runtime to count a pass.

## Acceptance record

- [ ] Record operator and date, Git SHA, OS, engine and Compose versions,
  fresh versus cached prerequisites and every assist. State the mode as
  **source rebuild** or **exact image replay**. For the latter, compare
  both running app IDs and architecture with the [pinned receipt](images.md).
- [ ] Record start at generation 0, isolated mounts and database, input
  hashes, profile, graph edges, model pairs and seals. Confirm stable
  rerun and no duplicates. Confirm rejection of corrupt bytes and a
  missing vector without changing the active release.
- [ ] Check the actual file, revision, page or line, span and quote of
  every supporting row. Compare with `--no-graph`. Record retrieval,
  complete support, exact answers, misses, false answers and abstentions
  separately. Require a grounded procedure, an unsupported miss, partial
  and denied reads, and a failed unauthorized reopen.
- [ ] Confirm one promotion winner, stale writer and read rejection,
  changed r2 evidence and successful rollback restoring r1 locators and
  grants under generation 3. Stop and restart, then repeat a pinned read.
- [ ] Return the signed decision or blocker, run ID, receipt SHA-256,
  observations, exceptions, support contact and follow-up owner through
  the approved channel. Retain original full receipts under access control.
  They include source text, grants and identifiers. Never paste them in a
  public issue or PR. Share a reviewed redacted summary when appropriate.

Use fresh unseen questions to judge answer quality. A complete support
path can still yield abstention. Earlier Mica evaluation retrieved all
11 supported targets but answered only 2 exactly.

## Engineering rehearsal

The launcher at [aa068ea](https://github.com/kaiello/di-graphrag-starter/commit/aa068eab67a0d6e918e494a73106ffaff805d994)
was exercised from a fresh local Git clone on Windows. Its empty model
directory was populated from the pinned public files. The engine already
had Python layers, prebuilt dependencies and pgvector. The v1.4 image
build context was unchanged. The source build reused layers and resolved
to the same application IDs as the [reviewed pair](images.md).

The Briar quickstart returned three bells on r1 page 2 and five on r2
page 3. Both r2 supports reopened. Restart preserved generation 2.
Unchanged replay kept the seal. Rollback restored r1 generation 3 and
withheld the stale r2 source. The independent sailing example used
only the generated Markdown files and its own grants. It returned the
two-pennant definition and sail-care step. The graph-disabled alias and
unsupported fee question abstained. Retirement was checked only on that
new disposable project after stopping it.

Both isolated conformance runs used the `handoff14` aliases and ended with
both editions sealed and r1 active at generation 3. The receipt comparison
returned `ok`. Both recorded the same 16-file build context with canonical
SHA-256 `2d638311f21d84ce0291b0b4799df1d8087862241c90e48128fbb000bdfa7ef2`.

| Project | Run ID | Evidence/model pairs | Typed edges | Grants |
| --- | --- | ---: | ---: | ---: |
| `briarteam14` | `751492bb-6dec-4aad-ad71-6ffd57c08d1c` | 17 | 25 | 21 |
| `micateam14` | `6d577fe0-c89e-4990-9449-237bab0d8950` | 19 | 27 | 24 |

The fresh Python environment reused cached wheels. All 69 host tests and
the two-pass ingest smoke passed. The legacy ingest container passed its
18 tests and produced the same manifest digest. The v1.3 database checks
and terminal evaluation passed their regression expectations. The earlier
held-out exact answer count remained 2 of 11.

These checks were performed by the implementation operator. The OCI
round trip reused the same engine. No independent team, second machine,
empty engine cache, offline installation or AWS environment was tested.
