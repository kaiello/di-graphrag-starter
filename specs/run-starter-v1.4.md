# Portable starter runbook · v1.4

**Historical v1.4.2 runbook.** Use [its original checkout](https://github.com/kaiello/di-graphrag-starter/tree/75ecab1e1c84d5a660bb7111128dd5d76f02968f)
for these defaults. For this branch use [the v1.5 runbook](run-graph-v1.5.md).

**Reference run.** For a fresh handoff start at the [repository entry
point](../README.md). Choose [source build](../README.md#quickstart)
or [exact image transfer](../docs/images.md). That version defaults to
`1.4.2` when `DI_STARTER_TAG` is unset. Use a fresh tag to avoid replacing
existing images. See the [v1.4.2 receipt](starter-receipt-v1.4.2.md) for
the patch results. The [original v1.4 instructions](https://github.com/kaiello/di-graphrag-starter/blob/33e4148490333f4cb96034f055a1bef4e1d89628/specs/run-starter-v1.4.md)
remain pinned to the earlier checkout.

Run from the checkout root. Use 64-bit Python 3.12, a running Linux amd64
Podman engine, Podman Compose and enough disk for the images and model.
Tested on Windows with Python 3.12.7, Podman 5.7.1 and podman-compose 1.5.0.
Use the [pack contract](starter-v1.4.md) to supply a different pack. Keep
expected answers outside the pack. Only fictional text is in scope here.

## Build once

```sh
python -B starter.py build
```

The host launcher uses the standard library. Build also verifies or fetches
the two [pinned public E5 files](../retrieval/assets.py) under `.models/`.
Python and pgvector images and Python wheels may need registry or PyPI
access. The recorded run used cached layers and existing checked E5 files.
A first-network installation and offline setup are unverified.

The builder gives Podman a new context containing only the 16 explicitly
allowed [runtime inputs](../starter.py). Neither corpus, truth, legacy
loader, manifest, host model cache nor generated artifact is in any layer.
The app images share a pinned Python base and dependency layers. Compose
uses their resolved local image IDs. There are no published registry
references for the two app images.

## Run one team

```sh
python -B starter.py theater142 init examples/briar
python -B starter.py theater142 replay r1 0
python -B starter.py theater142 ask "What does velvet hush mean?"
python -B starter.py theater142 ask "What does velvet hush mean?" --no-graph
python -B starter.py theater142 replay r2 1
python -B starter.py theater142 search "How should I wrap the brass mask after rehearsal?"
python -B starter.py theater142 ask "How should I wrap the brass mask after rehearsal?"
python -B starter.py theater142 ask "Who rings the bells?"
python -B starter.py theater142 ask "What does velvet hush mean?" --expect r2 --generation 2
```

Choose an unused project key of 2–29 lowercase ASCII letters or digits,
starting with a letter. `init` refuses existing state. It copies the three
configuration files and declared sources into `out/di14theater142/pack`.
Each project also has its own model and peer configuration copies,
work directory, database and socket volumes. Use a
fresh project after changing the input package or migration. The project
keeps the exact running container IDs. Rebuilding a tag does not upgrade
it. To reopen the confirmed r2 definition, copy the returned evidence ID
and pin both release and generation. For the frozen example run

```sh
python -B starter.py theater142 source evidence:24ea35debd75db0f74eebde6591b845f52dee591a1e4acf9a31626426b7daee5 --expect r2 --generation 2
python -B starter.py theater142 stop
python -B starter.py theater142 start
python -B starter.py theater142 status
```

Stop preserves the containers, inputs, work and database. On that same
project at r2 generation 2, repeat `replay r2 2` to check idempotency.
Use `python -B starter.py theater142 promote r1 --generation 2` for rollback.
The previous r1 generation 1 and r2 generation 2 links now fail. Use
`status` for the current generation before any promotion.

## Separate stage commands

On an initialized project with generation 0, the following commands
expose the individual steps inside `replay r1 0`. Use them instead of the
first replay to inspect intermediate results.

```sh
python -B starter.py theater142 ingest r1
python -B starter.py theater142 embed r1
python -B starter.py theater142 graph r1
python -B starter.py theater142 load r1 --generation 0
python -B starter.py theater142 promote r1 --generation 0
```

- `ingest` verifies the whole inventory before parsing. It creates
  `work/r1/ingest.json` under the project. Docling Parse reads native text
  from physical pages. UTF-8 Markdown uses NFC and LF. Each nonblank line
  is one passage and an exact evidence span. Only ingest can create missing
  stage directories. The local operator must keep the directory tree stable.
  Links, junctions and parent traversal in stage paths are rejected.
- `embed` and `graph` independently check the projection. Each replaces
  its own versioned JSON atomically. The envelope hashes the version,
  kind, parent digest and payload in canonical JSON. Graph has no socket
  or database credentials. The CPU encoder uses MIT-licensed
  [E5-small-v2](https://huggingface.co/intfloat/e5-small-v2/tree/ffb93f3bd4047442299a41ebb6fa998a38507c52),
  masked mean pooling, L2 normalization, 384 dimensions and a 512-token
  cap. It prefixes the two inputs with `passage: ` and `query: `.
- `load` verifies the handoffs against the originals, graph rules and
  freshly recomputed vectors. This deliberate small-pack tradeoff also
  applies to `promote`. Keep the work files for retries and rollback.
  A transaction lock serializes migrations and generation checks.
  Candidate writes, complete readback and sealing commit together.
  Check every stored row, typed edge, permit, model association and
  float32 vector. Only `promote` can switch the active release. A
  different active target increments the generation once. A stale writer
  must re-read state. Failed validation exits nonzero. Quarantine is
  logical, with no durable review queue.
- `ask` and `search` use the same read-only worker. Exact cosine and
  PostgreSQL keyword search run on authorized active rows before rank
  fusion. Five ranked excerpts and up to four exact alias paths feed
  the existing selector. Both claims on a path need their own visible
  evidence. The worker opens a second snapshot, rechecks the generation
  and authorization and re-extracts each cited line from verified bytes.
  `search` exposes passages separately. `ask` returns an exact line or
  abstains. Stale or unauthorized `source` returns JSON null. Operational
  errors return nonzero, including a source failing its digest.

This is a trusted local operator setup. The PostgreSQL service listens on
Unix sockets only. Peer authentication maps fixed worker UIDs to logins.
The three query services have no capabilities, no network and no write
access to base tables. No question argument chooses a role. The operator
controls Podman, the loader and the filesystem. A person with shell access
inside a worker can read its mounted pack. The demonstration tests the
application and database boundary, with no hostile-host isolation or
production identity provider. Each project serves one scope. Grants are
fixed for a sealed release.

## Run the engineering gate

Install the pinned host Docling requirements in a Python 3.12 environment
for independent source comparisons. See [host setup](../README.md#local-smoke).
After `build` use fresh project keys. These commands reproduce the patch run.

```sh
python -B conform.py briarcheck142 examples/briar conformance/briar.json
python -B conform.py micacheck142 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micacheck142/receipt.json out/di14briarcheck142/receipt.json
```

The two gates can run independently. A gate sees only its own pack and
host-side answer key. Each checks image metadata and mount boundaries,
compares the readback to a local projection, then checks exact answer
locators against separately authored expectations. It injects faults only
on its own disposable snapshots and restores them. Only the last command
compares the receipts. A team can run its own gate alone.
Use new keys and matching receipt paths to repeat the pair.

The [original receipt](starter-receipt-v1.4.md) records the results, commands,
contract hashes and checked locators. The complete local JSON includes
the source rows, edges, permits, evidence/model pairs, ranked IDs, stage
digests and seal per release. Keep it outside Git.

## Review gate

Have a delivery team independently run the unchanged images on its own
two-revision synthetic pack and return its conformance receipt. For this
operator suite use `r1` and `r2`, the sample access transitions and a
separate oracle shaped like [this example](../conformance/briar.json).
Each release needs the redirect, definition and non-glossary locator in
order. Change the questions and expected spans with the corpus. Fixture
design and test roles are constraints of the acceptance suite. The normal
worker accepts other release keys and questions.

Review unsupported questions and misses separately from source integrity.
This narrow English selector can miss paraphrases and conflicts outside
its candidate set. No general answer-quality, scaling, multi-tenant or
human handoff claim follows from this replay. No generator was called.
The earlier [model-only failure](run-v1.md#test-record-for-implementation-a5c6786)
and [v1.3 blind results](run-nlq-v1.3.md#measured-results) remain on record.
