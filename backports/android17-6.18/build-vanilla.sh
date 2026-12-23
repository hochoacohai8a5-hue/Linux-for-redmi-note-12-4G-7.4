#!/usr/bin/env bash
# Build a vanilla comparison kernel in a new directory. No device access.
set -euo pipefail
kit=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)
for tool in repo git python3 realpath; do
    command -v "$tool" >/dev/null || { echo "Missing $tool" >&2; exit 2; }
done
if [[ $# != 1 ]]; then
    echo "Usage: bash build-vanilla.sh NEW_DIRECTORY" >&2
    exit 2
fi
root=$(realpath -m -- "$1")
mkdir -- "$root"
cd -- "$root"
repo init -u https://android.googlesource.com/kernel/manifest -b common-android17-6.18
mkdir -p .repo/local_manifests
cat > .repo/local_manifests/tapas-pin.xml <<'XML'
<manifest>
  <extend-project name="kernel/common" path="common"
      revision="2f3e382098ef130bec6414b2defdd53252d32848"
      upstream="refs/heads/android17-6.18" />
</manifest>
XML
repo sync -c -j2
repo manifest -r -o "$root/resolved-manifest.xml"
python3 "$kit/check_ack.py" "$root/common"
tools/bazel run --jobs=2 //common:kernel_aarch64_dist -- --destdir="$root/dist-vanilla"
test -s "$root/dist-vanilla/Image"
sha256sum "$root/dist-vanilla/Image" | tee "$root/vanilla-image.sha256"
