# DI GraphRAG starter

**Local terminal v1.4** runs a supplied text pack in its own PostgreSQL
database. The same pipeline and query images serve different projects.
Bring a versioned manifest, mapping and grants. Ask an English question,
inspect ranked passages or get an exact quote with independently reopened
evidence. The conservative selector can abstain even with a useful hit.

Start from this directory with 64-bit Python 3.12, Linux amd64 Podman and
Podman Compose. The first build needs public dependencies and E5 assets.
Use a fresh project name for `init`. No browser, server port or API key is needed.

```sh
python -B starter.py build
python -B starter.py theater init examples/briar
python -B starter.py theater replay r1 0
python -B starter.py theater ask "What does velvet hush mean?"
python -B starter.py theater ask "What does velvet hush mean?" --no-graph
python -B starter.py theater replay r2 1
python -B starter.py theater search "How should I wrap the brass mask after rehearsal?"
python -B starter.py theater ask "How should I wrap the brass mask after rehearsal?"
```

Read the [runbook and verification record](specs/run-starter-v1.4.md),
[pack contract](specs/starter-v1.4.md) and [handoff goal](GOAL.md).
The local synthetic engineering gate is separate from another team's
unassisted acceptance. Cloud provisioning, production auth and broader
answer coverage remain open.

## Replay the v1.3 Mica baseline

Use 64-bit Python 3.12, a running Linux amd64 Podman engine and Podman
Compose. From the checkout root, run `python -B demo.py setup` for a fresh
database. This fetches pinned public E5 files and builds the local index.
If both editions are already sealed, use `python -B demo.py setup --reuse`
instead. Then run

```sh
python -B demo.py nlq "What does indicator drift mean?"
python -B demo.py nlq "What does indicator drift mean?" --no-graph
python -B demo.py nlq "What definition do I get if I follow the indicator drift cross-reference?" --passages
python -B demo.py eval-nlq
```

The first command returns **“sensor offset: the reading shown when the vane
rests at zero.”** Its evidence includes the redirect on physical page 1
and the definition on r2 page 3, printed A-2. The same question without
the graph abstains. Use `--passages` to inspect rechecked search results
without asking the selector to make a claim. No web service is needed.

The first held-out evaluation retrieved all 11 target passages. Only
2 of 11 supported questions received an exact answer. All four negatives
were withheld. See the [runbook and evaluation](specs/run-nlq-v1.3.md),
[acceptance criteria](specs/nlq-v1.3.md) and [plan](tasks/plan.md).

## Earlier experiments

The [v1 runbook](specs/run-v1.md) preserves the lower-level retrieval CLI,
the optional synthetic web demo and the fixed-question Qwen application
check. Its [two-generation model check failed](specs/run-v1.md#test-record-for-implementation-a5c6786).
The current terminal path uses local retrieval and extractive selection.

## Original ingest slice

Work packages 0–1 cover the [v0.1 semantic contract](contracts/semantic/v0.1/README.md)
and a replayable text ingest worker. It accepts only the three frozen synthetic
fixtures. The original ingest commands below work independently of the database.

## Local smoke

From the repository root, with the Python prerequisites below installed, run

```sh
python -B -m ingest --smoke
```

The worker verifies and parses all inputs twice, compares the entire canonical
manifest and checks the two glossary locations. Exit code 0 means both passes
agreed. The expected report is

```json
{"files":3,"manifest_sha256":"82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d","passes":2,"targets":[["r1",2,"A-1"],["r2",3,"A-2"]]}
```

Use 64-bit CPython 3.12 with pip and the exact versions in
[requirements.txt](requirements.txt). The tested Windows host had Python
3.12.7 and pip 26.0.1. For a fresh PowerShell setup with Python 3.12 on PATH,
create a project environment once and activate it in the current shell.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --only-binary=:all: -r requirements.txt
```

If script activation is unavailable, call `.\.venv\Scripts\python.exe` directly
in place of `python` for installation and local commands. On Linux, use
`python3.12 -m venv .venv` and `. .venv/bin/activate` before the same pip command.

## Podman Compose smoke

Use a running Linux amd64 Podman engine with access to this checkout for
read-only bind mounts and a Compose provider supporting `run --build -T`.
Tested on Windows with Podman client and server 5.7.1, podman-compose 1.5.0
and Python 3.12.14 in the image. This path needs no host Python ingest
packages. From the repository root run

```sh
podman compose run --rm --build -T ingest python -B -m ingest --smoke
```

The [Containerfile](Containerfile) pins Python 3.12 slim Bookworm by digest.
An uncached build needs the Docker Hub base image and public Python wheels
from PyPI. Host installation also needs those wheels. Version pins do not
lock wheel hashes. The non-root worker runs with networking disabled and
reads the current fixture directory through a read-only mount. Rebuild after
changing the code, tests, requirements or inventory manifest.

PDF processing uses Docling's native `docling-parse==4.7.1` with
`docling-core==2.51.1`. It extracts the embedded text layer, without OCR,
layout inference or a runtime model download. The Markdown path uses the
standard library. Scanned documents and arbitrary input directories are
outside this slice.

## Inspect and test

The default command prints the full stable JSON projection to stdout.
The worker writes run metadata separately to stderr. Podman may add a
provider banner on stderr and build output on stdout, so build first and
omit `--build` when capturing the JSON. The reported SHA-256 covers the
canonical UTF-8 projection before the terminal newline.

| Purpose | Local | Compose after build |
| --- | --- | --- |
| Full manifest | `python -B -m ingest` | `podman compose run --rm -T ingest` |
| Tests | `python -B -m unittest -v` | `podman compose run --rm -T ingest python -B -m unittest -v` |

Tests use real Docling for replay and locators. They also check rejected
inputs on temporary copies, simulate parser failures and inject divergent
replays. A rejected batch exits nonzero without a projection. Inspect stderr
for the failing check.

## Frozen synthetic inputs

The fictional Mica vane manual starts with “indicator drift: see sensor offset.”
on physical page 1 in both revisions. A new field check in r2 moves the
definition. Open the file in a viewer using the physical position, then
check the printed footer and exact quote.

| Input | Glossary physical page | Printed label |
| --- | ---: | --- |
| [Revision 1](fixtures/input/mica-r1.pdf) | 2 | A-1 |
| [Revision 2](fixtures/input/mica-r2.pdf) | 3 | A-2 |
| [Workshop note](fixtures/input/notes.md) | none | none |

The [original text and renderer](fixtures/reproduce.py) are included for
provenance. With optional ReportLab 4.4.9 installed, `python -B fixtures/reproduce.py`
recreates the PDFs, note and fixture manifest in memory and checks every byte.
It never rewrites the fixtures. ReportLab is unnecessary for ingest and tests.

The worker pins [the inventory](fixtures/manifest.json) by SHA-256, checks
exact filenames and count, verifies every raw digest before parsing and
parses the same verified bytes. It checks each PDF page against the authored
text digest and explicit label. Markdown uses LF and PDFs are binary in Git.
Keep real documents and secrets out of this repository. The separate v1
worker implements the graph acceptance case described in that contract.
