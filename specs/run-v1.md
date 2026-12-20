# Local retrieval v1 runbook

> Historical scope. The [terminal v1.3 specification](nlq-v1.3.md) and
> [current runbook](run-nlq-v1.3.md) supersede this as the main application
> path. The original commands and test records below remain for replay.

Run from the repository root. Use 64-bit CPython 3.12, a running Linux amd64
Podman engine with read-only mounts from this checkout, and a Compose provider.
Tested with Windows Python 3.12.7, Podman 5.7.1, podman-compose 1.5.0 and a
31 GiB Linux VM. No host database, Python database driver or GPU is required.

## Local search page

With a fresh checkout run `python -B demo.py setup` as described below.
With both editions already sealed, `python -B demo.py setup --reuse` rebuilds
the same image, migrates and rechecks the synthetic projection and seal
identities. It skips model downloads and fails on a missing seal. Run the
following after either setup, including after editing the image inputs.

```sh
python -B demo.py web
python -B demo.py check-app
```

Visit [127.0.0.1:8765](http://127.0.0.1:8765/). The initial keyword search
is **sensor offset**. For the two-hop example choose **Follow reference**,
enter **indicator drift** and click **Search**. Inspect the page 1 redirect
and the definition on r2 page 3/A-2 or r1 page 2/A-1. Each selection checks
the citation again. Open the IDs section to compare against CLI output.
Open the corresponding local fixture manually if you need the original PDF.

The [v1.2 API contract](evidence-v1.2.md) accepts JSON only. For example,
in PowerShell use

```powershell
$base = 'http://127.0.0.1:8765/v1'
$query = @{ text = 'indicator drift'; route = 'graph' } | ConvertTo-Json
$hit = Invoke-RestMethod "$base/search" -Method Post -ContentType application/json -Body $query
$pin = @{
    release = $hit.release
    generation = $hit.generation
    scope = $hit.scope
    evidence_id = $hit.evidence[1].evidence_id
} | ConvertTo-Json
Invoke-RestMethod "$base/evidence" -Method Post -ContentType application/json -Body $pin
```

The server connects as the fixed synthetic reader. The client cannot choose
a principal. An unavailable citation yields 404 even when a later rollback
reactivates its edition. Integrity and database failures return 503. The web
service has no model mount or model route. Its dedicated bridge allows a
return route for Windows port forwarding and does not enforce egress isolation.
Only 127.0.0.1:8765 is published. All local users share test access. This demo
has no production authentication or document server. Stop the page with
`podman compose -p di_retrieval_v1 -f compose.retrieval.yaml stop web`.

`check-app` exercises the published service, then creates a disposable
PostgreSQL database using the pinned projection and 19 stored E5 vectors.
It tests actual reader, limited and outsider logins, graph visibility,
revocation, stale generations, guarded tables and migrations. The vector
SQL check substitutes one existing stored vector for query encoding.
The separate [browser check](../browser_check.py) needs r2 active and
Playwright with its matching Chromium browser. Optional setup and run

```sh
python -m pip install playwright==1.62.0
python -m playwright install chromium
python -B browser_check.py
```

### Local v1.2 test record

All 37 host tests and 18 original container tests passed. Host and Podman
ingest smoke checks matched the pinned digest. With the pre-existing seals,
`setup --reuse`, `web` and `check-app` passed. The CLI and Chromium
151.0.7922.34 reopened the exact r2 definition on page 3/A-2. The browser
check covered desktop and mobile viewport sizes, delayed search and citation
responses after clearing the query, and a simulated unavailable citation.
A Windows concurrent cache test exposed a replacement race. After switching
to rename and checking the winner, 50 repetitions with synthetic bytes passed.

No fresh embedding or generation calls were made for this card.
`check`, `app-gate` and `gate` below are separate model-backed paths.
The v1.1 application pass and the earlier compliance failure remain historical.

## Replay and inspect

```sh
python -B demo.py setup
python -B demo.py check
python -B demo.py search graph "indicator drift"
python -B demo.py search lexical "sensor offset" --k 1
python -B demo.py search vector "instrument calibration bias" --k 1
python -B demo.py search fusion "sensor offset" --k 2
python -B demo.py search graph "indicator drift" --expect r1
python -B demo.py source r2 evidence:ba70b3ca0efc1ebc6b9091b83f30bcac4791b2b3a6a4e66dc0587e72c5023c0d
```

Setup fetches public model files if absent, runs an explicit
`podman build -f Containerfile.retrieval -t localhost/di-retrieval:v1 .` and
starts the [Compose project](../compose.retrieval.yaml). It uses PostgreSQL
16.12 with pgvector 0.8.1 and a Python 3.12.14 worker. Both base images are
pinned by digest. The worker uses the original Docling pins plus the
[retrieval dependencies](../retrieval/requirements.txt). Cold setup needs
Docker Hub, PyPI and Hugging Face. Downloads stay local. Model files live in
ignored `.models/` and are verified against [revision and SHA-256 pins](../retrieval/assets.py).

The four worker services share the image. Ingest checks the original fixture
bytes and the v0.1 projection digest before storing JSONB. Project validates
IDs and exact supports against that projection. Index creates 384-dimensional
embeddings and seals both candidates atomically. A separate initialization
step selects r2 only when generation is zero. Query uses a reader login with
SELECT on two scoped views. Database migrations are transactional and checked
by digest. Persistent data and the Unix socket use project volumes. To stop
the database while retaining data, run
`podman compose -p di_retrieval_v1 -f compose.retrieval.yaml stop db`.

A fresh release contains one manual revision and the shared workshop note.
r1 has 8 passages and r2 has 11. The same note retains its IDs across releases.
Both graph hops require independently authorized support. Graph mode returns
the redirect and definition together as a single path. Each relative PDF
link uses a physical page. Resolve an evidence ID with `source` to recheck
the release, entitlement, digest and locator. An unavailable link yields
JSON null. No PDF server is running.

The release precondition `--expect` can only narrow results. A fresh r2
database withholds the r1 request above. Each query pins scope, release and
generation in a read-only repeatable-read snapshot. For an intentional
operator switch, use `python -B demo.py publish r1 1` only if the returned
generation is 1. Roll back with `python -B demo.py publish r2 2` if it is 2.
Stale generations fail. The acceptance test exercises switches in its own
temporary database and removes only that database. Replaying setup preserves
the current selection.

The database and CLI workers have networking disabled and no published ports. Socket
access trusts the local project operator. The role-based filtering tests
exercise the read path, not isolation from a machine administrator or anyone
who can read this synthetic checkout. No actual customer documents belong here.

## Ranking and acceptance

[MIT E5-small-v2](https://huggingface.co/intfloat/e5-small-v2/tree/ffb93f3bd4047442299a41ebb6fa998a38507c52)
runs on CPU with ONNX Runtime 1.23.2. Use `query: ` for search and `passage: `
for indexed text. Tokenization caps input at 512 tokens. Pool over the
attention mask and normalize to unit length. A device discovery warning on
the CPU-only VM does not change the selected provider.

Keyword ranking uses PostgreSQL simple full-text search. Vector ranking uses
exact cosine similarity. Both use the materialized eligible set before any
limit. Fusion sums `1/(60+rank)` over up to `min(4K,80)` eligible rows
per lane, breaks ties by evidence ID, then returns up to K. Scores indicate
rank only. Unknown aliases, no hits and failed preconditions return empty
evidence and null scope, generation and release. Vector search
can return weak neighbors. No relevance cutoff is calibrated.

`check` runs [the integration suite](../acceptance.py) with real embeddings,
two competing transactions, rollback during a pinned read, exact ID and
locator comparisons, withheld evidence and independently denied graph hops.
It also tests stronger hidden candidates and a semantic query with no lexical
hit. Run `python -B -m unittest -v` with the original ingest dependencies for
the host regression and citation validator tests.

## Application answers and model compliance

Use host Python 3.12 with `llama-cpp-python==0.3.16`. On a new environment
install that exact version in a virtual environment. A source build requires
CMake and a C++ toolchain if a matching CPU wheel is unavailable. The tested
Windows host already had this package. Retrieval and indexing work without it.

After code changes, rebuild the worker before the integration suite. For the
[bounded answer policy](answers-v1.1.md), run

```sh
python -B demo.py setup
python -B demo.py check
python -B demo.py ask r1
python -B demo.py app-gate
```

Run with r2 active. The host loads the hash-verified, Apache-2.0
[Qwen2.5-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)
file, downloading it from the publisher if needed. The optional model uses
four CPU threads, no GPU layers, context 2048, seed 42, temperature zero and
at most 96 new tokens. The only question is “What is sensor offset?”

`ask` searches the requested edition through the same release-pinned fusion
path as the CLI. The edition is a precondition. Empty evidence produces
`no_verified_evidence`. Genuine evidence lacking the authored definition
produces `insufficient_support`. Both return an application abstention with
`model_called: false` and null prompt, raw response and usage. Neither loads
nor downloads Qwen. Retrieval can still use E5. Operational errors propagate.

With support, the model must copy the exact definition and its evidence
label. A fresh source lookup must match the cited row including the revision
and locator. The structured evidence remains authoritative if validation fails.

- `app-gate` requires one real r2 generation with verified evidence and a
  deterministic r1 abstention. Reports go to `out/app-gate-<id>.json`.
  The real r2 redirect-only entitlement check runs separately in `check` on
  the disposable database.
- `python -B demo.py gate` is the original model-compliance experiment.
  It still requires two real generations, including exact `ABSTAIN` from
  the model on the empty case. New reports go to `out/llm-compliance-<id>.json`.
  Application abstention does not demonstrate model compliance.

Both gates exit nonzero on a failed expectation. Reports stay local.
The read-only GitHub Actions workflow runs host unit tests and synthetic
ingest smoke on Python 3.12. Podman integration, PostgreSQL and real model
generation remain local checks.

## Application v1.1 test record

All 31 host tests and the ingest smoke passed. The rebuilt baseline image
passed its 18 original tests and produced the same manifest digest. The
rebuilt retrieval worker passed `setup` and `check`, including the active r2
reader who could see only the redirect and received `insufficient_support`.
Normal test database cleanup succeeded.

The application gate passed. The local Qwen generation cited the exact
definition on r2 page 3/A-2, line 2, span [9,70). Its source lookup matched.
The r1 precondition returned `no_verified_evidence`. Neither abstention
invoked Qwen. The historical model-compliance experiment was not rerun,
and the archived transcript digest below was unchanged.

## Test record for implementation a5c6786

**Retrieval passed. The model compliance gate exited 1.** No further model
calls or prompt changes followed this gate.

- `python -B demo.py setup` was run twice. The release remained r2, generation 1.
  The projection digest was
  `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
- `python -B demo.py check` passed. Both graph-only revisions resolved the
  redirect on physical page 1 and the definition at r1 page 2/A-1 or r2
  page 3/A-2. Rehashed neighboring support failed. A pinned read survived
  rollback. Two stronger excluded hits could not hide an eligible top-one
  result in any ranked route.
- CLI lexical and fusion searches for `sensor offset` returned the r2
  definition first. For `instrument calibration bias`, keyword search
  found nothing and exact E5 cosine ranked the definition first at 0.79511.
  The r2 source lookup matched. A request for r1 returned null.
- All 18 original ingest tests passed on both Windows and Podman. The two
  host citation tests also passed. These validator tests use example strings.
  The gate used real generation twice.

With r2 active, `python -B demo.py gate` asked “What is sensor offset?”
The two unedited replies were

| Required edition | Evidence rows | Raw model output | Outcome |
| --- | ---: | --- | --- |
| r2 | 2 | `[E1] sensor offset: the reading shown when the vane rests at zero.` | Verified by fresh lookup on physical page 3, A-2, line 2, span [9,70) |
| r1 | 0 | `no evidence` | Withheld all evidence. The model made no factual claim but failed the exact ABSTAIN requirement. The validator rejected the response. |

E1 resolved to
`evidence:ba70b3ca0efc1ebc6b9091b83f30bcac4791b2b3a6a4e66dc0587e72c5023c0d`.
The local, untracked raw transcript is `out/llm-gate.json` (6,797 bytes,
SHA-256 `7dadc0d096135a19596ec09f6d7dd67212e34e0da2aaabf8cf16c6fc7498eb86`).
The v1.1 commands leave this original file intact. No clean Windows runtime install,
general QA benchmark, offline build or production authorization test was run.
