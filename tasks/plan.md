# Retrieval v1 plan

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
