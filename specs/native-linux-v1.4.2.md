# Native Linux v1.4.2 acceptance gate

Use Git revision `75ecab1e1c84d5a660bb7111128dd5d76f02968f`. The [core receipt](starter-receipt-v1.4.2.md)
and [Moto receipt](moto-receipt-v1.4.2.md) establish the Windows baseline.
Preserve both. No release, image input, registry or hosted runner changes.

## Entry conditions

Use two fresh Fedora x86-64 guests on an approved hypervisor. Each
must boot its own kernel and have its own ext4 virtual disk, enforcing SELinux,
no shared host directories, and native Linux amd64 tools. Use local ext4
working storage, rootless Podman, podman-compose 1.5.0, Python 3.12 and
`umask 077`. Run the inventory below after preparing the checkout and provider
on each guest. Record the results privately. Require empty, independent
stores and fresh project keys. Do not prune another store.
A shared VM, remote Windows connection or /mnt/c checkout fails this gate.
Require `getenforce` to return `Enforcing` on both guests. For fresh media
follow [Fedora verification](https://fedoraproject.org/security/) with the
trusted release signing key. Authenticate the signed checksum and compare
the ISO before installation. Record the release, hash and key fingerprint.
Transfer the archives and checksums privately between machines, with no shared
mounts. Keep guest disks and archives private.

```sh
set -eu
umask 077
cd "$HOME/repo"
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
git rev-parse HEAD
git status --short
uname -sm
findmnt -T . -no FSTYPE
id -u
podman version
podman compose version
podman info --format json
podman images -aq
podman ps -aq
podman volume ls -q
test "$(getenforce)" = Enforcing
```

## Acceptance sequence

1. **Source host.** Start with no model cache, base image or dependency layers.
   Record cache and network state. Install the [base requirements](../requirements.txt)
   into a fresh virtual environment. Compile and run the [host suite](../docs/acceptance.md#host-checks).
   Repeat in a separate [Moto environment](../docs/moto.md#independent-native-linux-check)
   with `DI_MOTO_INTEGRATION=1`. Require at least 109 passes in each lane,
   both loopback and wildcard collisions refused before HTTP, and same-port restart.
   Build once under a fresh tag. Run `python -B conform.py linuxbriar examples/briar conformance/briar.json`.
2. **Private transfer.** Follow the [OCI procedure](../docs/images.md) with a
   distinct release record for the fresh build. Substitute its verified tags
   and IDs in the sender and receiver checks. Keep archives on approved private
   storage. Record both archive hashes independently. Never upload to a workflow
   or registry. Compare full configuration IDs and linux/amd64, preserving both
   manifest digests even if packaging changes. Only a match to the historical
   pair additionally proves replay of those specific images.
3. **Receiver.** Verify both hashes before loading either image. Verify the imported
   pair and tags, prepare pinned PostgreSQL and E5 separately. Do not build here.
   Run `python -B conform.py linuxmica examples/mica conformance/mica.json`.
   Securely bring the sender receipt outside both packs. Run
   `python -B compare_stores.py "$HOME/briar.json" out/di14linuxmica/receipt.json`
   and require `ok`. Inspect worker mounts and labels as in
   [Linux file access](../docs/operations.md#linux-file-access).
4. Run `python -B moto_replay.py linuxmoto --endpoint http://127.0.0.1:56147`
   in the receiver Moto environment. Verify seven exact supports, no unauthorized
   object reads and r1 generation 3 with the original VersionId. Record
   `sha256sum out/di14linuxmoto/moto-receipt.json`, both conformance checksums,
   platform, image and archive identities, exceptions and sign-off separately.
   Retain only redacted results in source. Stop the two conformance projects.

## Preflight record

- Remote main and both worktree baselines were checked against the pinned revision.
  [PR 5](https://github.com/kaiello/di-graphrag-starter/pull/5) and
  [PR 6](https://github.com/kaiello/di-graphrag-starter/pull/6) already include
  the staged bind labels, PDF correction, listener ownership, lifecycle,
  collision preflight, ordered staging and provider checks. No reapplication.
- A clean Windows checkout compiled 44 tracked Python files. Ran
  `python -B -m unittest -v` with 122 passes and two optional skips.
  Repeated in the existing Moto environment with `DI_MOTO_INTEGRATION=1`
  and `-W error::ResourceWarning` for 124 passes, including wildcard and
  loopback refusal and same-port restart. The two-pass host ingest smoke
  yielded `82301b9b6cf98f22a3780e9bcc6ebb09b6a46e3482ff9027a6c0b3a7cf22071d`.
  The unchanged canonical 16-file context digest is
  `479592fac59ab3eb4126cdd6babfe2833f5e3c8b85ef2d59cbb43392ee55ddfb`.
- Initial Windows inventory reported an active hypervisor and Host Compute Service. No Hyper-V
  management service or executable, management namespace, PowerShell module,
  VirtualBox, VMware Workstation, QEMU or Multipass was initially available. Only the
  Podman WSL machine was present. Both connections use the same VM. The
  Windows-selected Podman engine reports rootless false and SELinux disabled.
- The separate managed Linux x86-64 workspace has ext4 storage and runs as UID 1000
  in a container. No KVM device, QEMU, libvirt, engine sockets, Podman, Docker,
  Compose, UID mapping helpers or SELinux enforcement interface were available.
- Downloaded [Fedora Server 45-1.4 network installation media](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Server/x86_64/iso/)
  to ignored, local storage. The ISO, public key and checksum are outside Git.
  The published [Fedora 45 key](https://fedoraproject.org/security/) matched
  GPG's valid signature fingerprint
  `4F50A6114CD5C6976A7F1179655A4B02F577861E` on
  `Fedora-Server-45-1.4-x86_64-CHECKSUM` (SHA-256
  `7b118ff71cc1e67880492a00e645441bced1535b7f24ec0e41123a731eea7dac`).
  The 1,272,281,088-byte `Fedora-Server-netinst-x86_64-45-1.4.iso`
  matched both the signed checksum and release listing. Independent host
  rehash confirmed SHA-256
  `a1e916f139a05955b943cf183b020780cca9c399b02b8f5ec4354c9e5c1dff1a`.
  Network installation still requires guest access to Fedora packages.

## Fedora engineering receipt

**Cold source and cross-engine gates passed.** All code ran from the
immutable baseline above, tree `998a0810734b6600b912388c7488bc611f65c652`.
The unchanged 16-file context digest on guest A matched Windows. No in-place upgrade,
public image transfer, registry upload, real data or cloud account. See the
[receiver results](#receiver-guest-b) for proof of exact image reuse.

### Guests

- Two private QEMU 11.2.0 VMs ran concurrently on one Windows computer
  using WHPX hardware acceleration, four virtual CPUs and 6656 MiB each.
  Extracted the [QEMU-linked Windows package](https://qemu.weilnetz.de/w64/)
  locally and verified `qemu-w64-setup-20261218.exe` against the published
  [SHA-512](https://qemu.weilnetz.de/w64/qemu-w64-setup-20261218.sha512).
  This was a distributor checksum check. No Windows system package, boot setting
  or host firmware changed. Initial legacy BIOS and TCG probes did not boot
  this disk. Used bundled x86-64 EDK II guest firmware and separate writable
  variables. The missing variable template matched across upstream QEMU
  v11.0.0 and v10.2.0, compressed SHA-256
  `83470f393b9a200838b2292a65ca5708a109005d65a6422f3fa23cb21c8179b9`.
- Used the official [Fedora Cloud Base Generic 45-1.4 x86-64 QCOW2](https://dl.fedoraproject.org/pub/fedora/linux/releases/45/Cloud/x86_64/images/)
  for automated local boots. The separate Server ISO remained unused.
  Verified `Fedora-Cloud-45-1.4-x86_64-CHECKSUM` with the same release
  fingerprint above. The 606,732,288-byte disk matched both the signed
  SHA-256 and Fedora's release listing
  `50bdc5e70f6a24f540932d15411c1c6ae9fcfa40fb990d876d83c5cc823b2ad0`.
  Made independent writable copies from the unbooted base, with distinct
  NoCloud instance IDs and SSH keys. Only loopback SSH was forwarded.
  The setup checks refused an initial wrong device name and a diagnostic
  column typo before formatting. Corrected the guest preparation and booted
  fresh copies. No existing filesystem was reformatted.
- Both booted `7.2.11-300.fc45.x86_64` with distinct kernel boot IDs.
  Both reported `Enforcing`, UID 1001, `umask 0077`, subordinate UID/GID
  ranges of 65,536, and rootless Podman 6.1.3 with SELinux enabled.
  Each used a dedicated 40 GiB ext4 virtual disk for its operator home,
  checkout, virtual environments and overlay store. The OS root is Btrfs.
  Kernel mount inventory contained no Windows, 9p, virtiofs or shared
  network mounts. Both engines began with zero images, containers and
  volumes. No E5 cache was present. This is a cold online build on a fresh
  guest OS. The distribution included Podman. An offline install remains
  untested.
- Installed Git and Python 3.12.16 inside each guest from signed Fedora
  packages. Both fetched only the reviewed Git commit. Installed
  podman-compose 1.5.0 in a separate venv, pinned the provider and prepared
  separate base and Moto environments. Both guests compiled all 44 Python
  files, passed 122 tests with two opt-in skips, then passed 124/124 with
  Moto, including both occupied-port checks and same-port restart. Four
  two-pass ingest smokes matched the digest above.

### Reproduce the Linux checks

Start from an empty operator home on each guest, on the ext4 disk. Run the
system package installation as a guest administrator, then all Podman and
application commands as the nonroot user. The blocks below explicitly set
up each new SSH shell. Run the inventory before building or importing.

```sh
sudo dnf -y --setopt=install_weak_deps=False install git-core python3.12
```

```sh
set -eu
umask 077
cd "$HOME"
unset DI_MOTO_INTEGRATION
git init -q repo
cd repo
git fetch --depth 1 https://github.com/kaiello/di-graphrag-starter.git 75ecab1e1c84d5a660bb7111128dd5d76f02968f
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD^{tree})" = 998a0810734b6600b912388c7488bc611f65c652
test "$(getenforce)" = Enforcing
test "$(findmnt -T . -no FSTYPE)" = ext4
test "$(podman info --format '{{.Host.Security.Rootless}} {{.Host.Security.SELinuxEnabled}}')" = 'true true'
test "$(findmnt -T "$(podman info --format '{{.Store.GraphRoot}}')" -no FSTYPE)" = ext4
podman unshare cat /proc/self/uid_map
images=$(podman images -aq)
containers=$(podman ps -aq)
volumes=$(podman volume ls -q)
test -z "$images$containers$volumes"
test ! -d .models
python3.12 -m venv "$HOME/compose"
"$HOME/compose/bin/python" -m pip install --only-binary=:all: podman-compose==1.5.0
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
podman compose version
for lane in base moto; do
  py="$HOME/$lane/bin/python"
  req=requirements.txt
  if [ "$lane" = moto ]; then req=requirements-moto.txt; fi
  python3.12 -m venv "$HOME/$lane"
  "$py" -m pip install -q --disable-pip-version-check --only-binary=:all: -r "$req"
  "$py" -m pip check
  "$py" -B -m py_compile $(git ls-files '*.py')
  if [ "$lane" = moto ]; then
    DI_MOTO_INTEGRATION=1 "$py" -B -W error::ResourceWarning -m unittest -v
  else
    "$py" -B -W error::ResourceWarning -m unittest -v
  fi
  "$py" -B -m ingest --smoke
done
```

### Source guest A

```sh
set -eu
umask 077
cd "$HOME/repo"
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
export DI_STARTER_TAG=cold142
python3.12 -B starter.py build
python3.12 -B starter.py images > "$HOME/sender.json"
cat "$HOME/sender.json"
podman pull --policy=missing docker.io/pgvector/pgvector@sha256:16e62164a405447dca191079a924ee5b8a9dbf04fe53128701ffbea857b37782
for role in pipeline query; do
  tag="localhost/di-$role:transfer142"
  podman tag "localhost/di-$role:cold142" "$tag"
  podman save --format oci-archive -o "$HOME/$role.tar" "$tag"
  chmod 600 "$HOME/$role.tar"
done
(cd "$HOME" && sha256sum pipeline.tar query.tar sender.json > trusted.sha256)
cat "$HOME/trusted.sha256"
"$HOME/base/bin/python" -B conform.py linuxbriar examples/briar conformance/briar.json
cp out/di14linuxbriar/receipt.json "$HOME/briar.json"
sha256sum "$HOME/briar.json" "$HOME/trusted.sha256"
"$HOME/base/bin/python" -B conform.py linuxmica examples/mica conformance/mica.json
"$HOME/base/bin/python" -B compare_stores.py out/di14linuxbriar/receipt.json out/di14linuxmica/receipt.json
"$HOME/moto/bin/python" -B moto_replay.py linuxmoto --endpoint http://127.0.0.1:56147
sha256sum out/di14linux*/receipt.json out/di14linuxmoto/moto-receipt.json
```

Both application images have platform `linux/amd64`. The separate pinned
database configuration ID was `4c0c0efbd40e8ff42363074292654a7831cac506fc01a1c89627f1b1040ba341`.
In a separate inspection beyond these shell commands, verified the two
archive indexes, transfer tags, config digests, platforms
and all 12 layers per image inside A. Each config ID matches its local build.
These are fresh IDs and differ from the historical Windows image pair.

| Artifact | Pipeline | Query |
| --- | --- | --- |
| Configuration ID | `a91212bb2cbe56dac39935baaac32ce6f660b5284c42348b4f50fc79e46efe15` | `06a0346f06ec538d676c90b5f18f784f98c7f3514bb76809607995c559b315f2` |
| Local manifest SHA-256 | `e27bf7e63a4df2670cb781eefa39c88f032b1439e1adff90825a220028b6282b` | `5860d70bf412e012178b8b8bb46abfd30f7ea0820f676f3ed84c363a1117e254` |
| OCI manifest SHA-256 | `4a02d64e04b1ab4dca686439b1ed9a9c613fdb3024b070229756e7644d2ffb9a` | `fb8d29c2d447cd6910da4cf3e7d1ee6975d8e142e6bfce7965e8e80f1464b74e` |
| Archive SHA-256 | `3f685b0f95a29a7afb34bf0e21e19fd8dc9aa7f042e541a4c84717fbb70ae695` | `8b0cef30e2698433f43d6d5931897c7e731779cf392390baca286bcb70596cd1` |

| Run | ID | Receipt SHA-256 |
| --- | --- | --- |
| Briar A | `58ad7486-8367-4f2b-bf2f-43db68bde304` | `170792e3b452259cc9cc3881a52580eee71d76210dd73fd471b10848b3f90f3c` |
| Mica A | `fd50ea5c-f7b6-4f45-ab9f-e1f76b1138e1` | `81e9ed5d4311b9dd8f0a1295077cad9320bd75ab9f75027479068c20e67f8c1f` |
| Moto A | `12fe53fc8c5b4cb3a120b8bf0ae0b204` | `3585e96a5ce24b37bc0aeed796f345b09579f9cde376916143985673f7d95f04` |

Both conformance runs passed 12 checks including stale reads, denied
evidence and rollback to r1 generation 3. Same-engine comparison was
`ok` for 17 and 19 evidence/model pairs. Inspected all 19 staged binds
per project. Each generated create command used `:z` and the staged copy
carried `container_file_t`. Only pipeline had write access to `/work`.
The originals and E5 cache retained `user_home_t`. Status and receipt
checks preceded shutdown. Podman reported SIGTERM timeout warnings for
idle workers and used its normal stop fallback. Check for stopped projects
before shutting down either guest.

Moto 5.2.7 passed on IPv4 loopback with dummy credentials. Independently
rechecked all seven version bindings and re-extracted all seven original
spans with the base venv. The r1 PDF definition on page 2/B-1 returned
three bells. The newer r2 PDF returned five bells on page 3/B-2. Rollback
reopened the original r1 version at generation 3. The Markdown procedure
matched line 3. Missing and denied evidence triggered zero object reads.
The graph-off, unsupported, stale and wrong-edition controls withheld
answers. Invalid version, object 404 and digest mismatch all failed closed.

```sh
set -eu
umask 077
cd "$HOME/repo"
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
export DI_STARTER_TAG=cold142
python3.12 -B starter.py linuxbriar stop
python3.12 -B starter.py linuxmica stop
running=$(podman ps -q)
test -z "$running"
```

### Receiver guest B

Both retained Fedora guests resumed with different kernel boot IDs. The
private operator homes and rootless overlay stores were on separate ext4
virtual disks. Both reported UID 1001, umask 0077 and enforcing SELinux.
The receiver again reported no images, containers, volumes or E5 cache.
Git HEAD and the tracked files matched the approved baseline in both guests.

Copied the two archives, ID and checksum records and A's synthetic Briar
receipt using host-key-pinned SCP over loopback on the same computer.
The intermediate directory was private and ignored. Rehashed at source,
in transit and at the destination. The receiver preflight stopped before
import because SCP created 0644 files inside the 0700 home. We verified
ownership, regular-file type and single links, restricted just those five
copies to 0600, then repeated the preflight against the still-empty store.

Use the [private transfer controls](../docs/images.md) with the **source
guest's** tags and IDs in this trial. Store the five received files in the
operator home, outside the checkout. Compare both archives to independently
trusted sender values before either load. The following hashes are specific
to this run. For a fresh source build, replace all five hashes and
both expected IDs below with independently verified records from A.
Do not build application images on B.

```sh
set -eu
umask 077
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
cd "$HOME"
for item in pipeline.tar query.tar sender.json trusted.sha256 briar.json; do
test -f "$item" && test ! -L "$item" && test -O "$item" && test "$(stat -c '%h' "$item")" = 1 || exit 2
chmod 0600 "$item"
stat -c '%n %a' "$item"
done
sha256sum -c <<'PINNED'
3f685b0f95a29a7afb34bf0e21e19fd8dc9aa7f042e541a4c84717fbb70ae695  pipeline.tar
8b0cef30e2698433f43d6d5931897c7e731779cf392390baca286bcb70596cd1  query.tar
5e0b3399dd94223cf1da74d388126c639705816a116f622e63c5b4dad0a9589d  sender.json
170792e3b452259cc9cc3881a52580eee71d76210dd73fd471b10848b3f90f3c  briar.json
f6ed568886a13c1254c5e4a0735068a51d702ae7a244cab1c42a1b71d8a9e1db  trusted.sha256
PINNED
sha256sum -c trusted.sha256
cd "$HOME/repo"
images=$(podman images -aq)
containers=$(podman ps -aq)
volumes=$(podman volume ls -q)
test -z "$images$containers$volumes"
test ! -d .models
podman load -i "$HOME/pipeline.tar"
podman load -i "$HOME/query.tar"
export DI_STARTER_TAG=transfer142
python3.12 -B starter.py images > "$HOME/receiver.json"
python3.12 -I - <<'PY'
from pathlib import Path
import json
s, r = [json.loads((Path.home() / (n + '.json')).read_text()) for n in ('sender', 'receiver')]
assert set(s) == set(r) == {'pipeline', 'query'}
expected = {
    'pipeline': 'a91212bb2cbe56dac39935baaac32ce6f660b5284c42348b4f50fc79e46efe15',
    'query': '06a0346f06ec538d676c90b5f18f784f98c7f3514bb76809607995c559b315f2',
}
for name, image in r.items():
    assert image['id'] == s[name]['id'] == expected[name]
    assert image['platform'] == s[name]['platform'] == 'linux/amd64'
    assert s[name]['tag'] == 'localhost/di-' + name + ':cold142'
    assert image['tag'] == 'localhost/di-' + name + ':transfer142'
    print(name, 'manifest changed', image['digest'] != s[name]['digest'])
PY
podman pull --policy=missing docker.io/pgvector/pgvector@sha256:16e62164a405447dca191079a924ee5b8a9dbf04fe53128701ffbea857b37782
python3.12 -B starter.py models
```

Separate archive inspection verified config and layer sizes and digests before
import. The commands above check file hashes and imported image identities. The local `localhost/di-pipeline:transfer142` and
`localhost/di-query:transfer142` IDs and `linux/amd64` platform matched
the A configuration row above. Each B local manifest SHA-256 matched the
OCI manifest row and differed from the original A local manifest. The
receiver independently acquired the pinned pgvector image and both
hash-verified E5 files. No application rebuild occurred on B.

```sh
set -eu
umask 077
cd "$HOME/repo"
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
export DI_STARTER_TAG=transfer142
"$HOME/base/bin/python" -B conform.py linuxbriar examples/briar conformance/briar.json
"$HOME/base/bin/python" -B conform.py linuxmica examples/mica conformance/mica.json
"$HOME/base/bin/python" -B compare_stores.py "$HOME/briar.json" out/di14linuxmica/receipt.json
"$HOME/base/bin/python" -B compare_stores.py out/di14linuxbriar/receipt.json out/di14linuxmica/receipt.json
"$HOME/moto/bin/python" -B moto_replay.py linuxmoto --endpoint http://127.0.0.1:56147
sha256sum out/di14linux*/receipt.json out/di14linuxmoto/moto-receipt.json
```

| Run | ID | Receipt SHA-256 |
| --- | --- | --- |
| Briar B | `3300ea37-f3c3-4d86-93d3-199fa019a5ac` | `4d85a7a5ade393d09a7fc2fe9334889ee63f612c739fed2dac85205a9ce8fadb` |
| Mica B | `49291462-1e80-4a7b-a580-7018ca561305` | `6d8a7366ee4a47efe6830723a8e81aa103cbf612ecc850d3505816d19b55f6d9` |
| Moto B | `8be4e6e6f7e94448a3bfa9c95e198ead` | `9bcdf216a0417f638f85f534336cc08c99c4ffdc0397b43639d05b1e1e0db2ad` |

- A separate inspection during Moto replay covered all 18 live containers
  across the three B projects. Moto stops its services on exit. Each ran
  the expected imported application or pinned database ID with networking
  disabled. Each project had 19 staged bind mounts with shared relabeling
  and `container_file_t`. Only the pipeline could write to `/work`. Both
  original source directories and the E5 cache kept `user_home_t`.
- Both B conformance runs passed 12 checks each. The cross-engine comparison
  of A Briar and B Mica returned `ok` with 17 and 19 evidence/model pairs,
  25 and 27 edges, and 21 and 24 permits respectively. The independent
  B Briar and B Mica comparison returned the same counts. Across A and B,
  Briar's complete release records, seals, cases, grants, mounts, context
  and final state matched. Only run metadata and manifest digests changed.
- Repeated `starter.py ask` and `source` on both B projects after rollback.
  At r1 generation 3 the redirects on page 1 led to the verified definitions
  on physical page 2, B-1 for Briar and A-1 for Mica. Both graph-off calls
  abstained. Every generation 1 reopen was withheld.
- The B Moto 5.2.7 rehearsal passed all nine controls. Independently
  re-extracted all seven citations from the originals and compared manifests,
  bucket/key, version bindings, raw hashes, pages, lines, spans and quotes
  with trusted source truth. The newer PDF stayed latest under the same
  key. Its five-bell definition appeared at page 3/B-2, line 2, [12,60).
  Generation 3 restored the original r1 version, both evidence IDs and
  three-bell definition on page 2/B-1, line 2, [12,61). The seventh
  citation was `prop-care.md` line 3, [13,58). Missing, denied and stale
  reopens caused zero object reads. Invalid version, 404 and digest mismatch
  failed closed despite the staged local originals.

```sh
set -eu
umask 077
cd "$HOME/repo"
export PODMAN_COMPOSE_PROVIDER="$HOME/compose/bin/podman-compose"
export PATH="$HOME/compose/bin:$PATH"
export DI_STARTER_TAG=transfer142
python3.12 -B starter.py linuxbriar stop
python3.12 -B starter.py linuxmica stop
running=$(podman ps -q)
test -z "$running"
```

Podman used its timeout fallback for idle workers during stop. All 18 services
stopped without OOM flags, the three receipt hashes were unchanged and
both guests shut down cleanly. The five temporary host relay files were
removed after rehashing. Both guest copies remain private. This verifies a private transfer
between two independent Fedora stores on the same hardware. These results
apply to the new A-built pair above. The historical Windows configuration
IDs differ. Independent human handoff, offline installation, separate
physical hosts and real cloud services remain untested.
