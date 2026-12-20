# Replay the reviewed images privately

[Start here](../README.md) · [Deployment](operations.md) · [Sign-off](acceptance.md)

Use this path when the team must run the exact v1.4 application images.
DI or its approved distributor must have retained them. There is no public
image download in this repository. If either pinned image is unavailable,
use the [source build](../README.md#quickstart) and label the result as
a rebuild. If IDs differ, issue a separately reviewed release before any
claim of exact replay.

## Release identity

Use the [final v1.4 receipt at the merged release](https://github.com/kaiello/di-graphrag-starter/blob/33e4148490333f4cb96034f055a1bef4e1d89628/specs/starter-receipt-v1.4.md)
as the source of truth for image IDs. Use the launcher from this handoff
revision for `models`, `images` and tag selection. Keep a record of both
Git revisions. The host launcher is outside the 16-file application build
context. Its current hash can differ from the historical receipt.

| Role | Reviewed local tag | Archive reference on import |
| --- | --- | --- |
| Pipeline | `localhost/di-pipeline:1.4` | `localhost/di-pipeline:handoff14` |
| Query | `localhost/di-query:1.4` | `localhost/di-query:handoff14` |

- **Image ID** identifies the image configuration and its uncompressed layer
  digests. Require the exact full ID for each role and `linux/amd64` on both ends.
- **Manifest digest** describes the manifest, including packaged layers.
  Record the sender and receiver values separately. OCI transport can change
  compression and the manifest digest while preserving the image ID.
  A registry digest would be recorded at publication to that registry.
- **Archive SHA-256** authenticates the bytes received only when compared to
  an independently trusted sender record. Compute it for each new export.
  Tags are mutable names. A tag alone establishes no identity.

Before transfer obtain owner approval for licensing, scanning, distribution,
destination, integrity channel and retention. Transfer only the two approved
application archives by the approved private route. Exclude model caches,
packs, SQL data, work directories, volumes, credentials and answer keys.

## 1. Common checks on both machines

Use PowerShell 7.3+ from the checkout root. Define these values and
functions separately in each session. The unused delivery tags avoid
replacing the original `1.4` refs. Use a dedicated receiving engine where
possible. Only load trusted archives with the expected references.

```powershell
$ErrorActionPreference = 'Stop'
$expected = @{
    pipeline = 'c434c915028160b6b8830dad3f869541865061ab6753b95d37d28396b2110b97'
    query = '0804393d5c55b187ac7bf7088cbe2057c46cd53de42dffb2d2024dc694fe011a'
}
function Confirm-StarterImages {
    $images = python -B starter.py images | ConvertFrom-Json
    if ($LASTEXITCODE) { throw 'Inspect failed' }
    foreach ($role in 'pipeline','query') {
        $image = $images.$role
        if ($image.tag -cne "localhost/di-${role}:$env:DI_STARTER_TAG" -or
            $image.id -cne $expected[$role] -or $image.platform -cne 'linux/amd64') {
            throw "Unexpected $role image"
        }
        $image
    }
}
function Confirm-TransferNamesFree {
    $PSNativeCommandUseErrorActionPreference = $false
    foreach ($role in 'pipeline','query') {
        podman image exists "localhost/di-${role}:handoff14"
        if ($LASTEXITCODE -ne 1) { throw 'Use a clean engine or inspect conflicting tags' }
    }
}
```

## 2. Sender only

Run on the engine holding the original images. Use a new output directory
for every export. Record each role, both Git SHAs, UTC time, OS/architecture,
Podman versions, image ID, local manifest digest, archive filename and
archive hash in the approved release record. Deliver that record through
an authenticated channel the receiver can independently verify.

```powershell
$env:DI_STARTER_TAG = '1.4'
Confirm-StarterImages | Format-List
Confirm-TransferNamesFree
New-Item -ItemType Directory -Path out/oci-v14 | Out-Null
foreach ($role in 'pipeline','query') {
    $tag = "localhost/di-${role}:handoff14"
    $file = "out/oci-v14/$role.tar"
    podman tag $expected[$role] $tag
    if ($LASTEXITCODE) { throw 'Tag failed' }
    podman save --format oci-archive --output $file $tag
    if ($LASTEXITCODE) { throw 'Export failed' }
    Get-FileHash -Algorithm SHA256 -LiteralPath $file | Format-List Path,Hash
}
```

Use `podman save` for images. Exporting a container filesystem loses image
metadata. The temporary tags and large archives remain local. Retain or
dispose of them per policy. Keep private filesystem paths out of the shared
record and keep archives out of Git.

## 3. Receiver only

Prepare the [database image](../README.md#1-get-the-code-and-prepare-the-database-image)
by its separate pinned digest. With the two files in `out/oci-v14/`, paste
the two trusted SHA-256 values below. Both must pass before either load.
If any check fails, stop and quarantine the transfer.

```powershell
Confirm-TransferNamesFree
$archive = @{
    pipeline = 'PASTE_TRUSTED_PIPELINE_TAR_SHA256'
    query = 'PASTE_TRUSTED_QUERY_TAR_SHA256'
}
foreach ($role in 'pipeline','query') {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath "out/oci-v14/$role.tar").Hash
    if ($hash -ne $archive[$role]) { throw "Archive mismatch for $role" }
}
foreach ($role in 'pipeline','query') {
    podman load --input "out/oci-v14/$role.tar"
    if ($LASTEXITCODE) { throw 'Import failed' }
}
$env:DI_STARTER_TAG = 'handoff14'
Confirm-StarterImages | Format-List
```

Prepare the separate [E5 dependencies](../retrieval/assets.py). Either
pre-stage the approved files or let the launcher fetch them over HTTPS.
This command verifies both files and does not invoke Podman.

```powershell
python -B starter.py models
python -B starter.py images
```

Keep `$env:DI_STARTER_TAG = 'handoff14'` set, including after opening a
fresh shell. **Do not run build on the imported tags.** Continue with
[step 3](../README.md#3-deploy-briar-and-verify-the-answer) or the
[team trial](acceptance.md). Compare the IDs returned by `init` and
recorded in the running project's receipt with the approved pair. An
independent team must also verify actual answers and reopened sources.

## Transport check from this handoff

Both images were saved as OCI archives and reloaded on one Linux amd64
engine after releasing only the temporary transfer aliases. The original
tags stayed assigned to the same IDs. The engine already held the layers.
For example, the pipeline manifest digest changed from
`sha256:14ccdf002ed0ee04b9c977522fd7c6b3e89da7f56174ac81785274803a1346f3`
to `sha256:95340c280cabe0a75a5423cfefab781262c5c76fc3c4a0267f3e71fd52da4e75`
immediately after load. Both platform and ID checks passed. A later cached
source build restored the original local manifest digest. The table below
identifies only the local rehearsal archives. Obtain new trusted values for
each real export.

| Rehearsal file | Archive SHA-256 |
| --- | --- |
| `pipeline.tar` | `fe471cc71afcdfef7b332abe195a2a0c68c1b23fa2d6099bcc5494d3e8235d0c` |
| `query.tar` | `6159095c25312a1aa115b8c73b2a6647ceee4116a2b47a77eb20cf475b7e841e` |

See [rehearsal limits](acceptance.md#engineering-rehearsal). No packages were
sent to a registry or another machine.
