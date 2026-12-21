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
GitHub Actions compiles tracked Python files, then runs host tests and that smoke.

## v1.5 source review

Use [the v1.5 runbook](../specs/run-graph-v1.5.md) for the new images.
Capture the two compatibility receipts, the cross-document v1.5 receipts,
the three traversal modes, source checks and document-exclusion test.
Verify the inspected application IDs in each report against the selected
pair. See the [review receipt](../specs/graph-review-receipt-v1.5.md). Keep synthetic oracle files outside the workers.
An [internally authored benchmark](../specs/graph-receipt-v1.5.md)
does not complete the uncoached trial below.

## Verify the reference setup

For the v1.4.2 reference, use its [pinned checkout](https://github.com/kaiello/di-graphrag-starter/tree/75ecab1e1c84d5a660bb7111128dd5d76f02968f).
Complete [source build](https://github.com/kaiello/di-graphrag-starter/blob/75ecab1e1c84d5a660bb7111128dd5d76f02968f/README.md#quickstart) or [private import](images.md)
first. Keep the chosen `DI_STARTER_TAG` set and use new project keys.
Each gate creates a disposable project, including deliberate faults on
its **own copy**. Keep the supplied originals unchanged. An exit other
than zero, interrupted run or missing receipt is an incomplete gate.

```powershell
python -B starter.py images
python -B conform.py briarcheck142 examples/briar conformance/briar.json
python -B conform.py micacheck142 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micacheck142/receipt.json out/di14briarcheck142/receipt.json
```

Expect `PASS` twice, each ending on r1 generation 3, then `"status": "ok"`.
Across the two releases Briar has 17 evidence/model pairs and 25 edges.
Mica has 19 pairs and 27 edges. Each pack runs independently. The last
command compares only completed receipts for two **distinct** projects.
It checks disjoint original byte hashes and semantic identities, with the
same embedding profile. Pack-local filenames may coincide. Each running
image must match by full configuration ID, Linux OS and amd64 architecture.
Valid manifest digests remain mandatory provenance in both receipts. A
digest change during OCI repacking is allowed. Check the archives and
approved IDs independently using [the transfer guide](images.md).
Older v1.4 receipts lack the OS field. Use their original comparator on the
[historical checkout](https://github.com/kaiello/di-graphrag-starter/tree/33e4148490333f4cb96034f055a1bef4e1d89628).
Never add a guessed platform to an old record.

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

The [v1.4.2 engineering receipt](../specs/starter-receipt-v1.4.2.md)
records the new image pair, local OCI replay, isolated conformance checks,
CLI and test results. Keep the [v1.4.1 receipt](../specs/starter-receipt-v1.4.1.md)
for prior runs. The [original handoff rehearsal](https://github.com/kaiello/di-graphrag-starter/blob/451940f2cb885098e8c05001ed5df03dc6dbca46/docs/acceptance.md#engineering-rehearsal)
used the historical v1.4 application images and is retained separately.

Those earlier runs used one operator and an existing engine. The later
[Fedora receipt](../specs/native-linux-v1.4.2.md) records a cold online
source build with rootless Podman and enforcing SELinux. A [second Fedora
guest](../specs/native-linux-v1.4.2.md#receiver-guest-b) imported that exact
application pair into an empty store and passed both packs and Moto. This
validates the Linux-built pair on two guests sharing physical hardware.
An uncoached team run, offline install and AWS deployment remain open.
