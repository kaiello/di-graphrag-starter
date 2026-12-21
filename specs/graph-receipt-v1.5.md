# Engineering receipt · v1.5 hit-seeded retrieval

Local Windows host, Python 3.12.7, Podman 5.7.1 Linux amd64 VM,
podman-compose 1.5.0. Existing engine, layer and E5 caches. New projects,
images and databases. PostgreSQL 16.12 and pgvector 0.8.1. No hosted
inference, UI, cloud service, archive distribution or live corpus.
See [replay commands](run-graph-v1.5.md) and the [specification](graph-v1.5.md).

## Freeze and first run

| Milestone | Local commit or SHA-256 |
| --- | --- |
| Reviewed main | `75ecab1e1c84d5a660bb7111128dd5d76f02968f` |
| Protocol | `8a2cf4c552ec188fbad5d38f6812160c1ee59cf1` |
| Ten frozen inputs | `c1f6593d2488d6312e2942bedb8db947b7ea4c48` |
| [Freeze file](../conformance/lantern/freeze.json) | `bba36dd81aa37b4bd882b971662989c046156f22bb80c6796b7bdb0b7079f1ee` |
| Tested implementation | `9886b0a4829f054dcd8253b8c9bee8aa4399fd5d` |
| Canonical 16-file build inventory | `e3a00bc10351a804651a8d87fe21e13ca00e4757e7862d1c81b114c22863e3d8` |

A separate agent authored the five fictional game files, expected ordered
source lines and questions before the retrieval changes. We checked the
frozen bytes, inventory and normalized split disjointness. Development ran
first. These are the first held results with no subsequent tuning. Both
authors were part of this project. Independent human evaluation and broad
paraphrase coverage remain open.

| Split and mode | Target available | Complete support | Ordered multi-hop path | Exact answer and support | Correct negative abstentions | False answers |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Dev, off | 2/6 | 2/6 | 0/4 | 2/6 | 4/4 | 0 |
| Dev, literal | 5/6 | 5/6 | 3/4 | 5/6 | 4/4 | 0 |
| Dev, full | 6/6 | 6/6 | 4/4 | 6/6 | 4/4 | 0 |
| Held, off | 8/21 | 7/21 | 0/14 | 4/21 | 9/9 | 0 |
| Held, literal | 17/21 | 16/21 | 9/14 | 13/21 | 9/9 | 0 |
| Held, full | 21/21 | 21/21 | 14/14 | 16/21 | 9/9 | 0 |

All three modes had identical eligible ranked rows at K=5. The off column
uses those rows alone. Literal adds complete paths from exact normalized
redirect labels. Full also seeds from ranked hits. Paths add candidates
outside the five. Complete support does not imply a selected answer.
Full recovered 13 held multi-hop paths whose terminal passage was outside
the five. Four of those terminals also eluded literal traversal
(`held-06`, `07`, `10`, `14`). Hit seeding added three exact answers over
literal. It recovered support without an answer on `held-10`. The development
example [cinder drums](run-graph-v1.5.md#fresh-project) also needed a hit seed.

Full abstained on five supported held questions. They involve irregular
pluralization (`09`), a reworded subject (`10`), a value question (`17`),
an indirect description (`20`) and a recipient (`21`). Negative cases were
reader/limited/outsider 2/1/1 dev and 5/3/1 held. Each mode withheld all
of them, including when both endpoints were available but the middle was
withheld. These results do not establish zero error outside these cases.

The additional v1.4 **selector-only control** reused the same hits and
only literal two-row paths within one revision. It produced one exact
dev answer and three exact held answers. It incorrectly accepted a redirect
alone for `dev-09` (limited) and `held-04` (reader). This control cannot
represent a v1.4 stack running a v1.5 mapping. It is separate from the three
v1.5 safety results and the actual Mica regression below.

## Image and database evidence

| Image under localhost | Linux amd64 configuration ID | Local manifest digest |
| --- | --- | --- |
| di-pipeline:1.5.0 | `96e27d189f742f3cc7397100f4701dbc3610131d90dd4c5fbecccc939c9d0d7b` | `sha256:0ee549435167ff5e10205eafd22ef834febe94e4e8e137f4986d7eb1510e4a70` |
| di-query:1.5.0 | `c6347426d7064aba04a31f60325a31262c6277c5dae55ff320ee39a13a2b6ef6` | `sha256:1e8520a562dda5f01622299b10d1d36c259cb7d0034fec333f148ac8c80a5362` |

These identify a local build. No registry push or cross-engine identity
test was performed for this pair. The PostgreSQL input remains pinned
in [Compose](../compose.starter.yaml).

- `lantern15` r1 generation 1 seal
  `66544237d726adabf1070d98da95b9cf9c618c3f1aa0be1c78d5e11a3ca2a1ba`.
  Independent read-only SQL compared all 85 rows and E5 pairs, 85 HAS_PASSAGE,
  31 SEE_ALSO, 44 DEFINES, 75 SUPPORTED_BY and the exact 85/72/0 permits
  for reader/limited/outsider against source projection. Confirmed the
  forward index exists. No throughput or speedup claim. Reopened all three
  cinder drum citations via `source` and re-extracted the originals.
- `hopcheck15` passed. Removing each of the first, middle and last grants
  in separate releases suppressed the answer and the missing row, including
  for an inflected query. Authorized readers retained access. Rollback restored
  the full chain with the original seal
  `18a035f50b64059301f33954ec5b1d6e6fe946e3e2f58aa24c2b44c2c5804ef2`
  at generation 5. The old pin stayed stale.
- Briar run `f09b1c11-13a3-4a89-ad15-212a7cb805b7`, receipt SHA-256
  `4ffe8de74e2014085308f728be78c23ea55190f746a3839e7d508e412a9aa443`.
  Mica run `23564e76-4dce-4230-a9d5-e480bccaf830`, receipt SHA-256
  `09854a74e23da5b857706b65d2f565dd4aac93c55b56b5c89f0a9e76d500b204`.
  Both passed both editions, fault checks, competing promotion, revoked
  access, citation reopen and rollback to r1 generation 3. Comparison
  returned `ok` for 17 and 19 rows respectively. Compared to the local
  v1.4.2 receipts all rows, edges, permits, model pairs and cases were
  identical. Full readbacks differed only in schema provenance. New seals
  reflect that change. All four projects were stopped and retained locally.

## Other checks

- Compiled all 50 tracked Python files. Base `python -B -m unittest -v`
  passed 142 with two opt-in skips. With the existing Moto environment,
  `DI_MOTO_INTEGRATION=1` and resource warnings as errors, all 144 passed.
  Twenty focused tests passed with optimization. Both host and container
  `python -B -m ingest --smoke` returned
  `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
  The separate ingest-only image passed all 18 tests it includes.
- In an isolated snapshot with only the local image tag and project name
  adjusted to preserve earlier projects, ran `python -B demo.py setup`,
  `check`, `eval-nlq` and `nlq "What does indicator drift mean?"` with
  and without graph. The real v1.3 application returned the sensor offset
  definition with graph and abstained without. Database checks passed.
  At K=5, off to on, development complete support and exact answers rose
  from 13/16 to 16/16. The unchanged historical holdout went from 9/11 to
  11/11 complete support and stayed at 2/11 exact. Both modes abstained
  on all 9 dev and 4 held negatives with zero false answers. This is a
  regression run. The historical [first results](run-nlq-v1.3.md#measured-results)
  still stand.
