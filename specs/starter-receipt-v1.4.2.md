# Local conformance receipt · v1.4.2

[Runtime and launcher](https://github.com/kaiello/di-graphrag-starter/commit/6e7d251e503aad0653deadd4acde0def14c0334c) · [Pack contract](starter-v1.4.md) · [Historical v1.4.1 receipt](starter-receipt-v1.4.1.md)

This patch changes only `portable/pack.py` in the sixteen image inputs.
It keeps the v1.4 pack and stage versions and uses dedicated local tags
for both new builds. Shared relabeling applies only to staged copies
and the project work directory. Earlier projects and image tags remain intact.

## Replay and image identity

One Windows operator used CPython 3.12.7, Podman 5.7.1 on Linux amd64,
podman-compose 1.5.0, cached base and dependency layers, the digest-pinned
pgvector image and verified E5 files. Only synthetic inputs were used.
Use fresh tags and project keys on a shared engine.

```powershell
$env:DI_STARTER_TAG = '1.4.2'
python -B starter.py build
python -B starter.py images
python -B conform.py briarcheck142 examples/briar conformance/briar.json
```

Briar recorded the built images. For the local OCI rehearsal
the operator saved both archives, checked the embedded tags and configuration
IDs and removed only the temporary `handoff142` aliases before loading.
Both archive checksums passed. Mica used the reloaded tags. After import, Podman
inspection **by tag** showed new manifest digests. Inspection **by running
image ID** still showed the build digests, including in both original
conformance receipts. Both lookups agreed on Linux amd64 and the full
configuration IDs. No image was published.

```powershell
$env:DI_STARTER_TAG = 'handoff142'
python -B starter.py models
python -B starter.py images
python -B conform.py micacheck142 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micacheck142/receipt.json out/di14briarcheck142/receipt.json
```

| Role | Running image configuration ID on both runs |
| --- | --- |
| pipeline | `7761c8ad212d6ff7a9bd5d35dcb47f02380676ae5f002a640fd4af7504ed4a67` |
| query | `68690e34ba9ee352a8cbf959c6bd8addbb828168d896d0ba91bec514459da6e2` |
| db | `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341` |

| Role | Manifest by ID in both receipts | Manifest by tag after import |
| --- | --- | --- |
| pipeline | `sha256:a628f33ab2ee30b68e1e50d879bc3c84cc1765af4b87c4438cf477bcf412a6b8` | `sha256:0f1151cd84f0fef4c16da56c1d40b055f1ed507bf376ae61f9d171d54da28137` |
| query | `sha256:66283b40a2976722a0314e52bdd13f29ba69f5d422cedbe736bc87b8eaea7d28` | `sha256:c76281de3b3dac73dffdab5f1efa5413251adb1534fc91c184fc9fd0929db261` |
| db | `sha256:33198da2828a14c30348d2ccb4750833d5ed9a44c88d840a0e523d7417120337` | Separate pinned dependency |

| Local OCI archive | SHA-256 for this rehearsal only |
| --- | --- |
| `pipeline.tar` | `25d99f33ad5020fc6927df792ccc7b263ab7312b79b721491ef54a43a30891ec` |
| `query.tar` | `f5aa2d0c9afa1fac80c7cc45896dd8c999e1f125fdd67428da3bc6edaf14fd3d` |

## Database and citation checks

Both projects started at generation 0 with independent packs, volumes and
empty workspaces. Promotion selected r1 at generation 1. An identical
retry preserved the active seal. A changed source and a missing vector
were rejected before publication. One concurrent r2 promotion won and the
other failed its generation check. Wrong-release, unauthorized and stale
reads withheld evidence. Rollback selected r1 at generation 3 with both
releases sealed. The CLI comparator returned `ok` for the unmodified
receipts with disjoint source hashes and semantic IDs. A second check
used a temporary Mica copy with only its two manifest digest fields set to
the observed post-import tag digests. That comparison also returned `ok`.
The original receipts remained unchanged. Separate pack-derived tests
accepted coincident filenames and rejected shared bytes under other names.

| Pack | Edition | Rows | Pairs | Typed edges | Permits | Redirect, definition and procedure ranks |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| Briar | r1 | 7 | 7 | 11 | 10 | 1, 3, 1 |
| Briar | r2 | 10 | 10 | 14 | 11 | 1, 3, 1 |
| Mica | r1 | 8 | 8 | 12 | 12 | 1, 2, 1 |
| Mica | r2 | 11 | 11 | 15 | 12 | 1, 2, 1 |

All eight positive cases had complete retrieved support and an exact answer.
All twelve unsupported, partial-access and denied cases abstained. No false
answers were recorded. All four graph-disabled alias probes abstained.
The ranked passages already included the targets. Graph traversal supplied
the verified relation. These are known acceptance cases.

A separate host readback matched every stored row to a fresh extraction
from the original example pack and checked all twelve supports against
the independent keys. Spans below are zero-based and end-exclusive.

| Pack | Edition | Redirect page, line, span | Definition page, label, line, span | Procedure line, span |
| --- | --- | --- | --- | --- |
| Briar | r1 | 1, 2, `[21, 53)` | 2, B-1, 2, `[12, 61)` | 3, `[13, 58)` |
| Briar | r2 | 1, 2, `[21, 53)` | 3, B-2, 2, `[12, 60)` | 3, `[13, 58)` |
| Mica | r1 | 1, 2, `[30, 65)` | 2, A-1, 2, `[9, 70)` | 3, `[25, 89)` |
| Mica | r2 | 1, 2, `[30, 65)` | 3, A-2, 2, `[9, 70)` | 3, `[25, 89)` |

Both runs matched the corresponding v1.4.1 readbacks,
seals, ranked IDs, grant counts and final state. These checks used
the original receipts locally. The comparator requires an explicit
OS and architecture on both sides.

## Provenance

The build context hash covers the canonical JSON map of paths to SHA-256.
Other file hashes cover exact bytes. Local receipt hashes include
run-specific metadata. Keep full receipts under access control.

| Input | SHA-256 |
| --- | --- |
| 16-file context | `479592fac59ab3eb4126cdd6babfe2833f5e3c8b85ef2d59cbb43392ee55ddfb` |
| compose.starter.yaml | `fbd270b1ef099d71dde7bf95cddf1de2986b5f6660dda9895775ddf31e240947` |
| starter.py | `d8b485f889bef9dd0d5d26385f21c5294491447f8fe6ae99b51deeb934b0e45f` |
| compare_stores.py | `08e2cd01aef4a453abc989dc647b00f553b550c9ab7b6f91819b25df893bb4b2` |
| conform.py | `fb62c7508d874bc737fad7c81bcc06f7ff763dd65a81565d8bc9ba23fbcb4747` |
| portable/schema.sql | `961573a85567a76cd0f9b7f494252c73ec0a4f833959aa07344e17e7c8ad6db8` |
| portable/hba.conf | `23ce0f723da5c442dfaaf1849fa5888f03080779633df16c9cea4f1075e80994` |
| portable/ident.conf | `8ad460552fe36571d51389e77418a460e48ec5a28dea129a615c2959db9e70b9` |

| Field | Briar | Mica |
| --- | --- | --- |
| Run ID | `769d9977-e6cc-40b1-a731-b465cf34aa49` | `4cd4e7a1-d273-49e6-91ea-cf765622ba43` |
| Manifest | `170fee8f92e022cf4864879eeae4b950d4fc9959057d74b804b0ed4b43afecbb` | `c8b1432495695749a3ac0995cbe32e3aab8b74fafc08fa79e0e7b31cfdb58f80` |
| Mapping | `2d1553c2ba88183b757926f3a1f201adea8a37c4a4f9536e50bafb3ea4571b33` | `66bff050f7556c0bb0da61aa61dffde5dac1533ce8036a8827502d2905d36897` |
| Grants | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` |
| Independent truth | `499c9855942f2a88862ed1dca4c876198dac818d8e079a6cbfbe21224379da6d` | `dd139d52077df20f60a61edc9cb53c8ca6499112515b504d46e6097cf09e6ee1` |
| r1 seal | `f76d9a28d872554dd8b300fdd6faabceeb6df3606765af209d831a8e4f68015e` | `d367347d0e43d8396e8a2b433af733c6d5c3c9e6beb70ab28a9a14d60dcf2282` |
| r2 seal | `6d88449ee6ad93ef3206501665867258d74a3a8e9e89405d1bed7bfb9eb65d06` | `690d965a3d03a61206e4ce7c57341e40c5074a3318d0aa89ff6134798a13814c` |
| Local receipt | `c4c6da4a3c1306e7dc28cc7252d38a4af83831f9cd3f3be001435739c1313add` | `719d0768d69c538fcb61954c1867c123abd03355030bd48b3329397aa197e7ec` |

## Staged mounts and page evidence

- The provider forwarded the SELinux `z` flag on all 19 staged binds in
  the six Briar containers. Inspected each generated Podman create command
  and the effective read/write modes. The pipeline and loader ran as UID 0.
  Only the pipeline had write access to the work mount. Readers at UIDs
  65534, 1 and 2 had no work mount. All five workers opened the staged
  manifest and both E5 files. The engine reported SELinux disabled and
  rootless false. An independent rootless enforcing Linux host is still needed.
- A generated two-page synthetic PDF reopened six rows through Docling.
  The caption `Page Layout` reopened on physical page 2, B-1, line 1,
  span `[0,11)`. Four altered citations and twenty malformed or undeclared
  label examples were rejected. Unit tests also exercise multiline cells,
  declared alphabetic labels and a glossary definition starting with
  `page: verso.`. Review ambiguous words against the original before ingest.
- Replayed the terminal questions after rollback. Each answer reopened both
  rows at generation 3. Generation 1 returned `null` and graph-off abstained.

```powershell
python -B starter.py briarcheck142 ask "What does velvet hush mean?" --expect r1 --generation 3
python -B starter.py micacheck142 ask "What does indicator drift mean?" --expect r1 --generation 3
```

For each returned row use `python -B starter.py PROJECT source EVIDENCE_ID --expect r1 --generation 3`
with the matching project and ID. Repeat with generation 1 to check stale
access. Add `--no-graph` to each question for the ablation.

## Regression commands

```sh
git ls-files -z -- '*.py' | xargs -0 python -B -m py_compile
python -B -m unittest -v
python -B -m ingest --smoke
podman compose -p ingestp5142 run --rm --build -T ingest python -B -m ingest --smoke
podman compose -p ingestp5142 run --rm -T ingest python -B -m unittest -v
python -B demo.py setup
python -B demo.py check
python -B demo.py eval-nlq
python -B demo.py nlq "What does indicator drift mean?"
python -B demo.py nlq "What does indicator drift mean?" --no-graph
```

The Windows host ran `python -B -m py_compile` on the same 38 tracked Python
files. All 99 host tests and 18 legacy container tests passed. Both smokes
returned `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
For the legacy commands an isolated snapshot used a separate project
`di_regression142` and worker tag `regression142` to preserve previous
state. The v1.3 regression still answered 16/16 development positives and
2/11 formerly held-out positives exactly. Graph traversal completed 11/11
held-out support paths versus 9/11 without it. All four negatives abstained.

No second engine, native Linux host installation, cold or offline setup,
uncoached team trial, new generalization study or cloud deployment was
verified. The historical model-only failure remains on record. No model
generation or hosted inference was used.
