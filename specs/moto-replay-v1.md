# Local versioned source rehearsal · v1

## Objective

Prove that a terminal answer can be withheld until each authorized
citation also matches a particular version of an object. Keep the
[portable v1.4 contract](starter-v1.4.md), the v1.4.2 runtime images and
the normal filesystem CLI unchanged. This first rehearsal uses only the
[frozen Briar pack](../examples/briar/manifest.json) and its independent
[answer key](../conformance/briar.json). It runs on a trusted operator host.

## Stages and acceptance criteria

1. **Local transport.** A separate Python 3.12 environment supplies
   Moto 5.2.7 and a standalone S3 server process. Require an explicit
   `http://127.0.0.1:PORT` with a nonprivileged port. Bind before
   access. An occupied port or nonlocal URL must fail before a request.
   Use only dummy credentials, no provider chain, proxies or redirects.
   Confirm project availability before Moto access and again at launch.
   Signal readiness only with the loopback socket held. On Windows verify
   sole listening ownership, including wildcard collisions. Terminate the
   owned child on success, failure or startup timeout. Allow immediate restart.
   Keep the primary failure if cleanup also fails.
2. **Versioned inventory.** Verify the original files against the
   checked-in manifest. Enable versioning in a fresh synthetic bucket.
   Set an explicit complete release order, r1 then r2 for this fixture.
   Upload both PDF revisions to one key and the Markdown to a second key.
   Verify all three pinned configuration hashes before writing any stage file.
   Capture distinct, non-null S3 VersionIds. Bind each release and file
   to its scope, document, revision, bucket, key, version and original
   SHA-256 in a host-only record. After r2 is latest, read the exact
   versions back and verify the response version and digest before
   exposing a complete staged pack to `starter.initialize`. Never supply
   the oracle, version map or S3 access to a worker.
3. **Evidence.** Use the real Docling, E5, pgvector and PostgreSQL path.
   Require a publication pin. Independently reopen every claimed row
   through the same fixed reader's `source` worker. Only after authorization
   fetch that exact version from Moto. Re-extract the original, compare
   the full row including revision, physical page, label, line, span,
   quote and evidence ID. Recheck every grant and generation before
   emitting anything. A withheld citation yields no answer or metadata.
   Operational and integrity failures are explicit and never fall back
   to a local file or the current object.
4. **Release sequence.** Ask “What does velvet hush mean?” on r1 at
   generation 1 while the newest version is r2. Require the redirect and
   definition on pages 1 and 2/B-1, three bells. Repeat after r2 promotion
   at generation 2 for five bells on page 3/B-2. Roll back to r1 at
   generation 3 and require the original VersionId, evidence IDs and
   exact locators. Old links stay stale. Also reopen a Markdown answer.
5. **Negative controls.** Withhold missing, denied and stale evidence
   before any object read. Check graph-disabled and unsupported questions.
   Reject a missing version, missing pin and genuine other-edition bytes
   under the wrong manifest digest, with the local copy intact. Exercise
   failure on any support, a changed locator and a grant or generation
   change during readback. Emit a success receipt only after all pass.
6. **Environment.** Separate Windows Podman engineering evidence from
   a fresh checkout with an independent native Linux engine and store.
   Record the observed versions, caches, running image IDs and limits.
   A source build alone does not establish exact-artifact replay.

## Implementation and verification

- `moto_local.py` owns the loopback transport and standalone server.
  `moto_evidence.py` stages a pack and verifies citations. The terminal
  entry point `moto_replay.py` calls the existing Python launcher. Keep optional
  pins in `requirements-moto.txt`. Use explicit checks that work under `python -O`.
- Host tests use `unittest` and synthetic data. Run the real CLI as the
  integration gate. Keep receipts in ignored `out/`. Record only a
  reviewed synthetic summary in the runbook. No permission override is
  exposed on the CLI. A successful local check confers no IAM assurance.

```sh
python -m pip install --only-binary=:all: -r requirements-moto.txt
python -B -m unittest -v
python -B -m ingest --smoke
python -B starter.py models
python -B starter.py images
python -B moto_replay.py briarmoto142 --endpoint http://127.0.0.1:56147
```

Use fresh project keys and reviewed images or a separate source-build
tag. No real cloud endpoints, credentials, production storage, remote
provisioning, new UI, model generation or changes to the default workflow.
