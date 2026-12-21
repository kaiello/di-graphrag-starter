# Operate one local deployment

[Quickstart](../README.md#quickstart) · [Team pack](corpus.md) · [Exact images](images.md) · [Acceptance](acceptance.md)

## Prerequisites

Run commands from a stable checkout directory. Use a local Linux amd64
engine that can bind files from the checkout. The rehearsed host ran
Windows, 64-bit CPython 3.12.7, Podman client and server 5.7.1 and
podman-compose 1.5.0. Confirm that exact provider using `podman compose version`.
Revalidate required-variable expansion and bind flags before using a different
provider. The launcher requires Podman. Use
PowerShell 7.3+ for the shell examples. On Windows, start your configured
Podman machine before `podman version`. On a Linux host validate file
permissions, SELinux policy and peer UID mapping before accepting a run.
The [Fedora v1.4.2 rehearsal](../specs/native-linux-v1.4.2.md) passed a
cold online build and transfer to an independent store under enforcing
SELinux. Those image IDs and checks apply only to that v1.4.2 pair.
For a v1.5 source build in a POSIX shell use an unused local tag such as
`export DI_STARTER_TAG=source150`, `python3.12` and
`.venv/bin/python`. The remaining plain `starter.py` invocations take the
same arguments. The PowerShell pack and transfer examples need PowerShell.

On a new host allow storage for image layers, E5 assets, pack copies,
stage JSON, optional OCI archives and growing PostgreSQL volumes. Size and
test for your corpus. Exact scoring and full replay target small text packs.

| Input | How it arrives | Verification |
| --- | --- | --- |
| Application base | Source builds pull Python 3.12 slim from Docker Hub. | [Containerfile](../Containerfile.starter) pins the digest. |
| Python wheels | PyPI for [ingest](../requirements.txt) and [retrieval](../retrieval/requirements.txt) inside the build. Host conformance needs only ingest dependencies. | Version pins and `pip check`. Wheel hashes are not locked. |
| Database | Both paths need the [pgvector image](../compose.starter.yaml) from Docker Hub, separately from the app pair. | Pull the full digest reference in the README. Tested PostgreSQL 16 on amd64. |
| E5 | HTTPS to Hugging Face and its download endpoints, or pre-stage approved matching files in `.models/`. | `python -B starter.py models` verifies SHA-256 and fetches missing files. A corrupt existing file fails closed. |

[Model pins](../retrieval/assets.py) bind the [MIT-licensed E5 model](https://huggingface.co/intfloat/e5-small-v2/tree/ffb93f3bd4047442299a41ebb6fa998a38507c52)
`intfloat/e5-small-v2` at revision
`ffb93f3bd4047442299a41ebb6fa998a38507c52`, `model.onnx` and
`tokenizer.json`. Both workers use the same [profile](../portable/model.py)
with 384 dimensions, masked mean pooling, L2 normalization and distinct
query and passage prefixes. The launcher needs no hosted key. Runtime
services have networking disabled. A successful cached build gives no
offline or first-machine guarantee.

## What init deploys

Choose an unused project key of 2–29 lowercase letters and digits, starting
with a letter. `python -B starter.py briarlab142 init examples/briar`
validates the inventory and every raw source digest before creating the
project. It checks E5 and local image IDs, takes a snapshot and starts
six services. Workers recheck source bytes at ingest and citation reopen.
On first boot the entrypoint runs a temporary server on the same socket.
Readiness requires the final PostgreSQL process as PID 1 and a successful
`pg_isready` on `/run/di/socket`. Run `status` to initialize the schema
before testing an unpublished database.

| Shared on the engine or checkout | Dedicated to `briarlab142` |
| --- | --- |
| Image store, build cache, tags and base DB image | Compose project `di14briarlab142` and its six container IDs |
| E5 download cache, host code and peer map templates | `out/di14briarlab142/pack` snapshot and `work/<release>/` handoffs |
| Host and Podman administrative access | Named `di14briarlab142_pg_data` and `di14briarlab142_pg_socket` volumes |

`DI_STARTER_TAG` selects both app tags for build, inspection, init and
conformance. The source default is `1.5.0-review1`. Preserve the original
`1.5.0` pair. Use `source150` only if that local tag is unused.
Reserve `handoff142` for the
private v1.4.2 import in the matching v1.4.2 checkout. Set it again in new
shells. Reusing a tag may move it. Existing projects use their recorded
container IDs in `services.json`. Keep the checkout and bind mounts in place
even when stopped. Use the matching checkout for earlier projects.

**Schema boundary.** v1.5 adds a forward edge index. Use a fresh project
even for a compatible 1.4 pack. Preserve old projects with their original
checkout and images. A migration checksum mismatch is a stop condition.
See the [v1.5 runbook](../specs/run-graph-v1.5.md).

### Linux file access

Use a trusted, operator-owned checkout, cache and output tree. Keep other
writers out during init. The launcher rejects linked output and model roots.
On POSIX each new project has a private `0700` parent. The pack directories
inside are `0755`, and the new source, configuration, E5 and peer file copies
are `0644`. Only the required children are mounted read-only into each worker.
The private parent is never mounted. These permissions allow distinct UIDs to
read the selected copies even under umask `0077`. Original files, existing
shared directories and the model cache keep their modes. Budget for an
additional E5 copy per project.

Use rootless Podman with the host operator mapped to container UID 0.
The pipeline and loader share that UID for the `0700` work directory and
private stage files. Verify the mapping and SELinux policy on the target
host. If the mapping differs, stop and correct the deployment environment.
The launcher requests shared SELinux relabeling (`:z`) only for staged
project binds. Pack, E5, HBA and peer-map copies are read-only. The pipeline
has write access to `/work`, the loader has read access and readers have no
work mount. Named volumes keep their normal labels. Never substitute source
or model cache paths into these binds. A shared label does not isolate teams.
Keep capability drops and SELinux enforcement in place.

On an enforcing host check `getenforce`, inspect staged labels with `ls -Z`
and review the generated `Config.CreateCommand` and `Mounts` via
`podman inspect` using the recorded service IDs. Check for `z` and the
correct access mode on each bind, then exercise conformance. Stop on
labeling errors or a provider dropping flags. Resolve host policy or
provider compatibility before retrying on a new project.
Windows bind permissions follow the host and VM. Use restrictive host ACLs
and a dedicated trusted environment for each team.

The pipeline has the work directory and no DB socket. The loader uses
the same image, reads the stages and administers PostgreSQL. Three query
containers use an unprivileged query image and fixed Unix UIDs. The
[peer map](../portable/ident.conf) and [database views](../portable/schema.sql)
bind access to `reader`, `limited` or `outsider`. The CLI runs queries as
`reader`. Scope, active release and permitted evidence are checked before
ranking and traversal. The runtime reauthorizes citations and re-extracts
each line from the original.

This deployment exposes no network listener. The operator, Podman
administrators and anyone with shell access to a mounted pack can read
its files. Role checks protect the supported database and CLI paths.
Use separate hosts for separate trust boundaries. Keep source copies,
questions, output, terminal history, logs and receipts private.

## Run stages separately

On a **new** initialized project at generation 0 these commands do the
work of `replay r1 0`. Substitute your project key and declared release.

```powershell
python -B starter.py briarlab142 ingest r1
python -B starter.py briarlab142 embed r1
python -B starter.py briarlab142 graph r1
python -B starter.py briarlab142 load r1 --generation 0
python -B starter.py briarlab142 status
python -B starter.py briarlab142 promote r1 --generation 0
```

Inspect `ingest.json`, `embed.json` and `graph.json` under the release's
work directory. Each envelope binds a version and payload digest. Graph
and embed bind the parent projection. Load verifies regenerated artifacts,
including recomputed embeddings, reads back rows, links, grants and vectors,
then seals within one transaction. Direct `load` and `promote` output
includes the full readback, including text and grants. Protect this output.
The first status above must show sealed r1, null active release and
generation 0. Only promotion changes the active
pointer. Keep all inputs and work files for rollback. A stale generation
requires a new status read and an explicit decision about the active release.

Use 1–19 ASCII decimal digits up to 9223372036854775807. Generation 0
belongs to the unpublished state and can guard a first load or promotion.
Explicit read pins must be positive. Unpinned `ask` and `search` after
schema initialization with no active release return no evidence. Supply
both `--expect` and `--generation` to `source`. A stale valid pin returns
no evidence. Invalid arguments fail before retrieval.

## Retry and rollback

Start here after the README reaches r2 generation 2. If you already stopped
the project, skip the first command.

```powershell
python -B starter.py briarlab142 stop
python -B starter.py briarlab142 start
python -B starter.py briarlab142 status
python -B starter.py briarlab142 ask "What does velvet hush mean?" --expect r2 --generation 2
```

Expect the same active r2 and the five-bell answer. Replay unchanged r2,
then roll back by promoting the already verified r1 at the observed generation.

```powershell
python -B starter.py briarlab142 replay r2 2
python -B starter.py briarlab142 promote r1 --generation 2
python -B starter.py briarlab142 status
python -B starter.py briarlab142 ask "What does velvet hush mean?" --expect r1 --generation 3
python -B starter.py briarlab142 source evidence:24ea35debd75db0f74eebde6591b845f52dee591a1e4acf9a31626426b7daee5 --expect r2 --generation 2
python -B starter.py briarlab142 stop
```

Expect unchanged r2 generation 2 after retry, then r1 generation 3 and
three bells. The superseded r2 citation returns JSON `null`. The old
r1 generation 1 also stays stale. To return to r2, start the project and
promote r2 against generation 3.

**Adding revisions** requires a complete new pack and fresh project if
the new release was absent at init. Never edit a running snapshot or add
files under `work` by hand. Rehearse the new project, compare citations,
switch operators to its key and keep the old project stopped for recovery.
A schema or encoder change needs the same separation. Plan a protected,
consistent database backup with the corresponding pack, model, work and
image versions. Rehearse restoration before relying on it.

## Diagnose a run

```powershell
$project = 'briarlab142'
$services = Get-Content -Raw -LiteralPath "out/di14$project/services.json" | ConvertFrom-Json
podman ps -a --filter "label=com.docker.compose.project=di14$project"
podman logs --tail 30 $services.db
podman exec $services.db pg_isready -U postgres
python -B starter.py briarlab142 status
```

Worker containers idle between `podman exec` calls. Use command exit
status, stdout and stderr for stage failures. Database logs show startup
and peer errors. An operational failure exits nonzero. An unsupported
answer returns `abstained` and an unavailable source returns `null`.

| Symptom | Next check |
| --- | --- |
| Missing model, tag or platform mismatch | Run `python -B starter.py models` and `python -B starter.py images` in the intended shell. Inspect the tag and both IDs. Quarantine any corrupt cache file before fetching again. |
| Partial init or missing service ID | Filter `podman ps -a` by the exact project label, check mounts, free space and the DB log. Preserve the state for diagnosis and retry under a fresh key. |
| Socket permission or peer error | Confirm the pinned DB, mounted peer files, private socket volume and fixed UIDs. Never switch to trust authentication. |
| Digest, label, mapping or unresolved term failure | Check the complete declared inventory, exact file bytes, page order, label spelling, graph direction and key uniqueness. Correct the source pack and initialize a fresh project. |
| Stale generation or mismatched artifacts | Check `status`, the selected release and stage hashes. Retry only the intended release. Leave the previous active generation intact on failure. |
| No answer | Compare `search` with `ask` and inspect the exact grants and source spans. A ranked neighbor is insufficient evidence. |

## Recover a failed init

An existing snapshot, matching volume, project label or Compose-style
container name blocks reuse. The launcher records a new attempt ID in
`instance` before Compose starts. It writes `services.json` only for the
complete running set, before waiting for PostgreSQL. After an ordinary
failure it attempts to stop only running, known services whose full IDs,
project labels and attempt labels match. The original error is preserved.
A stopped container, snapshot or volume is retained. A killed launcher,
failed cleanup or unreachable engine can leave running services.

Inspect the retained attempt using the failed project's own key.

```powershell
$key = 'briarlab142'
$project = "di14$key"
$attempt = Get-Content -Raw -LiteralPath "out/$project/instance"
if ($attempt -cnotmatch '^[0-9a-f]{32}$') { throw 'Check attempt record' }
podman ps -a --no-trunc --filter "label=com.docker.compose.project=$project" --filter "label=io.di.init=$attempt"
podman volume ls --filter "name=^${project}[-_]"
```

If no attempt file exists, check the original error and the project labels
directly. Do not assume ownership. For a partial set, inspect each full ID
and its labels and mounts before stopping any confirmed remaining service
by ID. Retain the files and volumes for diagnosis. Resolve the cause and
use a fresh key. Never apply the complete teardown below to a partial set.

## Retire a disposable project

**Stopping preserves data. Removing the two volumes destroys the database.**
For a disposable [team tutorial](corpus.md) project only, stop it first,
confirm the project and backup decision, then use this optional PowerShell
block. It checks all recorded identities before removing the stopped
containers and project volumes. It leaves images, shared model files,
the source pack and host snapshot in place.

```powershell
$key = 'ownpack142'
$project = "di14$key"
$ids = Get-Content -Raw -LiteralPath "out/$project/services.json" | ConvertFrom-Json
$names = 'db','pipeline','loader','reader','limited','outsider'
foreach ($name in $names) {
    $id = $ids.$name
    if ($id -cnotmatch '^[0-9a-f]{64}$') { throw 'Missing container ID' }
    $c = (podman inspect $id | ConvertFrom-Json)[0]
    if ($LASTEXITCODE -or $c.Id -cne $id -or $c.State.Running -or
        $c.Config.Labels.'com.docker.compose.project' -cne $project -or
        $c.Config.Labels.'com.docker.compose.service' -cne $name) { throw 'Check project and stop it first' }
}
$volumes = "${project}_pg_socket","${project}_pg_data"
foreach ($volume in $volumes) {
    $v = (podman volume inspect $volume | ConvertFrom-Json)[0]
    if ($LASTEXITCODE -or $v.Name -cne $volume -or
        $v.Labels.'com.docker.compose.project' -cne $project) { throw 'Unexpected volume' }
}
$containers = foreach ($name in $names) { $ids.$name }
podman rm @containers
if ($LASTEXITCODE) { throw 'Check remaining containers before continuing' }
podman volume rm @volumes
```

Retain or securely dispose of the host snapshot in `out/` according
to your retention policy. Choose a new key for a future deployment.
Never prune the whole engine as a project cleanup step.
