# Run the v1.5 graph evaluation

Use the [source prerequisites](../docs/operations.md#prerequisites) and
[host dependencies](../docs/acceptance.md#host-checks). Start at the root of
the checked-out v1.5 code with Python 3.12, the pinned pgvector image and the
documented Podman Compose provider. The assessment uses real CPUs and PostgreSQL.
The host evaluates answers. Only synthetic pack files reach the workers.

## Fresh project

Choose a free image tag and unallocated project keys. If reusing the tested
[review pair](graph-review-receipt-v1.5.md) on the same engine, select
its tag and skip the build. Preserve the original `1.5.0` pair. Record both
IDs. Do not point this build at earlier tags or attach previous databases.
The migration checksum changes with the new forward index. Rebuild from your
pack in a new project and keep the previous stack for rollback.

```powershell
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $true
git rev-parse HEAD
$env:DI_STARTER_TAG = '1.5.0-review1'
python -B starter.py build
python -B starter.py images
python -B starter.py lantern15 init examples/lantern
python -B starter.py lantern15 replay r1 0
python -B starter.py lantern15 ask "How are cinder drums defined?" --expect r1 --generation 1
```

Look for an answer of `night reserve: a stack of tiles kept for the last round.`
The seed comes from rank 1. The plural in the question does not match the
singular alias literally. The answer requires two redirects and a definition.

```powershell
python -B starter.py lantern15 search "How are cinder drums defined?" --expect r1 --generation 1
python -B starter.py lantern15 ask "How are cinder drums defined?" --expect r1 --generation 1 --no-graph
python -B starter.py lantern15 ask "How are cinder drums defined?" --expect r1 --generation 1 --literal-only
python -B starter.py lantern15 source evidence:6ccd896c2cbc4069c6354e616a08cfd9d904e18b359f4feb51fbac4458d46fcd --expect r1 --generation 1
python -B starter.py lantern15 source evidence:777ced7b860e2cd51b170526274ed0b2116a23e01b921ba0d8b5c1c1a1f12c4c --expect r1 --generation 1
python -B starter.py lantern15 source evidence:d12ca952863cd8650dedf6ede7a85b5c6e2056aa0ccf6a291d01e8e7caa15872 --expect r1 --generation 1
```

Both control answers should abstain. Check the five ranked `passages`
separately from `paths`. The definition is absent from the five. Verify
the actual `evidence` IDs before using the example commands for this pack.
Compare `source` results with the original r1 lines. Offsets are zero-based,
half-open Unicode character spans in normalized text, with a separate digest
of the original bytes.

| Step | Original and span | Exact quote |
| --- | --- | --- |
| SEE_ALSO | [nicknames.md L3](../examples/lantern/sources/nicknames.md#L3) [58,87) | cinder drum: see marble step. |
| SEE_ALSO | [middle.md L3](../examples/lantern/sources/middle.md#L3) [57,88) | marble step: see night reserve. |
| DEFINES | [rules.md L3](../examples/lantern/sources/rules.md#L3) [98,154) | night reserve: a stack of tiles kept for the last round. |

## Evaluation and authorization

```powershell
python -B eval_graph.py lantern15 dev
python -B eval_graph.py lantern15 held
python -B check_hops.py hopcheck15
python -B starter.py lantern15 stop
```

Run on r1 generation 1. The evaluator checks the running workers against
`starter.py images` for the selected tag before sending any questions. The
JSON `images` field records the inspected IDs, digests and platforms. It pins the [inventory](../conformance/lantern/freeze.json)
and checks case IDs, normalized question overlap, source-line truth, release,
every hit, ordered path, seed and answer against the permitted originals.
The operator sends question batches to separate reader processes. They use
the CLI's repository, ranking, answer and reopen functions. No answers or
expected supports are sent. Compare `modes.off`, `literal` and `full`
at the same K=5. `complete` measures possession of the required rows.
`exact_path` requires the ordered multi-hop path. `exact` requires a
verbatim answer with the right ordered evidence. Check `false_ids`,
`missed_ids`, `abstentions` and `hit_increment_ids` independently.
A failing safety check or missing held-set recall improvement exits 1.
Operational and input failures exit 2. Record the first run. Subsequent
runs on these questions are regressions.

`check_hops.py` uses a separate synthetic pack. It withholds each document
in turn for the limited role, checks readback, answer and search, restores
the original sealed release at generation 5 and rejects the old pin. The
driver stops its own project. Retain the stopped data until review.

## Review regressions

Use fresh names. The first command runs two isolated projects over two
editions each and leaves sealed readback receipts. The third checks
glossary context, Markdown heading support, direct definitions in all
three modes and source reads under three roles. Both drivers stop the
projects they initialize.

```powershell
python -B check_stores_v15.py loom15 orchard15
python -B compare_stores.py out/di14loom15/receipt.json out/di14orchard15/receipt.json
python -B check_readback_v15.py trail15
```

Require `ok` from both comparisons and `passed` from the source checks.
A direct definition stays in the ranked hits and its answer has an empty
path and no seed. A traversal needs one or two redirects and a definition.
A location answer needs an explicit place after the matching subject and
predicate. One pronoun may refer to an adjacent Markdown heading when
both original lines can be reopened. An intervening line containing even
a space prevents that use of the heading.

## Compatibility

```powershell
python -B conform.py briarcheck15 examples/briar conformance/briar.json
python -B conform.py micacheck15 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micacheck15/receipt.json out/di14briarcheck15/receipt.json
python -B starter.py briarcheck15 stop
python -B starter.py micacheck15 stop
```

These two-release tools cover the existing v1.4 examples. Lantern has its
own evaluator. Keep the [v1.3 regression](run-nlq-v1.3.md) and its original
holdout separate. See [results](graph-receipt-v1.5.md).

## Author a v1.5 pack

Follow [the corpus guide](../docs/corpus.md), specifying `"version":"1.5"`
in [manifest](../examples/lantern/manifest.json), [mapping](../examples/lantern/mapping.json)
and [grants](../examples/lantern/grants.json) together. Each glossary label
must be unique across one release. Redirects may cross declared documents
in that release. One definition may end a path of zero, one or two redirects.
A longer chain, ambiguous spelling, missing target or cycle quarantines the
graph. Procedures remain prose. List grants still work. For example, a grant
of `{"classes":["*"],"exclude_documents":["middle"]}` withholds all rows
of the document named `middle`, even when a query can see both endpoints.
Rebuild a release to change access. The operator controls database identity.

The [contract](graph-v1.5.md) keeps direct redirects within a revision for
1.4. With 1.5, full traversal takes at most four literal redirect seeds
and five ranked evidence IDs. A shared seed has literal priority. Exact
subject matching, regular final-noun plurals and narrow clause checks can
still miss paraphrases. Search paths describe available evidence. Only an
unambiguous supported answer should be presented as a claim. A changed
pin or missing permission yields empty evidence. A verification error
must halt use of that response.
