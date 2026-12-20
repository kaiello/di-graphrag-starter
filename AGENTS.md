# Working on this starter

Start with [GOAL.md](GOAL.md) and the [v1.4 runbook](specs/run-starter-v1.4.md).
Keep each pack and its truth separate. Build from the explicit source list in
`starter.py`. Verify both fresh projects with `conform.py` before running
`compare_stores.py` on receipts. Keep raw run outputs under ignored `out/`.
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
