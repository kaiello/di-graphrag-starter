# Terminal GraphRAG runbook · v1.3

This runbook covers the [v1.3 Mica baseline](nlq-v1.3.md) and its
[maintenance patch](https://github.com/kaiello/di-graphrag-starter/commit/c74ca54a5b9a3ef6652254dd21caf7eafca4303d).
The [self-serve goal](../GOAL.md) and [proposed v1.4 design](starter-v1.4.md)
require a separate team handoff. The current commands cannot onboard
arbitrary team manifests. See the [earlier runbook](run-v1.md) for model
pins and historical experiments.

## Setup

Run from the repository root with 64-bit Python 3.12, a Linux amd64 Podman
engine, a Compose provider and access to this checkout for read-only mounts.
The local checks used Windows Python 3.12.7, Podman 5.7.1 and podman-compose
1.5.0. The [worker image](../Containerfile.retrieval) includes Python 3.12.14
and Docling's native text parser 4.7.1. PostgreSQL 16 and pgvector use the
[existing Compose project](../compose.retrieval.yaml). No host database,
browser or language model runtime is required for the terminal path.

For a new database use `python -B demo.py setup`. First setup downloads
public image layers, Python wheels and [pinned E5 assets](../retrieval/assets.py).
A cold install was not repeated for this change. With both editions already
sealed and E5 cached, the replay used

```sh
python -B demo.py setup --reuse
```

This rebuilds the worker, checks migration digests, replays Docling and
validates projected rows, seals and embedding IDs. It preserves a prior
edition selection. Online setup can be necessary if dependencies are missing.
Keep model files and generated reports outside Git.

## Ask or inspect

With r2 active at generation 1, run

```sh
python -B demo.py nlq "What does indicator drift mean?"
python -B demo.py nlq "What does indicator drift mean?" --no-graph
python -B demo.py nlq "Which value is displayed at 0 when the vane is stationary?"
python -B demo.py nlq "How do I perform the field check?"
python -B demo.py nlq "What do the Mica manuals describe?"
python -B demo.py nlq "What is sensor offset?" --expect r1
python -B demo.py nlq "What is sensor offset?" --generation 777
```

The first answer is the exact line **“sensor offset: the reading shown when
the vane rests at zero.”** The returned evidence identifies both passages.

| Role | Source | Printed label | Line | Normalized span |
| --- | --- | --- | --- | --- |
| SEE_ALSO | [r2 PDF](../fixtures/input/mica-r2.pdf#page=1), physical page 1 | Unknown | 2 | [30,65) |
| DEFINES | [r2 PDF](../fixtures/input/mica-r2.pdf#page=3), physical page 3 | A-2 | 2 | [9,70) |

The definition ID is
`evidence:ba70b3ca0efc1ebc6b9091b83f30bcac4791b2b3a6a4e66dc0587e72c5023c0d`.
Without graph expansion this question abstains. The field-check instruction
uses an eligible heading and step on r2 page 2/A-1. The instruction is
absent from r1. The manual-description answer cites the note on line 3.
The two pin mismatches return `{"status":"abstained","evidence":[]}`.
Invalid input and operational errors fail separately with nonzero exit.

For an example of a supported question that the selector could not handle,
compare the following commands.

```sh
python -B demo.py nlq "What definition do I get if I follow the indicator drift cross-reference?"
python -B demo.py nlq "What definition do I get if I follow the indicator drift cross-reference?" --passages
```

The first abstains. The second shows reverified search results and a typed
path. A neighbor can be relevant or weak. `search_results` never asserts
that a passage answers the question. An unavailable pin yields empty
`passages` and `paths`, without disclosing the active release.

## Retrieval and answer boundary

1. A local test reader pins the scope, active edition and generation. Only
   eligible rows and claims are visible. The CLI accepts no principal.
2. PostgreSQL ranks up to 32 normalized keyword alternatives and compares a
   local E5-small-v2 query vector to permitted 384-dimensional passage vectors.
   Exact cosine scoring and simple text search each contribute up to 20
   candidates. Reciprocal rank fusion returns five, with evidence ID breaking
   ties. The optional graph stage follows exact permitted aliases through at
   most four SEE_ALSO → DEFINES paths. Mica currently has only one such pair.
3. The selector checks question terms against one line, a heading and its
   adjacent step, or a supported definition. It uses a limited English
   normalization vocabulary and withholds ambiguous matches. It cannot
   establish entailment for arbitrary wording or detect every contradiction.
4. A new database snapshot must have the same scope, release and generation.
   Read back every required row with the same reader. Verify original file
   bytes, rebuild the text unit and check the complete line and span. Stale
   or revoked evidence cannot be substituted from another revision.

No generator participates. No hosted credential or service was needed.
The [old model failure](run-v1.md#test-record-for-implementation-a5c6786)
remains recorded. Neither generation gate was rerun for v1.3.

## Regression commands

Use the [host prerequisites](../README.md#local-smoke) before running
the host checks. These commands were exercised locally.

```sh
python -B -m unittest -v
python -B -m ingest --smoke
podman compose run --rm --build -T ingest python -B -m ingest --smoke
podman compose run --rm -T ingest python -B -m unittest -v
python -B demo.py check
python -B demo.py eval-nlq
```

The original [v1.3 implementation](https://github.com/kaiello/di-graphrag-starter/commit/701cd923626de43b86f59ce80453bd2ba6d211dd) passed 44 host tests. The standalone ingest image passed
18 tests. Both smoke runs matched the frozen manifest digest in the README.
The existing PostgreSQL regression passed, including publication races,
permission filtering and real semantic search. The optional `python -B demo.py check-app`
also passed against the existing running v1.2 web service. It is outside
the terminal workflow. Hosted CI covers host tests and ingest smoke only.

## Measured results

The [evaluation](../nlq_eval.py) creates a disposable database, projects the
original fixtures, computes local E5 vectors and uses real reader logins.
It runs the same query function as the CLI. The answer key uses authored
lines, Markdown or physical page locations, IDs and exact spans. A correct
answer must include all required supporting rows in order at the right
scope, generation and revision. The separate retrieval score asks whether
the target line or full required path was available before selection.

| Set | Graph | Target in top 5 | Complete support | Exact answers | Correct negative abstentions | False answers |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Development | Off | 16/16 | 13/16 | 13/16 | 9/9 | 0 |
| Development | On | 16/16 | 16/16 | 16/16 | 9/9 | 0 |
| Held out | Off | 11/11 | 9/11 | 2/11 | 4/4 | 0 |
| Held out | On | 11/11 | 11/11 | 2/11 | 4/4 | 0 |

The 25 development cases include different authorization and edition settings
for repeated questions. An independent author prepared 16 questions from the
same synthetic sources. After freezing selection at
[4651fd2](https://github.com/kaiello/di-graphrag-starter/commit/4651fd2d41b6c3d3c810ef79b0576ae8342eec16),
one exact development duplicate was removed before scoring. The remaining
[15 held-out questions](../nlq_holdout.json) are now regression data.
The first run and the replay after adding `--passages` agreed.

Graph expansion supplied three additional development answers and two
additional held-out paths. It added no held-out answers. On questions
1–7, 9 and 10 the selector abstained despite available support. Its lexical
coverage and intent checks reject many ordinary paraphrases. The evaluation
reports those misses even when the command exits successfully. These small
synthetic counts provide no production accuracy or scale estimate.

## Maintenance replay

The patch passed 49 host tests and the same 18 standalone container tests.
The two smoke digests matched. Rebuilding with `setup --reuse`, running
`check` and rerunning `eval-nlq` reproduced all four rows above as regression
results. The local test database stayed at r2, generation 1. No new
blind set was scored.

The guard found zero matching ordered token sequences across the 25 and
15 cases. Development case 16 and former holdout case 11 both ask which
revision of the manual is in use. Their wording differs but their normalized
content concepts coincide. Retain both cases. Token checks cannot prove
independence of meaning.

With the same local setup, these checks exercised punctuation and direction.

```sh
python -B demo.py nlq "What does INDICATOR-drift mean?"
python -B demo.py nlq "What does indicator/drift mean?"
python -B demo.py nlq "What does drift indicator mean?"
python -B demo.py nlq "Which term does sensor offset reference?"
```

The first two returned identical ordered evidence and the original answer.
The last two abstained. In a disposable database, a temporary view projected
a mixed-case `self-check` label from permitted claims to test discovery, scope
and denial. No synthetic self-check citation was added. The full traversal
test used the frozen Mica graph.

The worker streams eligible labels in batches and uses the question tokenizer
on both sides. It can scan every eligible label. Measure this cost before
scaling beyond the fixture. At most four unambiguous matches reach traversal.
Keyword selection uses descending length and alphabetical ties for the 32
slots. Short identifiers can still be excluded. The full question continues
to feed the E5 query encoder.

To stop the database while retaining its volumes, run
`podman compose -p di_retrieval_v1 -f compose.retrieval.yaml stop db`.
Stop the optional web service separately if it was started.
