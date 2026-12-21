# Versioned citation replay · Moto on v1.4.2

[Runbook](../docs/moto.md) · [Acceptance criteria](moto-replay-v1.md) · [Image identities](starter-receipt-v1.4.2.md) · [Prior run](moto-receipt-v1.md)

The [tested code](https://github.com/kaiello/di-graphrag-starter/commit/96296b98034e027430c9ee86fe73c369a49bb57d)
includes the [v1.4.2 merge](https://github.com/kaiello/di-graphrag-starter/commit/73c9bd62672e8d65d1f1681475ccc0aa8745500b).
The host used Windows, CPython 3.12.7 and an existing optional environment
with Moto 5.2.7, botocore 1.45.5, Flask 3.1.3, Werkzeug 3.1.9 and Docling
Parse 4.7.1. Podman 5.7.1 used its existing Linux amd64 machine and
podman-compose 1.5.0. A config-only probe rejected a missing
`DI_INIT` and passed the supplied test identity to the services.

The six new services used the v1.4.2 configuration IDs from
[the core receipt](starter-receipt-v1.4.2.md). No rebuild was needed.
The 16-file context SHA-256 stayed
`479592fac59ab3eb4126cdd6babfe2833f5e3c8b85ef2d59cbb43392ee55ddfb`. The
filesystem control was `briarcheck142`, run
`769d9977-e6cc-40b1-a731-b465cf34aa49`, on separate volumes.
The host bound the object versions to original bytes. The sealed database
contains the filesystem projection. It has no object storage credentials.

## Terminal replay

```powershell
$env:DI_STARTER_TAG = '1.4.2'
$py = '.\.venv\Scripts\python.exe'
& $py -B starter.py models
& $py -B starter.py images
& $py -B moto_replay.py briarmoto142 --endpoint http://127.0.0.1:56147
Get-FileHash -Algorithm SHA256 -LiteralPath out/di14briarmoto142/moto-receipt.json
```

The command exited 0 with `passed`. Local receipt SHA-256 was
`07689b05b8ee0451dea416d0d1c6920d90575ec659ef2e2ed9e0118a74ba61b8`.
The temporary bucket was `di-briar-c2db7090058f40ed96b893342d565e4c`.
Versions are evidence for this run only. Each replay creates new IDs.

| Original | Key | Moto VersionId | Manifest SHA-256 |
| --- | --- | --- | --- |
| `briar-r1.pdf` | `stage-calls.pdf` | `428ed6e2-88d5-43a5-bee4-b01bef45877e` | `aa8baddba70a49dc390c0fe4a66528bb9f605d3f6496e5f612eceeb348a3f16b` |
| `prop-care.md` | `prop-care.md` | `2e969b64-deeb-455c-81f8-04df3ad3ae77` | `67580c8bbb88ea6ebd29da956e30f16c9faa02e0651d999e51bba779f8d44d00` |
| `briar-r2.pdf` | `stage-calls.pdf` | `4092e7a1-78f8-4cca-b9c0-5ff7de75a810` | `492a61012b5fe0c98a4e065b3642dc41b72071526b5b7f0210d6a9a4a2c5b223` |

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
matched the evidence rows, images and seals in the separate filesystem
control. The two database seals were

- r1 `f76d9a28d872554dd8b300fdd6faabceeb6df3606765af209d831a8e4f68015e`
- r2 `6d88449ee6ad93ef3206501665867258d74a3a8e9e89405d1bed7bfb9eb65d06`

The operator confirmed all six containers stopped. Podman recorded exit 0
for PostgreSQL and 137 for the five idle sleep containers during
`podman stop`, with no OOM flags. The foreground worker commands and
rehearsal CLI succeeded. The local receipt and
database remain in the project. The standalone Moto objects were transient.

## Negative controls

- A missing VersionId, unavailable version and wrong-edition bytes raised
  `invalid_version`, `object_http_404` and `object_digest_mismatch`
  respectively. The valid local snapshot remained present. No alternate
  object or file was accepted.
- The limited reader, outsider, missing evidence ID, wrong edition and
  expired generation all withheld protected rows without an object GET.
  Graph-disabled and unsupported probes abstained.
- Real Windows tests held wildcard and loopback ports with both plain
  sockets and HTTP servers. The Moto child refused all four occupied
  ports without contacting those listeners. The same free port served
  another versioned PUT and GET after an interrupted run. A separate
  simulated startup timeout reaped the real child and allowed restart.
- The CLI rejected a duplicate project, an invalid name and a nonlocal
  endpoint. Unit tests supplied controlled volume and container collisions,
  changed configuration hashes, reversed release order, secondary shutdown
  errors, changed access during fetch, a failed second GET and altered
  evidence. Those fault simulations are distinct from the live replay.

## Test scope

```powershell
& $py -m pip check
python -B -m unittest -v
python -B -m ingest --smoke
$env:DI_MOTO_INTEGRATION = '1'
& $py -B -W error::ResourceWarning -m unittest -v
& $py -B -m ingest --smoke
& $py -B -O -m unittest -v test_moto_replay test_moto_evidence test_moto_local
```

Compiled all 44 tracked Python files. The default suite ran 124 tests
with two opt-in skips. All 124 passed with Moto enabled, as did all
25 optimized targeted checks. Both ingest smokes matched
`82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
The standard host CI job omits the live server and database checks.

This local exercise used synthetic inputs, dummy signing values, verified
cached E5 files and an ephemeral IPv4 loopback server. No hosted model
or AWS service was contacted. An independent rootless Linux host with
enforcing SELinux, a different engine and store, first-network bootstrap,
cross-machine transfer and uncoached acceptance are still open. See the
[native Linux gate](../docs/moto.md#independent-native-linux-check).
