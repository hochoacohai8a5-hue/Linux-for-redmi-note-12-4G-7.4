#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# A clean, disposable Kbuild worktree. Never patch the input checkout.
set -euo pipefail
kit=$(cd -- "$(dirname -- "$0")" && pwd -P)
if [[ $# -lt 2 || $# -gt 3 || ( ${3:-objects} != objects && ${3:-objects} != image && ${3:-objects} != dwarf-image && ${3:-objects} != display-image && ${3:-objects} != display-objects ) ]]; then
    echo "usage: bash build-smoke.sh /path/to/common /new/lab [objects|image|dwarf-image|display-objects|display-image]" >&2
    exit 2
fi
for tool in git python3 realpath clang ld.lld llvm-nm make fdtget sha256sum; do
    command -v "$tool" >/dev/null || { echo "missing $tool" >&2; exit 2; }
done
src=$(realpath -e -- "$1")
lab=$(realpath -m -- "$2")
jobs=${JOBS:-2}
[[ $jobs =~ ^[1-9][0-9]*$ ]] || { echo 'JOBS must be a positive integer' >&2; exit 2; }
[[ ! -e $lab && ! -L $2 && $lab != "$src"/* && $lab != "$kit"/* && $lab != *[[:space:]]* ]] ||
    { echo 'use a new directory outside the sources, without whitespace' >&2; exit 2; }
[[ $(git -C "$src" rev-parse --show-toplevel) == "$src" ]] ||
    { echo 'input must be the kernel/common Git worktree root' >&2; exit 2; }
(cd "$kit" && sha256sum --quiet -c SHA256SUMS)
python3 -B "$kit/check_ack.py" "$src"
mkdir -- "$lab"
cd "$lab"
common="$lab/common"
out="$lab/out"
git -C "$src" worktree add -q --detach "$common" 2f3e382098ef130bec6414b2defdd53252d32848
for patch in "$kit"/patches/*.patch; do
    git -C "$common" apply --index --whitespace=error-all "$patch"
done
git -C "$common" diff --cached --check
mkdir "$out"
export ARCH=arm64 LLVM=1 KBUILD_BUILD_USER=builder KBUILD_BUILD_HOST=ack-sm6225
export KBUILD_BUILD_TIMESTAMP='2026-12-23 00:00:00 UTC'
clang --version | head -n1
fragments=("$kit/sm6225-bringup.config")
check=()
mode=${3:-objects}
dtbs=(qcom/sm6225-xiaomi-{tapas,topaz}-ram.dtb)
if [[ $mode == dwarf-image || $mode == display-* ]]; then
    fragments+=("$kit/dwarf.config")
    check+=(--dwarf)
fi
if [[ $mode == display-* ]]; then
    fragments+=("$kit/display.config")
    check+=(--display)
    dtbs+=(qcom/sm6225-xiaomi-{tapas,topaz}-display-lab.dtb)
fi
bash "$common/scripts/kconfig/merge_config.sh" -m -O "$out" \
    "$common/arch/arm64/configs/gki_defconfig" "${fragments[@]}"
make_args=(-C "$common" O="$out" -j"$jobs")
make "${make_args[@]}" olddefconfig
python3 -B "$kit/verify_bringup.py" "$out" "${check[@]}" --config-only
read -ra objects <<< "$(python3 -B "$kit/verify_bringup.py" --objects "${check[@]}")"
make "${make_args[@]}" "${objects[@]}" "${dtbs[@]}"
python3 -B "$kit/verify_bringup.py" "$out" "${check[@]}" | tee "$lab/objects.txt"
if [[ $mode == *image ]]; then
    make "${make_args[@]}" Image
    python3 -B "$kit/verify_bringup.py" "$out" "${check[@]}" --image | tee "$lab/image.txt"
fi
echo 'Experimental ACK only. No Kleaf, ABI certification, phone boot or storage test.'
