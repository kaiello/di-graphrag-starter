# AWS deployment options

[Start here](../README.md) · [Local operations](operations.md) · [Acceptance contract](../specs/starter-v1.4.md#local-acceptance-gate)

**Planning only.** The working deployment is a single Podman host. Neither
AWS option has been deployed or validated. Start with local conformance and
obtain separate approval for the account, region, costs, software distribution,
data handling and security design before any AWS pilot. Use synthetic data.

The optional [Moto rehearsal](moto.md) checks pinned source versions on
loopback. The host stages a filesystem pack and reopens authorized citations
against an in-memory server. No AWS identity, persistent bucket, remote
worker or managed database is involved.

## Smallest pilot on an existing approved host

For one trusted team, assess a dedicated private Linux amd64 EC2 host with
Podman and Compose. Use the [local procedure](operations.md) on the host.
Keep PostgreSQL, its Unix socket, the checkout, pack, model files and stage
directories together. Verify volume permissions, UID mapping, host security
policy and restart behavior. Use approved administrative access such as
Session Manager. No public listener is needed.

Use encrypted persistent storage, restrict operator access and test recovery
of the database alongside the matching files. An operator who controls
Podman or the host can read the whole pack and administer PostgreSQL. Keep
different trust boundaries on separate hosts. This option retains a single
point of failure and requires host patching, backups and capacity management.

## Private ECS and managed PostgreSQL

This option needs engineering work. The [launcher](../starter.py) executes
commands in sleeping containers. [Compose](../compose.starter.yaml) disables
networking and shares host directories and a peer-authenticated socket.
Moving those services to separate tasks breaks all three assumptions.

1. **Pin the release.** Import approved pipeline and query images into
   private ECR after provenance, license and vulnerability review. Record
   the source commit, verified image IDs, Linux amd64 platform, ECR manifest
   digests and task definition revisions. Pin task definitions by registry
   digest. Verify E5 weights and tokenizer separately against the
   [asset hashes](../retrieval/assets.py). If adapters change the images,
   issue a new tested release with its own receipt.
2. **Replace local execution.** Use private Fargate tasks without public
   IPs. Run ingest, then embed and graph, then load, verify and promote.
   Override the idle command to invoke the [pipeline](../portable/pipeline.py)
   per stage. Check the worker exit code and output digest before proceeding.
   Step Functions is optional. Size CPU, memory and scratch storage for
   re-extraction and re-embedding during load and promotion. Use a trusted
   job runner for [terminal queries](../portable/query.py). Keep questions
   and results out of task overrides and shared logs.
3. **Persist handoffs.** Add a staging adapter for versioned, encrypted S3
   objects. Record object version IDs and SHA-256 values per team, scope,
   release and run. Materialize the exact pack at `/pack`, verified assets
   at `/models` and matching stage files at `/work`. Publish a completion
   manifest only after validating every output. Query workers need original
   bytes to reopen citations. Retain prior versions for rollback. Never
   select the latest object by filename.
4. **Separate permissions.** Use an ECS execution role for image pulls and
   log delivery. Scope task roles to required S3 versions, KMS keys and
   secrets. Give offline stages no database access. Allow PostgreSQL
   ingress only from approved migration, load and query task groups. Provide
   private routes or endpoints for dependencies. Restrict interactive task
   access because the worker can read the pack.
5. **Replace peer authentication.** Validate the chosen RDS PostgreSQL
   engine and `vector` extension with 384-dimensional exact scoring.
   Use TLS with hostname and CA verification, rotated Secrets Manager
   credentials or supported IAM database authentication. Separate schema
   administration from loading and read-only lookup. Adapt the
   [migration](../portable/schema.sql) and [loader](../portable/load.py)
   for managed privileges, database naming and cluster-wide login names.
   Preserve checksum checks. The views evaluate `current_user`. Bind
   authenticated callers to authorized database identities server-side.
   Never accept a role from the question. Start with separate stores and
   task permissions per team and one scope per database.

## Release and recovery gates

- **DI** maintains the contract, images and conformance criteria. **ATOM**,
  if designated, distributes approved artifacts privately with integrity
  records. **The delivery team** owns its corpus, mappings, grants, deployment,
  monitoring, incident response and recovery.
- Inspect task exits, image and object versions, seal, active generation and
  database readback. Protect full receipts and source text. Alert on failed
  reopens, incomplete stages and rejected promotions. Repeat local acceptance
  on AWS, including cross-team denial and concurrent writers. Replace local
  mount and peer-auth probes with checks of actual IAM and database boundaries.
- Promote only a verified seal against the observed generation. To roll back,
  revalidate the prior pack, model and stages, then promote its seal against
  the current generation. Check the new generation, restored grants and exact
  citations, and reject stale links. For incompatible schema or image changes,
  rehearse a separate database restore with matching task revisions before
  switching traffic. Keep the previous deployment available until checks pass.
