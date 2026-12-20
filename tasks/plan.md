# Terminal GraphRAG plan

Follow the [goal](../GOAL.md) and [v1.3 evidence contract](../specs/nlq-v1.3.md).
Keep the terminal as the primary entry point.

1. **Delivered** — Read eligible synthetic text, rank with PostgreSQL and
   local E5, follow authorized aliases, verify all supporting rows in a fresh
   snapshot and expose separate search and answer modes.
2. **Next** — Reduce false abstentions on independently written paraphrases.
   Preserve verbatim support, ambiguity checks and wrong-edition controls.
   Freeze the next selector before scoring a fresh, independent question set.
3. **Then** — Expand the synthetic evidence graph beyond the single glossary
   link. Include competing meanings, contradictory statements and multi-hop
   questions where the final passage is absent from the baseline top five.
   Measure graph contribution to both retrieval and answers.
4. **Deferred** — Real corpus admission, multi-scope hosting, production
   identity and deployment require separate work. No frontend initiative.

See the [verification checklist](todo.md) and [measured results](../specs/run-nlq-v1.3.md#measured-results).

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
