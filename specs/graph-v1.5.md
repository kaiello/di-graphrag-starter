# v1.5 · Hit-seeded, evidence-backed glossary paths

Base `75ecab1e1c84d5a660bb7111128dd5d76f02968f`. Local text only. Keep the v1.4 input contract,
the existing E5 profile, the fixed reader roles and the CLI. Use fresh
images and projects. Never update a sealed store in place. The migration
checksum must fail closed on a mismatched schema. Prior receipts stay pinned.

## Contract

1. Require the same version on manifest, mapping and grants. Version 1.4
   keeps revision-local terms and direct redirects. Version 1.5 retains
   the declarative glossary and prose rules but keys glossary terms by
   scope, release and normalized ordered label. Labels are unique in that
   release. The same phrase in another release cannot complete a link.
   Two redirects followed by one definition may span three documents.
   Reject missing definitions, repeated keys, self-links, cycles and paths
   exceeding three claims. Preserve each row's original document and revision.
2. Keep the supported types and directions. A redirect points from term to
   term. A definition points from passage to term, traversed in reverse as
   the terminal step. Every claim has an exact SUPPORTED_BY evidence ID and
   corresponding HAS_PASSAGE. No inferred relations. A direct definition
   needs one support, a redirect needs two or three in order.
3. Retain list grants. A v1.5 role may alternatively supply an object with
   `classes` (the same allow list) and `exclude_documents` (unique document
   keys in that release). Exclusions override all classes, including the
   wildcard. Rebuild a new release to change a permit. No reader has table
   access or authority to choose an identity.
4. Rank exactly the permitted release at K=5. Seed by visible literal alias
   and independently by eligible ranked hits. Search keeps ranked hits
   separate from graph paths. Preserve the seed evidence ID, source of the
   seed, hit rank if any, actual typed steps and support IDs. Every hop
   comes from the grant-filtered claim view at one scope, release and
   generation. Bound recursive SQL by depth and visited nodes. No partial
   path can answer a definition question. Require a unique terminal answer
   supported by the question, never score alone. Require exact original
   source, digest, revision, normalized span and quote in a second pinned
   read transaction for all emitted supports. Suppress the entire answer on
   changed entitlement, stale generation or missing support.
5. Preserve the default v1.4 selector for v1.4 and legacy applications.
   Use conservative clause and inflection handling on v1.5. Return only
   verbatim supported text or abstain. No new relation families, generation,
   externally hosted services or UI.

## Frozen evaluation protocol

- A separate synthetic benchmark author creates Lantern and its source-line
  truth outside the image inputs. Commit the inventory and SHA-256 of all pack
  and split files before retrieval edits. Reject changed bytes, inventory,
  malformed locators, bad grants and normalized split overlaps. Never mount
  the oracle, place answer keys in the database or tune to held-out outcomes.
  This is a same-project agent-authored holdout, not an external blind study.
- Compare identical role, active pin, E5, exact lexical/vector ranking and K.
  Measure ranked-only, literal-alias expansion and combined hit expansion.
  Report target in top five, complete ranked support, complete retrieved
  support with added paths, exact ordered answer, false answers, partial
  grants and other negatives separately. Expansion adds a bounded side set,
  not more ranked slots. Count an incremental hit gain only when the exact
  gold path is present, the target is outside the five ranked hits and the
  literal baseline also missed it. Report exact-match activation separately
  from graph-off. A direct hit on an unrelated suffix is not a complete path.
- Require measured recall lift, no false answers and full negative abstention.
  Run dev before held. Keep the first held result even if a gate fails.
  Preserve v1.3 data, run its real control and report that regression
  separately. Rehearse both v1.4 example packs, a three-hop cross-document
  response, a withheld middle hop with both endpoints visible, missing
  first and final grants, stale pin and independent citation readback.
- Test through `starter.py` and fresh Podman projects against PostgreSQL and
  pgvector. Record observed results, failures and untested checks separately.

See [replay](run-graph-v1.5.md) and the [first engineering receipt](graph-receipt-v1.5.md).
