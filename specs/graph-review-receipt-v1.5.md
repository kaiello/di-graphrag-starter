# Card 2A review regression on v1.5

This is an observed regression on synthetic data. The
[original Lantern report](graph-receipt-v1.5.md), its 30 held questions,
the 10 development questions and all expected evidence stayed unchanged.
No independent blind trial took place. See the [review criteria](graph-review-v1.5.md)
and [replay commands](run-graph-v1.5.md).

## Revisions and boundaries

The implementation was tested in an isolated review checkout and carried
onto the [verified Fedora documentation merge](https://github.com/kaiello/di-graphrag-starter/commit/ce024c848c321dd07e7ecbd595cc25405a1cee7c).
All runtime, test and fixture bytes matched between the two checkouts.
The table maps the historical local commits to their landing equivalents.

| Change | Local review | Landing |
| --- | --- | --- |
| Original protocol | `8a2cf4c` | `e0ffb89c38eeabd6f78ea2e23fcc0ed2d5c5082c` |
| Frozen pack and questions | `c1f6593` | `7ebf458470c190767030ce6aad2c236564aeecc4` |
| First implementation | `9886b0a` | `c09252cbb9ebd71a16c051951985d613ae2599ff` |
| First receipt and runbook | `425706c` | `dadbdaa7774a2325361b5d8f62d55c1103515cb1` |
| Receipt and evaluator fixes | `9e45e0d` | `85b62e3ebcb91752809a09fb5497e2f4a03c29db` |
| Runtime and regression tests | `a48a08a` | `0dd8dc6e65c9d0002e9f20895a598d1603fc1daa` |

Windows, Python 3.12.7, Podman 5.7.1 Linux amd64 VM, podman-compose
1.5.0, existing dependency layers and verified local E5 assets. All
projects used fresh names and storage. No external model calls, real data,
registry uploads or cloud deployment. The [Fedora transfer](native-linux-v1.4.2.md)
applies exclusively to the v1.4.2 pair built in that rehearsal.

## Host checks on the original pair

The 16-file build inventory stayed
`e3a00bc10351a804651a8d87fe21e13ca00e4757e7862d1c81b114c22863e3d8`.
The original `1.5.0` pipeline and query configuration IDs matched the
[first report](graph-receipt-v1.5.md) before and after the host fixes.

```powershell
$env:DI_STARTER_TAG = '1.5.0'
python -B starter.py images
python -B check_stores_v15.py loom15 orchard15
python -B compare_stores.py out/di14loom15/receipt.json out/di14orchard15/receipt.json
python -B starter.py lanhost15 init examples/lantern
python -B starter.py lanhost15 replay r1 0
python -B eval_graph.py lanhost15 dev
```

Run this historical block at the **host fixes** commit with the original
images already present. The two PostgreSQL projects used the same local
filenames in independent scopes. Both reached r2 generation 2. All 12
direct and cross-document answers matched the original rows in order.
Both comparison commands returned `ok` with 6 evidence/model pairs,
18 edges and 10 permits per store. Local receipt SHA-256 values follow.

| Project | Receipt SHA-256 |
| --- | --- |
| Loom | `162394c66fcf2fae165eaeb9bab1e0af8bc703283e37df99cda35ec03b5ad459` |
| Orchard | `71ebd56428c93caabb648b9da777ea9a84b0fb02ba988ab16ddc00ed0eb4c667` |

The development report recorded the expected running IDs and 6/6 exact
full-mode answers. With the new pair selected against that same running
project, `eval_graph.py lanhost15 dev` rejected the mismatch with exit 2
and `unexpected application image`. The focused test also checks that no
question batch is sent. Stopped the project with `python -B starter.py lanhost15 stop`.

## Rebuilt review pair

```powershell
$env:DI_STARTER_TAG = '1.5.0-review1'
python -B starter.py build
python -B starter.py images
```

The two changed build inputs were `portable/query.py` and `retrieval/nlq.py`.
The canonical inventory became
`cda731c28755c7e26e15dbfa4e3e477f8130e04e2639ff02abc7c457ce360625`.
These are local configuration IDs and local manifest digests.
Use new tags and project names on a repeat run.

| Role | Configuration ID | Local manifest SHA-256 |
| --- | --- | --- |
| Pipeline | `f190d1cd3597716bfd6c6f4110edd39eaf1c425b71b66933cfdc7520f7bf4859` | `325aad756872712f948bc8bfb5406092fc8547bc294c67f190d3d1cd0050617f` |
| Query | `57308ec2efbfbcc7c15a240729b8d21100592f5e13e4346b53ae1d7acb8ce348` | `22eeae9e3aee05b0beb8e1041c86bbffb2dff4f14ad49578e107cb5a3d11fe00` |
| PostgreSQL | `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341` | `33198da2828a14c30348d2ccb4750833d5ed9a44c88d840a0e523d7417120337` |

## Matched Lantern regression

After initialization and replay, also run the
[CLI controls and three source commands](run-graph-v1.5.md#fresh-project)
with project `lanrev15`. Both
reports contained the exact IDs in the table above. The 85 rows and
10/30 question split matched freeze SHA-256
`bba36dd81aa37b4bd882b971662989c046156f22bb80c6796b7bdb0b7079f1ee`.

```powershell
python -B starter.py lanrev15 init examples/lantern
python -B starter.py lanrev15 replay r1 0
python -B starter.py lanrev15 ask "How are cinder drums defined?" --expect r1 --generation 1
python -B eval_graph.py lanrev15 dev
python -B eval_graph.py lanrev15 held
```

| Split at K=5 | Mode | Complete support | Ordered paths | Exact answers | Negative abstentions |
| --- | --- | --- | --- | --- | --- |
| Development | Off | 2/6 | 0/4 | 2/6 | 4/4 |
| Development | Literal | 5/6 | 3/4 | 5/6 | 4/4 |
| Development | Full | 6/6 | 4/4 | 6/6 | 4/4 |
| Observed held | Off | 7/21 | 0/14 | 4/21 | 9/9 |
| Observed held | Literal | 16/21 | 9/14 | 13/21 | 9/9 |
| Observed held | Full | 21/21 | 14/14 | 16/21 | 9/9 |

Ranked target recall was 2/6 on development and 8/21 on held. Including
literal paths brought the targets to 5/6 and 17/21. Including hit-seeded
paths brought them to 6/6 and 21/21. The held negatives covered five reader,
three limited and one outsider question.
All three v1.5 modes had zero false answers in these runs. The separate
old-selector control on Lantern still produced a false answer on
`dev-09` and `held-04`. Hit seeding recovered four targets outside
the five ranked rows that literal traversal missed. Five full-mode answers
still abstained on supported questions. See [deferred research](graph-review-v1.5.md#deferred-research).

The rank-one cinder drum hit led through marble step to
`night reserve: a stack of tiles kept for the last round.` The terminal
was outside the ranked five. Both controls abstained. The three independent
`source` calls matched the original line 3 spans in `nicknames.md` [58,87),
`middle.md` [57,88) and `rules.md` [98,154), in that order.

## Authorization, compatibility and rollback

Use the selected review pair. The first two commands also exercise the
[read-only CLI](run-graph-v1.5.md#review-regressions) under separate
database identities. Use the interpreter from the optional Moto environment
for the final command.

```powershell
python -B check_readback_v15.py trail15
python -B check_hops.py hoprev15
python -B conform.py briarrev15 examples/briar conformance/briar.json
python -B conform.py micarev15 examples/mica conformance/mica.json
python -B compare_stores.py out/di14micarev15/receipt.json out/di14briarrev15/receipt.json
python -B moto_replay.py motorev15 --endpoint http://127.0.0.1:56147
```

- Trail returned `The spare pegs belong in the cloth pouch.` from a
  glossary context line. Answering where to put the yellow flag required
  `guide.md` lines 1 and 3. The limited and outsider roles abstained.
  Four source reads per role matched the expected rows or denials.
  The trail disk definition ranked directly and produced an empty path
  with no seed in all three answer modes. Search emitted no singleton path.
- The three-document test dropped the first, middle and last grant in
  separate sealed releases. Each exclusion withheld the answer. Restoring
  the original release returned its full path at generation 5 and the
  stale generation could not reopen.
- Briar and Mica each passed all 12 conformance checks, including competing
  promotion, corrupt source, missing vector, peer permissions and rollback
  to r1 generation 3. The comparison returned `ok`. We rechecked the seals
  and re-extracted all 17 Briar and 19 Mica rows from the staged originals.
- Moto passed all nine controls. All seven cited spans matched independent
  extraction from the synthetic pack. The newer PDF stayed latest while
  rollback reopened the first object version at generation 3. Invalid
  version, missing object and hash mismatch failed closed. Withheld
  evidence caused no object reads.

| Local project | Receipt SHA-256 |
| --- | --- |
| `briarrev15` | `0b3c7d974e2e644069b24fb65ee1910cd843c2ab5cc3f1159bec7e370b91bc71` |
| `micarev15` | `637cb6340ca1dd870c500818da3465e313c7ff13f584cbc3ce341acf6fdd461b` |
| `motorev15` | `4d19f150708798fbb0d5692043e59728a8dc29bc7e12b3385883cb9d46d1a553` |

The drivers stop Trail, the grant project and Moto. Use
`python -B starter.py PROJECT stop` for Lantern, Briar and Mica.

## Regression commands

Run the [host suite](../docs/acceptance.md#host-checks) and repeat it in
the optional [Moto environment](../docs/moto.md) using the current v1.5
tag. The inline flag below uses POSIX syntax. In PowerShell set it only
for the Moto test process or use a fresh shell. The post-integration checkout compiled 52 tracked modules. On the host,
153 tests passed with two opt-in skips. With Moto enabled all 155 passed. The focused suite also passed 44 tests
under Python optimization.
The container ingest suite passed 18 tests. The host and container smoke
each produced the same two-pass manifest SHA-256
`82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.

```sh
python -B -m unittest -v
python -B -m ingest --smoke
DI_MOTO_INTEGRATION=1 python -B -W error::ResourceWarning -m unittest -v
podman compose -p ingestreview15 run --rm --build -T ingest python -B -m ingest --smoke
podman compose -p ingestreview15 run --rm -T ingest python -B -m unittest -v
```

In a separate snapshot of the same tracked code, the legacy launcher
and Compose file used only a distinct project (`di_regreview15`) and
image (`localhost/di-retrieval:regreview15`) to preserve previous projects.
The [Mica regression](run-nlq-v1.3.md) retained 16/16 development answers
with graph and 2/11 held answers despite all 11 held supports being present.
All nine development and four held negatives abstained. The redirect CLI
answered with the sensor offset definition and abstained without graph.

```sh
python -B demo.py setup
python -B demo.py check
python -B demo.py eval-nlq
python -B demo.py nlq "What does indicator drift mean?"
python -B demo.py nlq "What does indicator drift mean?" --no-graph
```
