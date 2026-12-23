#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Build a standalone external initramfs from an already built ACK output tree.
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: bash ram/build.sh common out /new/ram' >&2; exit 2; }
src=$(realpath -e -- "$1")
out=$(realpath -e -- "$2")
ram=$(realpath -m -- "$3")
here=$(cd -- "$(dirname -- "$0")" && pwd -P)
[[ -x "$out/usr/gen_init_cpio" && -f "$out/usr/include/asm/unistd.h" ]] ||
    { echo 'build Image and headers first' >&2; exit 2; }
[[ $ram != *[[:space:]]* && ! -e $ram && ! -L $3 ]] || exit 2
mkdir -- "$ram"
cd "$ram"
clang --target=aarch64-linux-gnu -Os -ffreestanding -fno-stack-protector \
    -fno-asynchronous-unwind-tables -fno-unwind-tables -fuse-ld=lld \
    -static -nostdinc -nostdlib -I"$src/tools/include/nolibc" \
    -isystem "$out/usr/include" -Wl,--build-id=none \
    -o init "$here/init.c"
cat > list <<'EOF'
dir /dev 0755 0 0
nod /dev/console 0600 0 0 c 5 1
nod /dev/null 0666 0 0 c 1 3
dir /sys 0755 0 0
file /init init 0755 0 0
EOF
"$out/usr/gen_init_cpio" -t 0 list | gzip -n -9 > initramfs.cpio.gz
sha256sum init initramfs.cpio.gz
