# Working on this starter

Start with [README.md](README.md), [GOAL.md](GOAL.md) and the
[handoff checklist](docs/acceptance.md). For source builds select a fresh
`DI_STARTER_TAG`. Preserve existing images, local projects and receipts.
Test the documented commands from the checkout root. Verify transfer
checksums separately from exact application IDs and platform.
Keep each pack and its truth separate. Build from the explicit source list in
`starter.py`. Verify both fresh projects with `conform.py` before running
`compare_stores.py` on receipts. Keep raw run outputs under ignored `out/`.
For v1.5 changes use [the matched evaluation](specs/run-graph-v1.5.md),
including both Lantern splits and the live three-document grant checks.
Keep the frozen questions unchanged and label repeat scores as regressions.
Use the [legacy runbook](specs/run-nlq-v1.3.md) for v1.3 regressions.
Keep the terminal workflow independent of the earlier web and model experiments.
Report retrieval and answer quality separately. After rebuilding the worker
and preparing the database, exercise both `python -B demo.py check` and
`python -B demo.py eval-nlq` plus the user-facing `demo.py nlq` examples.

Run from the repository root with the prerequisites in [README.md](README.md).
Use these commands with any development harness, including OpenCode.

```sh
python -B -m unittest -v
python -B -m ingest --smoke
podman compose run --rm --build -T ingest python -B -m ingest --smoke
podman compose run --rm -T ingest python -B -m unittest -v
```

Compare the two reported manifest digests. Use `python -B -m ingest` to inspect
the stable projection. Keep the frozen corpus synthetic. Review changes to
source bytes, hashes, page labels and the [contract](contracts/semantic/v0.1/README.md)
together. Keep run output, local environments and credentials out of commits.
