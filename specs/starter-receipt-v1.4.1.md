# Local conformance receipt · v1.4.1

[Runtime](https://github.com/kaiello/di-graphrag-starter/commit/9510019318324f16cdbd39b4536b44eca3575284) · [Host and comparator](https://github.com/kaiello/di-graphrag-starter/commit/ddae0da7341b923212c850b46634e22b4e3f8917) · [Pack contract](starter-v1.4.md) · [Historical v1.4 receipt](starter-receipt-v1.4.md)

The runtime patch changes four of sixteen image inputs. It retains pack
and stage version `1.4`. The launcher now defaults to tag `1.4.1`. The
reviewed v1.4 images and earlier projects were left intact.

## Replay and image identity

One Windows operator used CPython 3.12.7, Podman 5.7.1 on Linux amd64,
podman-compose 1.5.0, cached base and dependency layers, the digest-pinned
pgvector image and verified E5 files. Only synthetic inputs were used.
Use fresh tags and project keys on a shared engine.

```powershell
$env:DI_STARTER_TAG = '1.4.1'
python -B starter.py build
python -B starter.py images
python -B conform.py briarcheck141 examples/briar conformance/briar.json
```

Briar recorded the built images. For the local OCI rehearsal
the operator saved both archives, checked the embedded tags and configuration
IDs and removed only the temporary `handoff141` aliases before loading.
Both archive checksums passed. Mica used the reloaded tags. After import, Podman
inspection **by tag** showed new manifest digests. Inspection **by running
image ID** still showed the build digests, including in both original
conformance receipts. Both lookups agreed on Linux amd64 and the full
configuration IDs. No image was published.

```powershell
$env:DI_STARTER_TAG = 'handoff141'
python -B starter.py models
python -B starter.py images
python -B conform.py micacheck141 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micacheck141/receipt.json out/di14briarcheck141/receipt.json
```

| Role | Running image configuration ID on both runs |
| --- | --- |
| pipeline | `948eb4c6a2fd9cfc46f3f5150528fce0fc89beab02883174665585402d43d29e` |
| query | `d2bcb4a6a3ea618d0fa47a1bd4e92bfcf1f0c77680617858b397b59a486176a0` |
| db | `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341` |

| Role | Manifest by ID in both receipts | Manifest by tag after import |
| --- | --- | --- |
| pipeline | `sha256:3b128d92cb484f2eef2109efc0536d14213da6d279550c39edb552f2aa266b0c` | `sha256:babcb44681f64e4de6d13d4036ea2fdea5455353202a538baff4d756d57b9d2b` |
| query | `sha256:98616ded0d98745747fd02ce45979568ff7056b9d0ad481a744be9c69962bf1c` | `sha256:4a1a483e1ec56e8b45d243080f9be451dd749bf356d8b9a529daec3cde961d92` |
| db | `sha256:33198da2828a14c30348d2ccb4750833d5ed9a44c88d840a0e523d7417120337` | Separate pinned dependency |

| Local OCI archive | SHA-256 for this rehearsal only |
| --- | --- |
| `pipeline.tar` | `5bdc466657b51a8cef96b0eee50f6c769bda99d0cea5a362f5f85b7e56e0a61a` |
| `query.tar` | `5563a686e20c215040c219fd4cfe3d65e3d015d1d4f0b975630665c506c1c870` |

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

Both runs matched the corresponding historical handoff readbacks,
seals, ranked IDs, grant counts and final state. These checks used
the original receipts locally. The new comparator requires an explicit
OS and architecture on both sides.

## Provenance

The build context hash covers the canonical JSON map of paths to SHA-256.
Other file hashes cover exact bytes. Local receipt hashes include
run-specific metadata. Keep full receipts under access control.

| Input | SHA-256 |
| --- | --- |
| 16-file context | `2414d17e6b6cbd6641616ae17db35149d6f1b639d7a5a9cdea5d39b93f8a8298` |
| compose.starter.yaml | `7ae4646673639d60db49ec930e291e4dccafa96e7bf8fbc328cea47cf6bd35a1` |
| starter.py | `c4c4ce9d340a966711ed6e7c6fbaca15487383d4806ca52d63eb90459450e2ee` |
| compare_stores.py | `08e2cd01aef4a453abc989dc647b00f553b550c9ab7b6f91819b25df893bb4b2` |
| conform.py | `fb62c7508d874bc737fad7c81bcc06f7ff763dd65a81565d8bc9ba23fbcb4747` |
| portable/schema.sql | `961573a85567a76cd0f9b7f494252c73ec0a4f833959aa07344e17e7c8ad6db8` |
| portable/hba.conf | `23ce0f723da5c442dfaaf1849fa5888f03080779633df16c9cea4f1075e80994` |
| portable/ident.conf | `8ad460552fe36571d51389e77418a460e48ec5a28dea129a615c2959db9e70b9` |

| Field | Briar | Mica |
| --- | --- | --- |
| Run ID | `5368d5eb-7b5b-4efa-8266-a52026dbf9a3` | `9b0a9978-77f1-4548-8c57-8d92f1c7988f` |
| Manifest | `170fee8f92e022cf4864879eeae4b950d4fc9959057d74b804b0ed4b43afecbb` | `c8b1432495695749a3ac0995cbe32e3aab8b74fafc08fa79e0e7b31cfdb58f80` |
| Mapping | `2d1553c2ba88183b757926f3a1f201adea8a37c4a4f9536e50bafb3ea4571b33` | `66bff050f7556c0bb0da61aa61dffde5dac1533ce8036a8827502d2905d36897` |
| Grants | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` |
| Independent truth | `499c9855942f2a88862ed1dca4c876198dac818d8e079a6cbfbe21224379da6d` | `dd139d52077df20f60a61edc9cb53c8ca6499112515b504d46e6097cf09e6ee1` |
| r1 seal | `f76d9a28d872554dd8b300fdd6faabceeb6df3606765af209d831a8e4f68015e` | `d367347d0e43d8396e8a2b433af733c6d5c3c9e6beb70ab28a9a14d60dcf2282` |
| r2 seal | `6d88449ee6ad93ef3206501665867258d74a3a8e9e89405d1bed7bfb9eb65d06` | `690d965a3d03a61206e4ce7c57341e40c5074a3318d0aa89ff6134798a13814c` |
| Local receipt | `93b16a865d3324364587045b18810c739028e2be775c646ff575c4e58d737328` | `e13a8d400325bb38bcffa0219fdbf3ba10470925fcbc3d8e64fd2f5e7cc1daf0` |

## Additional engineering checks

- Followed the README quickstart and operations
  in `briarlab141`. Restart retained r2 generation 2, unchanged replay
  kept its seal and rollback restored three bells. The old r2 source
  returned `null`.
- “How do I wrap the brass mask for prop care?” returned the linen
  instruction. The heading and instruction reopened on lines 1 and 3 of
  `prop-care.md`. Neither a stale pin nor the restricted readers could
  supply that answer on r2. Unit checks excluded an intervening nonempty
  line, a space-only line, different revisions and a prior-release heading.
- The sailing-club pack on `ownpack141` used the
  imported pair. Unpinned ask and search withheld evidence after schema
  initialization at generation 0. The two-pennant definition and sail
  procedure passed. Both glossary rows reopened. Disabling traversal
  or asking for the harbor fee produced abstention. On Briar, explicit
  zero, negative and oversized pins failed on the live query CLI.
- A normal first boot reached PID 1 `postgres` on the private socket.
  On a separate real Compose stack the operator injected a readiness
  exception. The launcher preserved the error and stopped all six owned
  services, retaining their IDs and both volumes. Partial ownership and
  secondary cleanup errors were exercised with host test doubles.
- Nine launcher tests also ran under umask `0077` as UID 65534 on Linux
  tmpfs with capabilities dropped. The tests checked copy modes and
  unchanged originals. Actual Compose bind mounts used the Windows
  filesystem. Multiline PDF cell tests supplied synthetic cells. Both
  examples also exercised real Docling on the frozen PDFs.

## Regression commands

```sh
git ls-files -z -- '*.py' | xargs -0 python -B -m py_compile
python -B -m unittest -v
python -B -m ingest --smoke
podman compose -p ingestcheck141 run --rm --build -T ingest python -B -m ingest --smoke
podman compose -p ingestcheck141 run --rm -T ingest python -B -m unittest -v
python -B demo.py setup
python -B demo.py check
python -B demo.py eval-nlq
python -B demo.py nlq "What does indicator drift mean?"
```

The Windows host used `py_compile.compile` on the same 38 tracked Python
files. All 95 host tests and 18 legacy container tests passed. Both smokes
returned `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
For the legacy commands an isolated checkout used a separate project
`di_regression141` and worker tag `regression141` to preserve previous
state. The v1.3 regression still answered 16/16 development positives and
2/11 formerly held-out positives exactly. Graph traversal completed 11/11
held-out support paths versus 9/11 without it. All four negatives abstained.

No second engine, native Linux host installation, cold or offline setup,
uncoached team trial, new generalization study or cloud deployment was
verified. The historical model-only failure remains on record. No model
generation or hosted inference was used.
