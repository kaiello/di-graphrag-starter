# Grounded terminal questions v1.3

This is the executable Mica baseline for the [terminal goal](../GOAL.md).
The [self-serve starter](starter-v1.4.md) is a proposed next milestone.
Use the [runbook](run-nlq-v1.3.md) for the initial and regression results.

## User contract

From the checkout run `python -B demo.py nlq "What does indicator drift mean?"`.
Accept free-form English text (1–512 characters), optional `--expect r1|r2`,
optional positive `--generation N` and `--no-graph`. The last switch disables
typed expansion for an otherwise identical retrieval baseline. Run the command
as the existing query worker login. Do not expose principal or SQL options.

A supported answer is one verbatim source line, its exact evidence ID and
all verified supporting rows including their edition, original revision, file,
page or Markdown line, span, quote and digest. Report the active scope, release,
generation and typed path. No completion or inferred paraphrase. No answer
for insufficient or conflicting support, partial graph access, failed pin,
revocation or changed source. Abstention has no citation or release details.
Invalid inputs and operational errors fail separately with a nonzero exit.

## Slices and executable acceptance

1. Red tests in `test_nlq.py` for extractive selection, ambiguity, missing
   evidence, invalid input, wrong edition, stale generation and altered reopen.
   Prove that a lexical or semantic neighbor alone cannot authorize a claim.
2. Query only the existing eligible and claim views. Pin one repeatable read.
   Fuse a bounded PostgreSQL lexical token search and the full-question E5
   exact vector ranking with reciprocal ranks. Seed typed traversal from
   authorized exact mentions. Follow at most four alias seeds over two edges
   each, requiring independent support for SEE_ALSO and DEFINES. The graph
   must supply the link between an alias and a definition. Derive answer
   candidates from real rows, never a table of questions or canned answers.
3. Use conservative content matching, a small English normalization vocabulary,
   and source structure. Prefer abstention to guessing. A fresh reader snapshot
   must reauthorize the whole support set at the same scoped release generation.
   Reopen each row using the source verifier from PR #2 and require equality.
4. Run `python -B demo.py eval-nlq` on a disposable database with real Docling,
   PostgreSQL, pgvector, local CPU E5 and actual reader logins. Compare graph
   and no-graph for independently keyed positives and negatives. Score candidate
   recall separately from exact answers, false answers, abstention and locator
   correctness. Include paraphrases, both releases, graph-dependent success,
   a procedure absent from r1, partial and denied readers, wrong pins and
   revocation. Freeze the implementation before reading independent held-out
   questions and report first-run misses without tuning to the holdout.
5. Run host tests, ingest smoke, rebuilt containers, the original PostgreSQL
   acceptance and the terminal entry point. Record results, commands and limits
   before opening a separate draft. Keep the existing UI unchanged.

## Separate search output after the first blind run

At frozen commit `4651fd2`, the target was retrieved for all 11 supported
held-out questions, but only two were answered. Keep this answer policy and
the first-run record intact. Make search independently usable even when a
question is too complex for extractive selection.

- Add `--passages` as a retrieval-only mode to the same terminal command.
  It never emits an answer or represents neighbors as supporting a claim.
  Return up to five ranked passages plus any verified alias paths, with the
  exact lane ranks and the source locators. Weak matches are possible.
- Reuse the same candidate selection, release checks and fresh readback.
  Suppress the whole set on a stale generation, revoked grant or mismatched
  row. Missing pins and denied searches return the same empty shape.
- Verify a held-out miss through the public CLI in both modes. Check the
  limited and denied roles and confirm no ranking or graph changes from
  the frozen run by repeating the complete benchmark.

## Acceptance and remaining work

Run both modes over the 25 development and 15 held-out cases. On the
development set require exact answers for the 16 positives with graph
and 13 without, all nine intended abstentions and no false answers. A
supported alias definition needs the redirect, definition, both IDs and
typed path. A step requiring its heading needs both permitted rows.
Check exact quotes, normalized spans, revision IDs, scope, edition and
generation. Reject reversed references. Run negative checks for withheld
or stale search results as well as withheld answers.

The held-out set measures coverage independently of the development gate.
Report its false answers, missed positives, complete support, retrieval and
abstentions even if the development checks pass. The initial selector
answered 2/11 supported held-out questions. Improving that result requires
fresh independent evaluation. The v1.3 slice does not meet the full goal.

## Maintenance regression criteria

- Skip candidates with no word tokens, including punctuation ending in a
  period. A malformed candidate must not hide a valid step.
- Match alias labels and questions as case-folded, ordered whole tokens.
  Punctuation separates tokens. Preserve the authored label for the existing
  graph lookup, which folds case and whitespace but retains punctuation.
  Reject partial or reversed phrases. Do not traverse colliding normalized
  spellings or more than four matching aliases. Keep the grant and release
  filters in PostgreSQL before matching.
- Deduplicate the existing non-filler keywords and normalized concepts.
  Prefer longer tokens, break ties alphabetically and take at most 32.
  Length is a heuristic. Short identifiers and late-alphabet ties can drop.
- Before scoring, require all 15 former holdout cases and reject any ordered
  token sequence already present in development. Report overlap by case
  number. Never drop cases to pass the check. Wording differences can still
  express the same intent. Label reruns as regression evidence.

## Limits

Use only the frozen fictional manual and workshop note. No hosted inference,
new model, general-purpose entailment claim, UI work or deployment. This card
measures a small extractive slice. Neither a successful quote nor application
abstention establishes compliance by a language model. The historical generation
failure remains in the [runbook](run-v1.md#test-record-for-implementation-a5c6786).
