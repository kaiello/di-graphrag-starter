# Local Moto replay receipt · v1

[Rehearsal commands](../docs/moto.md) · [Acceptance criteria](moto-replay-v1.md) · [Core release identity](starter-receipt-v1.4.1.md)

The operator ran the optional command in a new Git worktree based on
`7008046b9a4e2088e6001501db5161e2827cc24d`. The tested code is
`7f52b70c87b48f66d04eb25868a031d33b29c2f9`. All inputs came from
the frozen synthetic [Briar pack](../examples/briar/manifest.json) and
[answer key](../conformance/briar.json).

## Observed environment

Windows, 64-bit CPython 3.12.7, Podman 5.7.1 with a Linux amd64 WSL
machine, podman-compose 1.5.0, PostgreSQL 16 with pgvector, Docling
Parse 4.7.1, Moto 5.2.7 and botocore 1.45.5. A fresh optional virtual
environment used a mix of cached and downloaded public wheels. The
existing two E5 files were copied into the new worktree and hash-checked.
The application build context stayed at 16 files with canonical SHA-256
`2414d17e6b6cbd6641616ae17db35149d6f1b639d7a5a9cdea5d39b93f8a8298`.

All running configurations matched the v1.4.1 release on Linux amd64.
This was a same-engine replay with new project volumes.

| Role | Configuration ID |
| --- | --- |
| pipeline | `948eb4c6a2fd9cfc46f3f5150528fce0fc89beab02883174665585402d43d29e` |
| query | `d2bcb4a6a3ea618d0fa47a1bd4e92bfcf1f0c77680617858b397b59a486176a0` |
| db | `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341` |

## Terminal run

```powershell
$env:DI_STARTER_TAG = '1.4.1'
$py = '.\.venv\Scripts\python.exe'
& $py -B moto_replay.py briarmoto1 --endpoint http://127.0.0.1:56147
Get-FileHash -Algorithm SHA256 -LiteralPath out/di14briarmoto1/moto-receipt.json
```

The command exited 0 with `passed`. Local receipt SHA-256 was
`9847d2f7aab361e5b3a0a3474a3f93cfb1d9a2bcfe44fbab6153fb5f3466e346`.
The temporary bucket was `di-briar-c1ec8a74f7fa4d63821578e6b4a015ae`.
Versions are evidence for this run only. Each replay creates new IDs.

| Original | Key | Moto VersionId | Manifest SHA-256 |
| --- | --- | --- | --- |
| `briar-r1.pdf` | `stage-calls.pdf` | `5b15cd04-2d24-4515-b255-efa3da365922` | `aa8baddba70a49dc390c0fe4a66528bb9f605d3f6496e5f612eceeb348a3f16b` |
| `prop-care.md` | `prop-care.md` | `226df45c-4f43-4f09-a43c-68197019d034` | `67580c8bbb88ea6ebd29da956e30f16c9faa02e0651d999e51bba779f8d44d00` |
| `briar-r2.pdf` | `stage-calls.pdf` | `9262e872-c0a9-485d-88cd-4b219b75c82d` | `492a61012b5fe0c98a4e065b3642dc41b72071526b5b7f0210d6a9a4a2c5b223` |

Both PDF versions were uploaded before staging. The test control returned
the r2 VersionId as latest on every edition check. The graph followed
`SEE_ALSO` then `DEFINES` for “What does velvet hush mean?” All redirect
citations were on page 1, line 2, span `[21,53)`.

| Release | Generation | Quoted definition | Physical / printed page | Span on line 2 |
| --- | ---: | --- | --- | --- |
| r1 | 1 | `curtain signal: three soft bells before the play.` | 2 / B-1 | `[12,61)` |
| r2 | 2 | `curtain signal: five soft bells before the play.` | 3 / B-2 | `[12,60)` |
| r1 | 3 | `curtain signal: three soft bells before the play.` | 2 / B-1 | `[12,61)` |

Rollback restored the entire r1 support pair, including its VersionId
and evidence IDs. The generation 1 link stayed stale. The Markdown
answer cited `prop-care.md`, line 3, span `[13,58)`. A separate readback
compared all seven returned supports to the original pack using
`pack.verify`, checked the three staged source files byte for byte and
matched the evidence rows, images and seals in the independent filesystem
control. The two database seals were

- r1 `f76d9a28d872554dd8b300fdd6faabceeb6df3606765af209d831a8e4f68015e`
- r2 `6d88449ee6ad93ef3206501665867258d74a3a8e9e89405d1bed7bfb9eb65d06`

The operator confirmed all six containers stopped. The local receipt and
database remain in the project. The standalone Moto objects were transient.

## Negative controls

- A missing VersionId, unavailable version and wrong-edition bytes raised
  `invalid_version`, `object_http_404` and `object_digest_mismatch`
  respectively. The valid local snapshot remained present. No alternate
  object or file was accepted.
- The limited reader, outsider, missing evidence ID, wrong edition and
  expired generation all withheld protected rows without an object GET.
  Graph-disabled and unsupported probes abstained.
- A separate live check rejected a nonlocal endpoint before connecting,
  refused an occupied loopback port without contacting the listener and
  rebound successfully twice. The Windows probe initially exposed a
  launcher cleanup race. The tested server now stops on control-pipe EOF.
- Host tests used controlled doubles for an authorization change during
  fetch, a failure on the second object read and altered span metadata.

## Regressions

```powershell
& $py -m pip check
& $py -B -m unittest -v
python -B -m unittest -v
& $py -O -B -m unittest test_moto_evidence test_moto_local
& $py -B -m ingest --smoke
podman compose -p ingestmoto142 run --rm -T ingest python -B -m ingest --smoke
podman compose -p ingestmoto142 run --rm -T ingest python -B -m unittest -v
python -B conform.py briarbase142 examples/briar conformance/briar.json
python -B starter.py briarbase142 stop
python -B conform.py micabase142 examples/mica conformance/mica.json
python -B starter.py micabase142 stop
& $py -B compare_stores.py out/di14micabase142/receipt.json out/di14briarbase142/receipt.json
```

All 43 tracked Python modules compiled. Both host environments passed
109 tests. The 14 targeted tests also passed with optimization enabled.
The legacy container passed 18 tests and both ingest smokes produced
`82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
Both conformance runs ended on r1 generation 3 with both releases sealed.
The receipt comparison returned `ok`.

| Control project | Run ID | Evidence/model pairs | Edges |
| --- | --- | ---: | ---: |
| `briarbase142` | `0239c683-3b9e-4051-805f-4df20ee47748` | 17 | 25 |
| `micabase142` | `0f456384-c9a6-4d36-a84d-20f9710ac0d4` | 19 | 27 |

## Remaining gate

Only the Windows computer was online. Its sole WSL distribution was the
Podman machine and its two Podman connections used the same local VM.
There was no available native Linux host with an independent store.
Run the [native Linux check](../docs/moto.md#independent-native-linux-check)
on a separate approved machine. A cold bootstrap, a new source build,
cross-machine artifact transfer and any cloud integration remain unverified.
