# Local conformance receipt · v1.4

[Implementation](https://github.com/kaiello/di-graphrag-starter/commit/d80a1acc9f88053fd4eeafbccb59d69522bed7c2) · [Contract](starter-v1.4.md) · [Operator instructions](run-starter-v1.4.md)

One operator ran two fresh projects on the same Windows machine using the
same final Linux amd64 image pair. Each started with an empty work directory,
no sealed releases, a null active release and generation 0. Each read only
its own synthetic sources, mapping and grants. The host held the separate
answer keys outside the build and workers. Post-run comparison read only
the two receipts for the isolation check. No live data, remote inference,
UI or cloud was involved.

## Replay

```sh
python -B starter.py build
python -B conform.py briarpatch examples/briar conformance/briar.json
python -B conform.py micapatch examples/mica conformance/mica.json
python -B compare_stores.py out/di14micapatch/receipt.json out/di14briarpatch/receipt.json
```

These project names must be unused. Both local application images were
rebuilt once for the pair using cached dependency layers and verified E5 files.
The identifiers below are Podman image IDs and local manifest digests.
No application image was pushed to a registry.

The [previous receipt](https://github.com/kaiello/di-graphrag-starter/blob/9042162420fc16db85b480e4a695d4b9a9baa08a/specs/starter-receipt-v1.4.md)
remains available. Only the parser and pipeline changed in the 16-file
build context. Both fresh projects matched their own prior readbacks,
seals and ranked results exactly. The source inventories, mappings, grants
and independent truth were unchanged.

| Image | ID | Digest |
| --- | --- | --- |
| db | `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341` | `sha256:33198da2828a14c30348d2ccb4750833d5ed9a44c88d840a0e523d7417120337` |
| pipeline | `c434c915028160b6b8830dad3f869541865061ab6753b95d37d28396b2110b97` | `sha256:14ccdf002ed0ee04b9c977522fd7c6b3e89da7f56174ac81785274803a1346f3` |
| query | `0804393d5c55b187ac7bf7088cbe2057c46cd53de42dffb2d2024dc694fe011a` | `sha256:693a2d1479da29520d02133b02cac0c5f5d95e13ed51e2714ba52a2579905dcd` |

## Verified outcomes

For each release of each pack, both answer targets were retrieved, both
complete support sets matched the oracle and both exact answers were
correct. The unsupported, partial-grant and denied cases all abstained.
That gives 8/8 supported responses, 12/12 expected abstentions and zero
false answers over four release checks. The four additional graph-off
alias checks abstained. The rank column gives redirect, definition and
non-glossary hit positions in their respective fused top five.
All targets already ranked within five. Graph expansion supplied the verified relationship needed to answer an alias.

| Project | Release | Rows | Evidence/model pairs | Typed edges | Grants | Ranks |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| briarpatch | r1 | 7 | 7 | 11 | 10 | 1, 3, 1 |
| briarpatch | r2 | 10 | 10 | 14 | 11 | 1, 3, 1 |
| micapatch | r1 | 8 | 8 | 12 | 12 | 1, 2, 1 |
| micapatch | r2 | 11 | 11 | 15 | 12 | 1, 2, 1 |

Briar's `velvet hush` reference points to `curtain signal`. The answer
changes from three to five soft bells and the definition moves. The
standalone procedure is “Wrap the brass mask in linen after rehearsal.”
The question “Who rings the bells?” abstained. These are repeatable
source checks with a small authored key. There was no blind quality trial
or uncoached delivery team. No performance inference follows from counts.

Both projects verified the following.

- The service mount sets and image IDs matched. Database readback equalled
  the pack projection, including exact IDs, typed endpoints, support
  associations, grants and every float32 vector. The two stores shared
  no corpus IDs, source names, raw digests, typed edges, term identities
  or evidence/model pairs. The E5 model itself was shared.
- Replaying all stages at r1 kept the seal, counts and generation 1.
  Corrupt bytes blocked ingest, load and source reopening. A missing
  vector failed even with a recomputed envelope digest. Both failures
  left r1 active and r2 unsealed. Loading r2 did not publish it.
- Two concurrent r2 promotions using generation 1 produced one winner.
  Stale load and promotion failed. r2 became generation 2. Rollback
  restored the r1 answers, grants and locators at generation 3.
  The original r1 generation and the superseded r2 were withheld.
- At r2 the partial login saw only the redirect. Neither partial nor
  denied access could reopen its target. The non-glossary grant returned
  after rollback. The three worker identities could not authenticate as
  postgres, switch to that role, query raw items or update the pointer.

## Stored locators

Each row was compared to the independently specified file, physical page,
printed label, line, half-open offsets and literal quote. See the
[Briar](../conformance/briar.json) and [Mica](../conformance/mica.json)
keys. Repeated Markdown evidence has the same ID across releases.

| Project | Release | File | Page / label | Line | Span | Evidence ID |
| --- | --- | --- | --- | ---: | --- | --- |
| briarpatch | r1 | `briar-r1.pdf` | 1 / unnumbered | 2 | `[21, 53)` | `evidence:ff67c498f16e92cba3b737a87a0aeac83f5037c774ce7eb2634af163c2764572` |
| briarpatch | r1 | `briar-r1.pdf` | 2 / B-1 | 2 | `[12, 61)` | `evidence:cf0fab35fcb90261feea6f203f5b9753ffbff0ad12aa00f08eaa3dbd9c34c0f9` |
| briarpatch | r1 | `prop-care.md` | Markdown | 3 | `[13, 58)` | `evidence:13dddebd9de921ad655e463991ed15d002054c3ac08398971b62ebebbf1eee31` |
| briarpatch | r2 | `briar-r2.pdf` | 1 / unnumbered | 2 | `[21, 53)` | `evidence:ae57113c5fd0b2bcdf42d27c5c2bef8e17040967f66d385251bed391bac03d3b` |
| briarpatch | r2 | `briar-r2.pdf` | 3 / B-2 | 2 | `[12, 60)` | `evidence:24ea35debd75db0f74eebde6591b845f52dee591a1e4acf9a31626426b7daee5` |
| briarpatch | r2 | `prop-care.md` | Markdown | 3 | `[13, 58)` | `evidence:13dddebd9de921ad655e463991ed15d002054c3ac08398971b62ebebbf1eee31` |
| micapatch | r1 | `mica-r1.pdf` | 1 / unnumbered | 2 | `[30, 65)` | `evidence:cde9262ccf93200a7fe91e349f31979ba757cf3cc04f6f6e64c53eee34a87879` |
| micapatch | r1 | `mica-r1.pdf` | 2 / A-1 | 2 | `[9, 70)` | `evidence:b58594e22c6baf359cbbea561589b98ec5455928fb006deac3f5ee45c496ec34` |
| micapatch | r1 | `notes.md` | Markdown | 3 | `[25, 89)` | `evidence:5fd1b78f202b046104810587753ea4ed3f8cf53a4d72e5e11fbd99c9addc5f12` |
| micapatch | r2 | `mica-r2.pdf` | 1 / unnumbered | 2 | `[30, 65)` | `evidence:d8c65a7a860b6bc562fbcc0196744604642a699713b62b559c8ac33f76335c6d` |
| micapatch | r2 | `mica-r2.pdf` | 3 / A-2 | 2 | `[9, 70)` | `evidence:ba70b3ca0efc1ebc6b9091b83f30bcac4791b2b3a6a4e66dc0587e72c5023c0d` |
| micapatch | r2 | `notes.md` | Markdown | 3 | `[25, 89)` | `evidence:5fd1b78f202b046104810587753ea4ed3f8cf53a4d72e5e11fbd99c9addc5f12` |

## Provenance

SHA-256 values below pin the contract files and the canonical build-input
hash map. The E5 profile includes tokenizer and model digests. The full
local receipts contain run-specific metadata. The per-release seal hashes
the canonical stored readback, including provenance, complete source rows,
edges, grants, pairs and the digest of stored vectors.

| Input | SHA-256 |
| --- | --- |
| `specs/starter-v1.4.md` | `40300d122c84566959de8dcead402d71410077d8e066cb2f1877d9389c2b47df` |
| `contracts/semantic/v0.1/README.md` | `91a96360a70004fcb643656fe2c28b2ac523a63416040cbcfe2ca5d693e8c9a2` |
| `portable/schema.sql` | `961573a85567a76cd0f9b7f494252c73ec0a4f833959aa07344e17e7c8ad6db8` |
| `compose.starter.yaml` | `c39ac772044d3b58fedc64daa6d728187aef56f800b9cc6fb036ab41a69a0e34` |
| `conform.py` | `f7e2704f572ba389038e15c088936e2aa1a1eb880163a449d14b0bfae4aad3e3` |
| `starter.py` | `d80b6a2e9546a4424b8e2a490952e25ca6c55fb5cdd1b1fc57abe0a1b588cff1` |
| `Build context` | `2d638311f21d84ce0291b0b4799df1d8087862241c90e48128fbb000bdfa7ef2` |
| `E5 profile` | `094bee1494dfe6f82203560b45822e8aecad450dcb50f7112fc4382ddfd3d590` |

### briarpatch

Run `82fe88cf-0e71-434a-9317-1ca9ab2266ef`.

| Input or readback | SHA-256 |
| --- | --- |
| grants | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` |
| manifest | `170fee8f92e022cf4864879eeae4b950d4fc9959057d74b804b0ed4b43afecbb` |
| mapping | `2d1553c2ba88183b757926f3a1f201adea8a37c4a4f9536e50bafb3ea4571b33` |
| Independent truth | `499c9855942f2a88862ed1dca4c876198dac818d8e079a6cbfbe21224379da6d` |
| r1 seal | `f76d9a28d872554dd8b300fdd6faabceeb6df3606765af209d831a8e4f68015e` |
| r2 seal | `6d88449ee6ad93ef3206501665867258d74a3a8e9e89405d1bed7bfb9eb65d06` |
| Local receipt | `41ad7d0650d2cfa82a99925bca53cc7d33e734e6e1899446e44e79ba12a5cd20` |

### micapatch

Run `0fc060eb-bf20-4f81-a1d6-5cb2167ba5d4`.

| Input or readback | SHA-256 |
| --- | --- |
| grants | `f99dcf42acac1a68265b0762186cce0052845b92681fc3e59847c14e1fe5dc5e` |
| manifest | `c8b1432495695749a3ac0995cbe32e3aab8b74fafc08fa79e0e7b31cfdb58f80` |
| mapping | `66bff050f7556c0bb0da61aa61dffde5dac1533ce8036a8827502d2905d36897` |
| Independent truth | `dd139d52077df20f60a61edc9cb53c8ca6499112515b504d46e6097cf09e6ee1` |
| r1 seal | `d367347d0e43d8396e8a2b433af733c6d5c3c9e6beb70ab28a9a14d60dcf2282` |
| r2 seal | `690d965a3d03a61206e4ce7c57341e40c5074a3318d0aa89ff6134798a13814c` |
| Local receipt | `35d83f1af54ce459863ca2c77811d28dcde24369b4a5fceb3eb0320121dc3123` |

## Parser and filesystem regression checks

Seven focused host tests cover prose and exact printed labels, definition
colons, invalid redirects, cycles, nested output creation and unsafe paths.
The host page tests supply line cells directly. The Windows filesystem
test exercised an actual directory junction.

An additional disposable project used a native two-page PDF generated
locally with ReportLab 4.4.9. Both pages started with prose beginning
with “Page”. The real CLI returned “gear ratio: set to 2:1 at 12:30.”
for “What does drive setting mean?” and abstained without the graph.
The redirect reopened on unnumbered physical page 1, line 2, span
`[25, 55)`. The definition reopened on physical page 2, printed N-1,
line 2, span `[37, 69)`. This separate diagnostic is excluded from the
two-pack counts. The disposable PDF is outside the repository history.

## Regression checks

```sh
python -B -m unittest -v
python -B -m ingest --smoke
podman compose run --rm --build -T ingest python -B -m ingest --smoke
podman compose run --rm -T ingest python -B -m unittest -v
python -B demo.py setup --reuse
python -B demo.py check
python -B demo.py eval-nlq
python -B demo.py nlq "What does indicator drift mean?"
python -B demo.py nlq "What does indicator drift mean?" --no-graph
```

The host passed 64 tests and the legacy ingest image passed 18. Both
ingest smokes returned `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
The legacy database sequence and CLI passed. v1.3 regression results
were unchanged. With graph enabled, 16/16 development answers and 2/11
formerly held-out answers were exact. The graph completed support for
11/11 formerly held-out positives, up from 9/11 without graph. All four
negatives abstained. These were regressions on known questions. Hosted
CI runs host tests and the original ingest smoke only. The historical
model compliance gate was not repeated.
