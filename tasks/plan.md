# Self-serve terminal GraphRAG plan

The [v1.4 implementation](../specs/starter-v1.4.md) has a
[local replay](../README.md#quickstart). The remaining handoff is a
second team's unassisted run using the same images and its own project.
Keep the two databases, source inventories and evidence oracles separate.

1. **Contract and inputs.** DI defines the versioned manifest, mapping rules
   and validation examples. A delivery team supplies its own source inventory,
   access configuration, mappings and independent expected evidence.
2. **Pipeline image.** Expose separate ingest, embed and graph/load stages.
   Preserve stable Docling and Markdown locators, pin the E5 profile and
   generate a typed graph without a database dependency. Validate and load
   the resulting artifacts separately. Require idempotent replay, exact
   PostgreSQL and pgvector readback, atomic promotion and rollback.
3. **Query image.** Provide read-only terminal search and answers. Reauthorize
   and reopen each citation. Compare with graph expansion disabled, and
   distinguish insufficient support from operational failure.
4. **Conformance.** Run both images with Compose, local files and a clean
   database. Another team must pass the [handoff checks](../docs/acceptance.md) with its own
   configuration and without code changes. Record what the no-graph baseline
   could retrieve and answer.
5. **After local acceptance.** Evaluate the [AWS options](../docs/aws.md)
   only with separate approval. Keep real documents, shared hosting, deployment
   and frontend work outside the current change.

## Local v1.5 capability check

The [bounded graph extension](../specs/graph-v1.5.md) accepts 1.4 packs
and adds opt-in cross-document redirects, per-hop document exclusions
and expansion from ranked hits. Use [the evaluation](../specs/run-graph-v1.5.md)
on fresh stores. The [first internal result](../specs/graph-receipt-v1.5.md)
measures complete support and answers independently. Hold future independent
questions apart from development and preserve both original holdouts.

## Earlier baseline

The [v1.3 terminal path](../specs/nlq-v1.3.md) supports only the Mica fixtures.
Its 40 cases are regression data. Retain prior failures and use a fresh
question set before claiming broader answer coverage. See the
[recorded results](../specs/run-nlq-v1.3.md#measured-results).

## Historical v1 plan

The original model experiment below is complete. Its stopping rule applied
to that experiment.

Apply the [specification](../specs/retrieval-v1.md) in dependency order.
Use existing Docling text and original fixtures. The current CPU runtime and
synthetic test operator own the trust boundary.

1. Check the baseline and commit the specification and executable assertions.
2. Pin public artifacts, then build an isolated Compose database and Python
   worker image. Implement the migration, ingest, projection and sealing in
   transactions. Validate evidence before writing and on read-back.
3. Connect read-only lookup, graph traversal, ranking and source checks to the
   same snapshot. Exercise rollback and failures on a separate test database.
4. Run CLI and baseline smoke, record versions and review the staged changes.
5. Add optional local generation only downstream of retrieval. Record both
   real model calls and end the experiment.

Database admission and model setup are independent. Model artifacts never enter
the build context or Git. Missing dependencies or hash drift must stop setup.
A failed gate is a recorded outcome, never a reason to substitute a mock.
