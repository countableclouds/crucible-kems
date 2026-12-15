#!/usr/bin/env bash
# New, approved measurement VM only. Default invocation makes no changes.
set -euo pipefail
if [[ $# == 0 ]]; then
  cat <<'PLAN'
Prepared setup, not yet executed:
  Ubuntu 24.04 x86-64; official Clang 18/Python/build tools/Valgrind.
  Existing empty volume mounted at /var/lib/crucible-reference.
  Unprivileged crucible-measure account, no login or publication credentials.
  Durable profiles, store, qualification campaigns and reports on that volume.
No VM creation, disk formatting, firewall change, remote service or collection.
Apply only to an approved NEW reference VM: --apply-to-new-reference-vm
PLAN
  exit 0
fi
if [[ $# != 1 || $1 != --apply-to-new-reference-vm ]]; then
  echo 'Unsupported arguments; run without arguments for the setup plan.' >&2
  exit 2
fi
[[ $EUID == 0 ]] || { echo 'New-VM setup requires root.' >&2; exit 2; }
source /etc/os-release
[[ $ID == ubuntu && $VERSION_ID == 24.04 && $(uname -m) == x86_64 ]] || {
  echo 'Expected Ubuntu 24.04 x86-64.' >&2; exit 2;
}
evidence_root=/var/lib/crucible-reference
mountpoint -q "$evidence_root" || { echo 'Mount the approved evidence volume first.' >&2; exit 2; }
[[ -z $(find "$evidence_root" -mindepth 1 -maxdepth 1 ! -name lost+found -print -quit) ]] || {
  echo 'Refusing to initialize a nonempty evidence volume.' >&2; exit 2;
}
if id crucible-measure >/dev/null 2>&1 || [[ -e /opt/crucible-reference ]]; then
  echo 'Refusing an existing worker; review partial setup explicitly.' >&2
  exit 2
fi
apt-get update
DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
  ca-certificates clang clang-18 build-essential cmake ninja-build pkg-config \
  python3 python3-venv git curl perl valgrind util-linux
update-alternatives --install /usr/bin/cc cc /usr/bin/clang-18 100
update-alternatives --set cc /usr/bin/clang-18
useradd --system --user-group --create-home --home-dir /var/lib/crucible-measure \
  --shell /usr/sbin/nologin crucible-measure
install -d -m 755 /opt/crucible-reference
chmod 755 "$evidence_root"
install -d -m 700 "$evidence_root/bootstrap"
for name in profiles store-v1 qualification reports; do
  install -d -m 700 -o crucible-measure -g crucible-measure "$evidence_root/$name"
done
dpkg-query -W '-f=${Package}=${Version}\n' > "$evidence_root/bootstrap/packages.txt"
cp /etc/os-release "$evidence_root/bootstrap/os-release"
uname -srmo > "$evidence_root/bootstrap/kernel.txt"
sha256sum "$0" > "$evidence_root/bootstrap/bootstrap-script.sha256"
date -u +%Y-%m-%dT%H:%M:%SZ > "$evidence_root/bootstrap/created-utc.txt"
echo 'Setup complete. Apply security updates and reboot before freezing a profile.'
echo 'Install the exact reviewed source read-only; follow docs/PUBLICATION.md and docs/REFERENCE-WORKER.md.'
