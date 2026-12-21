# Rehearse versioned S3 citations on loopback

[Start here](../README.md) · [Acceptance criteria](../specs/moto-replay-v1.md) · [Local operations](operations.md) · [Engineering receipt](../specs/moto-receipt-v1.4.2.md)

This optional command tests one question across both revisions of the
synthetic Briar manual and after rollback. It also checks a Markdown
procedure. The existing CLI and v1.4.2 images remain filesystem-only.
Use this host rehearsal to check the additional version binding.

Use the [v1.4.2 checkout](https://github.com/kaiello/di-graphrag-starter/tree/75ecab1e1c84d5a660bb7111128dd5d76f02968f)
for the historical tags and Fedora receipt. For a v1.5 regression use
the [matching build](../specs/run-graph-v1.5.md#fresh-project), keep its
tag selected in place of the examples below and choose a fresh project.
The Fedora transfer covers only the v1.4.2 images built on guest A.

## Before you run

Use a trusted checkout, 64-bit Python 3.12, Podman with a Linux amd64
engine and Compose, the [database image](../README.md#1-get-the-code-and-prepare-the-database-image),
both [application images](images.md) and verified E5 assets. Pick an
unused project key and an unused loopback port between 1024 and 65535.
Start from the checkout root. Each run creates a dedicated project.

Check `podman compose version` first. Use Podman with **podman-compose 1.5.0**,
the provider exercised here. The launcher invokes Podman directly.
Older 1.0.x distro packages may mishandle required-variable expansion
(`${DI_INIT:?missing init identity}`). For a different provider, first
validate that a missing identity is rejected and that the staged bind flags
reach Podman as described in [Linux file access](operations.md#linux-file-access).
There is no verified Docker-only path.

The extra [requirements](../requirements-moto.txt) include Docling,
[Moto 5.2.7](https://pypi.org/project/moto/5.2.7/) (Apache-2.0), Flask,
Werkzeug and botocore. They are confined to this environment. The server
runs Moto's S3 WSGI application in a standalone child process. No other
Moto services, Docker socket, AWS account, cloud credentials or external
S3 server are needed. Dependency installation uses public package
repositories. A fresh image build or E5 download also needs the
[documented network access](operations.md#prerequisites).

### Windows PowerShell

These commands assume the reviewed images are available locally under
`1.4.2`. Substitute `handoff142` for a [private import](images.md). For a
source build choose an unused suffix and run `python -B starter.py build`
with that tag before the image check. Do not overwrite retained tags.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
podman compose version
$env:DI_STARTER_TAG = '1.4.2'
python -m venv .venv
$py = '.\.venv\Scripts\python.exe'
& $py -m pip install --disable-pip-version-check --only-binary=:all: -r requirements-moto.txt
& $py -m pip check
$env:DI_MOTO_INTEGRATION = '1'
& $py -B -W error::ResourceWarning -m unittest -v test_moto_local
& $py -B starter.py models
& $py -B starter.py images
& $py -B moto_replay.py briarmoto142 --endpoint http://127.0.0.1:56147
Get-FileHash -Algorithm SHA256 -LiteralPath out/di14briarmoto142/moto-receipt.json
```

The opt-in tests use local sockets, including temporary occupied wildcard and
loopback listeners that do not process requests. They check conflict
rejection and same-port restart. Only the Moto child serves requests and
binds exclusively to IPv4 loopback. Run these tests on a trusted host.

### Independent native Linux check

Both the [Fedora source build](../specs/native-linux-v1.4.2.md#source-guest-a)
and the [separate receiver](../specs/native-linux-v1.4.2.md#receiver-guest-b)
verified all seven citations through rollback on the same application IDs.
For a new trial, start on a separate native Linux amd64 host with
rootless Podman and a separate image store. Use a fresh checkout of the
approved follow-on revision, an empty project, and no shared model or data
mounts. Confirm podman-compose 1.5.0 as above. Check user namespace mapping and SELinux policy as described in
[Linux file access](operations.md#linux-file-access). Record the checkout
SHA, architecture, Podman versions, cache state and resulting image IDs.

```sh
set -eu
umask 077
git rev-parse HEAD
uname -sm
podman version
podman compose version
podman pull --policy=missing docker.io/pgvector/pgvector@sha256:16e62164a405447dca191079a924ee5b8a9dbf04fe53128701ffbea857b37782
python3.12 -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-moto.txt
.venv/bin/python -m pip check
DI_MOTO_INTEGRATION=1 .venv/bin/python -B -W error::ResourceWarning -m unittest -v test_moto_local
export DI_STARTER_TAG=motolinux1
.venv/bin/python -B starter.py build
.venv/bin/python -B starter.py images
.venv/bin/python -B moto_replay.py briarmoto142 --endpoint http://127.0.0.1:56147
sha256sum out/di14briarmoto142/moto-receipt.json
```

This lane checks a source build. For exact application replay instead,
skip the tag selection and build, import the approved pair, set the
matching tag, run `starter.py models` and compare both configuration IDs
and platform to the [image receipt](../specs/starter-receipt-v1.4.2.md).
Only claim cold setup when the relevant caches actually started empty.

## How to check the result

Expect exit 0, `"status": "passed"` and a new local receipt. Each
`answers` entry describes the evidence **at that step**. The final active
pin is r1 at generation 3. Check the [independent truth](../conformance/briar.json)
against the original PDFs.

| Active release and generation | Definition and locator | Object version |
| --- | --- | --- |
| r1 at 1 | Three soft bells, physical page 2, B-1, line 2, span `[12,61)` | First |
| r2 at 2 | Five soft bells, physical page 3, B-2, line 2, span `[12,60)` | Second |
| r1 at 3 | Three soft bells at the exact first locator | First again |

All three answers include the redirect on physical page 1, line 2,
span `[21,53)`. Compare the two `evidence_id` values and the nested
`object` records on both r1 answers. Each object records the same bucket,
the key `stage-calls.pdf`, the exact `version_id` and the trusted
`sha256`. The `latest_pdf_version` must still be the second version.
The separate procedure cites `prop-care.md`, line 3.

The `failures` array records expected negative controls. Missing pins,
nonexistent versions and other-edition bytes must fail even with a good
local copy. Missing, denied or stale evidence must result in zero object
reads for that request. No answer is released if any required support
fails. The final receipt includes the image IDs, object bindings, seals,
and expected negative outcomes. Treat the file and terminal output as
private. A receipt from an earlier run cannot be used as a live pin.

## Trust and recovery

- The host accepts only its own fresh server on a literal loopback HTTP
  endpoint. It supplies fixed dummy signing credentials, bypasses SDK
  credential discovery and uses direct HTTP with no proxies or redirects.
  On Windows the child requires an exclusive socket and verifies its
  listening PID while holding that socket. Startup fails if the port is
  occupied or ownership cannot be verified. Loopback is a trusted local
  boundary.
- The operator verifies the frozen manifest, mapping, grants and oracle.
  The host checks project paths, volumes and container names and labels
  before starting Moto and again at initialization. The harness uploads
  r1 then r2 regardless of manifest key order. All three configuration
  hashes and the version-specific downloads must pass before staging.
  The normal loader seals content and configuration hashes. Object versions
  are host-side associations, outside the DB seal. Do not use an edited
  receipt or a caller-supplied role as authority.
- The same scoped worker authorizes all source rows before an object read
  and rechecks them after extraction. A generation change invalidates the
  result. The host also checks the response version, original byte hash and
  exact re-extracted row. Only the latest-version test control uses HEAD.
- Each run starts and ends its own in-memory Moto process. On completion
  the stack is stopped. Its local database, pack snapshot, work files
  and project volumes remain. The Moto objects disappear. Starting the
  local stack again only tests the filesystem snapshot. Use a fresh key
  for another full rehearsal.
- A nonzero exit or absent receipt is an incomplete run. Review the
  failure code, loopback port, selected tags, installed dependencies and
  [retained project](operations.md#recover-a-failed-init). If interrupted,
  inspect the recorded service IDs before stopping a project. If both the
  test and shutdown fail, the CLI reports the test failure. Check for
  retained running services after every failed run. Do not
  downgrade to an unversioned read.

This proves a local contract on synthetic data. IAM, durable object storage,
real S3 behavior, KMS, ECS, RDS, GovCloud and infrastructure automation
require separate work and approval.
