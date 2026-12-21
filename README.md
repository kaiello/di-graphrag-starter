# DI GraphRAG starter

Run this local, terminal-based GraphRAG stack on your own **native-text PDFs
and UTF-8 Markdown**. The pipeline verifies sources, extracts passages with
Docling or a line reader, embeds them with E5 and loads a typed graph into
PostgreSQL with pgvector. Ask for ranked passages or an exact answer with
reopened citations. The selector can abstain even when retrieval succeeds.

| Start here | What you can do |
| --- | --- |
| [Quickstart](#quickstart) | Build from source and verify two editions of a fictional stage manual. |
| [Test v1.5 multi-hop retrieval](specs/run-graph-v1.5.md) | Follow three cited steps across documents and compare graph, literal and ranked-only answers. |
| [Use the reviewed v1.4.2 images](docs/images.md) | Privately import an approved OCI pair and verify both IDs without rebuilding. |
| [Bring your own corpus](docs/corpus.md) | Create a standalone pack, mappings and grants without editing Python or SQL. |
| [Deploy and operate](docs/operations.md) | Run one isolated local project, inspect logs, retry, promote, roll back and recover. |
| [Accept a handoff](docs/acceptance.md) | Check an uncoached team's evidence and return a reproducible receipt. |
| [Rehearse versioned citations](docs/moto.md) | Use a standalone loopback Moto server to verify object versions through rollback. |
| [Plan an AWS deployment](docs/aws.md) | Review the missing adapters and approvals before a separate pilot. |

**Version choice.** This checkout builds v1.5 from source. It accepts the
original 1.4 packs and enables release-wide paths for 1.5 packs. Use a new
project and database. The [v1.4.2 checkout](https://github.com/kaiello/di-graphrag-starter/tree/75ecab1e1c84d5a660bb7111128dd5d76f02968f)
remains the reference for its existing exact-image and Moto instructions.
Only use v1.5 with its matching launcher. Prior tags and seals stay separate.

**Supported today** — one trusted operator boundary per Podman host, one
scope per project, line-oriented English text and two declarative mapping
rules. Start with synthetic files. Scans, other formats, new graph relations
and production identities require additional work. No hosted inference,
API key, browser or exposed database port is needed.

## Quickstart

Use Git, **64-bit Python 3.12**, PowerShell 7.3+ and a running **Linux amd64**
Podman engine with Compose. Tested on Windows with Python 3.12.7, Podman
5.7.1 and podman-compose 1.5.0. Allow the engine to mount the checkout.
For a first setup, see [dependencies and connectivity](docs/operations.md#prerequisites).
The launcher itself uses the standard library. No project-local pip install
is needed for this quickstart.

### 1. Get the code and prepare the database image

Clone the default branch or use your approved revision. Verify that
`specs/graph-review-v1.5.md` is present and record the checkout SHA.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
git clone https://github.com/kaiello/di-graphrag-starter.git
Set-Location di-graphrag-starter
git rev-parse HEAD
python --version
podman version --format "{{.Server.OsArch}}"
podman compose version
podman pull --policy=missing docker.io/pgvector/pgvector@sha256:16e62164a405447dca191079a924ee5b8a9dbf04fe53128701ffbea857b37782
```

Check for `linux/amd64`. Stop on errors. Keep this shell open and run
all remaining commands from the checkout root.

### 2. Choose one way to get the application images

**Source build** — use an unused tag on this engine. This fetches and
hash-checks the two pinned E5 assets, then builds the pipeline and query
images. A cached rebuild can reuse layers. Record the IDs it actually returns.
The default is `1.5.0-review1`. If it exists, choose a free tag such as
`source150` throughout. Preserve the historical `1.5.0` and private imports.
Tags apply across checkouts.

```powershell
$env:DI_STARTER_TAG = '1.5.0-review1'
python -B starter.py build
python -B starter.py images
```

**Exact v1.4.2 replay** — use its pinned checkout above and skip the source block.
Follow [private image transfer](docs/images.md) including `starter.py models`
and the ID checks. Use that checkout's step 3.
A successful source build shows that the code runs. Only matching image IDs
on the same platform establish exact application-image replay.

### 3. Deploy Briar and verify the answer

Use a fresh key. If `briarlab142` already exists, replace it throughout
the example. The two application images supply several local worker
processes. `init` creates a dedicated database and snapshots only
[the Briar pack](examples/briar/manifest.json). `replay` runs ingest,
embed, graph, load and promotion with an expected generation.

```powershell
python -B starter.py briarlab142 init examples/briar
python -B starter.py briarlab142 status
python -B starter.py briarlab142 replay r1 0
python -B starter.py briarlab142 ask "What does velvet hush mean?" --expect r1 --generation 1
python -B starter.py briarlab142 ask "What does velvet hush mean?" --no-graph
python -B starter.py briarlab142 replay r2 1
python -B starter.py briarlab142 ask "What does velvet hush mean?" --expect r2 --generation 2
```

| Check | Expected observation |
| --- | --- |
| Empty state | No active release and generation 0. |
| r1, generation 1 | `curtain signal: three soft bells before the play.` on physical page 2, printed B-1. |
| Same question with `--no-graph` | `abstained`. Ranking the definition alone cannot justify the alias. |
| r2, generation 2 | `curtain signal: five soft bells before the play.` on physical page 3, printed B-2. |

### 4. Check both sources and a miss

The IDs below belong to the published synthetic r2 pack. For other packs,
use the `evidence_id` of **each** row returned by `ask`, plus that response's
release and generation. `source` checks the original bytes and re-extracts
the cited line under the current grant. It returns a verified record.

```powershell
python -B starter.py briarlab142 source evidence:ae57113c5fd0b2bcdf42d27c5c2bef8e17040967f66d385251bed391bac03d3b --expect r2 --generation 2
python -B starter.py briarlab142 source evidence:24ea35debd75db0f74eebde6591b845f52dee591a1e4acf9a31626426b7daee5 --expect r2 --generation 2
python -B starter.py briarlab142 search "How should I wrap the brass mask after rehearsal?"
python -B starter.py briarlab142 ask "How should I wrap the brass mask after rehearsal?"
python -B starter.py briarlab142 ask "How do I wrap the brass mask for prop care?" --expect r2 --generation 2
python -B starter.py briarlab142 ask "Who rings the bells?"
```

Open the [original PDF](examples/briar/sources/briar-r2.pdf) independently.
Verify `velvet hush: see curtain signal.` on page 1, line 2, then the five
bells definition on page 3, line 2. Look for `SEE_ALSO` followed by `DEFINES`.
The wrap question should return `Wrap the brass mask in linen after rehearsal.`
from [prop-care.md](examples/briar/sources/prop-care.md#L3). The prop care question also
requires the heading on line 1. Verify both rows. The last question
should abstain with empty evidence. Search results alone make
no factual claim.

Continue to [retry and rollback](docs/operations.md#retry-and-rollback) or
stop now. `start` resumes the same project and generation.

```powershell
python -B starter.py briarlab142 stop
```

## What counts as success

The [first v1.5 Lantern run](specs/graph-receipt-v1.5.md) kept the same
five ranked passages. Expansion increased complete held support from 7/21
to 21/21 and exact answers from 4/21 to 16/21. All nine negatives abstained.
This synthetic, internally authored test leaves independent evaluation open.
The [review regression](specs/graph-review-receipt-v1.5.md) records the
new image pair, redirect-only paths and source-backed location checks.

The [native Fedora v1.4.2 receipt](specs/native-linux-v1.4.2.md)
records the cold build, enforcing SELinux and verified transfer into a
second empty rootless store. Both guests passed conformance and Moto
rollback. That evidence applies only to the v1.4.2 pair built there.

[Local engineering evidence](docs/acceptance.md#engineering-rehearsal)
and the [v1.4.2 receipt](specs/starter-receipt-v1.4.2.md) cover bounded
synthetic cases. A delivery team's independent trial is still required.
On the earlier [Mica holdout](specs/run-nlq-v1.3.md#measured-results),
all 11 supported targets were retrieved and only 2 received exact answers.
Measure coverage on your own questions separately.

Use the [1.4 pack contract](specs/starter-v1.4.md), [1.5 extension](specs/graph-v1.5.md), [goal](GOAL.md) and
[owner checklist](docs/acceptance.md). No repository license file was
present at the reviewed release. Confirm use and redistribution rights
with the owner before distribution. Third-party terms apply separately.

## Local smoke

For contributors, [host setup and checks](docs/acceptance.md#host-checks)
cover conformance and `python -B -m ingest --smoke`. That smoke exercises
the original frozen ingest only. [Legacy commands](specs/legacy-commands.md)
preserve the v1.3 `demo.py` path, earlier model and web experiments and
the original Compose tests. Use `starter.py` for the current stack.
