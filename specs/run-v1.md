# Local retrieval v1 runbook

Run from the repository root. Use 64-bit CPython 3.12, a running Linux amd64
Podman engine with read-only mounts from this checkout, and a Compose provider.
Tested with Windows Python 3.12.7, Podman 5.7.1, podman-compose 1.5.0 and a
31 GiB Linux VM. No host database, Python database driver or GPU is required.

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

All services run with networking disabled and no published ports. Socket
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
limit. Fusion sums `1/(60+rank)` over each lane's top K and breaks ties by
evidence ID. The returned scores are ranking signals, not confidence estimates.
Unknown aliases and failed preconditions yield empty evidence. Vector search
can return weak neighbors. No relevance cutoff is calibrated.

`check` runs [the integration suite](../acceptance.py) with real embeddings,
two competing transactions, rollback during a pinned read, exact ID and
locator comparisons, withheld evidence and independently denied graph hops.
It also tests stronger hidden candidates and a semantic query with no lexical
hit. Run `python -B -m unittest -v` with the original ingest dependencies for
the host regression and citation validator tests.

## Final optional LLM test

Use host Python 3.12 with `llama-cpp-python==0.3.16`. On a new environment
install that exact version in a virtual environment. A source build requires
CMake and a C++ toolchain if a matching CPU wheel is unavailable. The tested
Windows host already had this package. Retrieval and indexing work without it.

```sh
python -B demo.py gate
```

Run with r2 active. The host loads the hash-verified, Apache-2.0
[Qwen2.5-0.5B-Instruct Q4_K_M](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/tree/9217f5db79a29953eb74d5343926648285ec7e67)
file, downloading it from the publisher if needed. The optional model uses
four CPU threads, no GPU layers, context 2048, seed 42, temperature zero and
at most 96 new tokens. Each case uses the same `search fusion` and `source`
paths as the CLI. The fixed question is “What is sensor offset?”
The model must copy one exact definition line with its evidence label or
abstain when the requested edition is inactive. Short labels refer only to
items in this result. A fresh source lookup must match the full cited row.
Unsupported model text never becomes a citation. The original structured
response remains available even if validation rejects the reply.

`python -B demo.py ask r2` runs the individual positive case. The gate runs
both this case and the wrong-release r1 case with real generation and writes
the raw prompts, responses, usage, evidence and validator outcomes to
`out/llm-gate.json`. This is a bounded extractive test, not a general chat API.
The CLI exits nonzero if either case fails.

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
Running the gate again replaces that file. No clean Windows runtime install,
general QA benchmark, offline build or production authorization test was run.
