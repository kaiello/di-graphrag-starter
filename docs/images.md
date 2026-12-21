# Replay the reviewed images privately

[Start here](../README.md) · [Deployment](operations.md) · [Sign-off](acceptance.md)

Use this path when the team must run the exact v1.4.2 application images.
DI or its approved distributor must have retained them. There is no public
image download in this repository. If either pinned image is unavailable,
use the [source build](../README.md#quickstart) and label the result as
a rebuild. If IDs differ, issue a separately reviewed release before any
claim of exact replay.

## Release identity

Use the [pinned v1.4.2 receipt](https://github.com/kaiello/di-graphrag-starter/blob/22c6c32bcbf8034fa9abbff94e5490c71baa3987/specs/starter-receipt-v1.4.2.md)
for image IDs and the [corresponding runtime](https://github.com/kaiello/di-graphrag-starter/tree/6e7d251e503aad0653deadd4acde0def14c0334c)
for code provenance. Record the Git revision of the launcher actually used.
The [v1.4.1 pair](../specs/starter-receipt-v1.4.1.md) predates the PDF prose fix.
The [historical v1.4 pair](https://github.com/kaiello/di-graphrag-starter/blob/33e4148490333f4cb96034f055a1bef4e1d89628/specs/starter-receipt-v1.4.md)
predates the text validation and heading changes. Keep those images separate.

| Role | Reviewed local tag | Archive reference on import |
| --- | --- | --- |
| Pipeline | `localhost/di-pipeline:1.4.2` | `localhost/di-pipeline:handoff142` |
| Query | `localhost/di-query:1.4.2` | `localhost/di-query:handoff142` |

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
replacing the reviewed `1.4.2` refs. Use a dedicated receiving engine where
possible. Only load trusted archives with the expected references.

```powershell
$ErrorActionPreference = 'Stop'
$expected = @{
    pipeline = '7761c8ad212d6ff7a9bd5d35dcb47f02380676ae5f002a640fd4af7504ed4a67'
    query = '68690e34ba9ee352a8cbf959c6bd8addbb828168d896d0ba91bec514459da6e2'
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
        podman image exists "localhost/di-${role}:handoff142"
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
$env:DI_STARTER_TAG = '1.4.2'
Confirm-StarterImages | Format-List
Confirm-TransferNamesFree
New-Item -ItemType Directory -Path out/oci-v142 | Out-Null
foreach ($role in 'pipeline','query') {
    $tag = "localhost/di-${role}:handoff142"
    $file = "out/oci-v142/$role.tar"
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
by its separate pinned digest. With the two files in `out/oci-v142/`, paste
the two trusted SHA-256 values below. Both must pass before either load.
If any check fails, stop and quarantine the transfer.

```powershell
Confirm-TransferNamesFree
$archive = @{
    pipeline = 'PASTE_TRUSTED_PIPELINE_TAR_SHA256'
    query = 'PASTE_TRUSTED_QUERY_TAR_SHA256'
}
foreach ($role in 'pipeline','query') {
    $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath "out/oci-v142/$role.tar").Hash
    if ($hash -ne $archive[$role]) { throw "Archive mismatch for $role" }
}
foreach ($role in 'pipeline','query') {
    podman load --input "out/oci-v142/$role.tar"
    if ($LASTEXITCODE) { throw 'Import failed' }
}
$env:DI_STARTER_TAG = 'handoff142'
Confirm-StarterImages | Format-List
```

Prepare the separate [E5 dependencies](../retrieval/assets.py). Either
pre-stage the approved files or let the launcher fetch them over HTTPS.
This command verifies both files and does not invoke Podman.

```powershell
python -B starter.py models
python -B starter.py images
```

Keep `$env:DI_STARTER_TAG = 'handoff142'` set, including after opening a
fresh shell. **Do not run build on the imported tags.** Continue with
[step 3](../README.md#3-deploy-briar-and-verify-the-answer) or the
[team trial](acceptance.md). Compare the IDs returned by `init` and
recorded in the running project's receipt with the approved pair. An
independent team must also verify actual answers and reopened sources.

## Transport check from this handoff

Both images were saved as OCI archives and reloaded on one Linux amd64
engine after releasing only the temporary transfer aliases. The original
tags stayed assigned to the same IDs. The engine already held the layers.
Briar used the built images. Mica used the reloaded aliases. On this
engine, inspection by tag reported the repacked digests. Inspection by
image ID still reported the original digests for both runs. Record which
lookup produced each digest. The [receipt comparison](acceptance.md#verify-the-reference-setup)
checks IDs and platform and requires digest provenance. The [release record](../specs/starter-receipt-v1.4.2.md)
lists both digest sets. The table below identifies only the rehearsal
archives. Obtain trusted values for each new export.

| Rehearsal file | Archive SHA-256 |
| --- | --- |
| `pipeline.tar` | `25d99f33ad5020fc6927df792ccc7b263ab7312b79b721491ef54a43a30891ec` |
| `query.tar` | `f5aa2d0c9afa1fac80c7cc45896dd8c999e1f125fdd67428da3bc6edaf14fd3d` |

No archive was published or sent to a second machine.
