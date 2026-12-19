# Working on this starter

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
