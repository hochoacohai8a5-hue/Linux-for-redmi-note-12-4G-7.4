#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Host-only. Use QEMU virt's own tree in both paths, never a phone DTB.
set -euo pipefail
if [[ $# != 3 && $# != 4 ]]; then
    echo 'usage: bash ram/qemu.sh Image initramfs.cpio.gz /new/results [pmos-tapas]' >&2
    exit 2
fi
image=$(realpath -e -- "$1")
initrd=$(realpath -e -- "$2")
lab=$(realpath -m -- "$3")
if [[ $# == 4 ]]; then
    ref=$(realpath -e -- "$4")
    # Sype0/pmos-tapas c5b6ab106f8277908a56b77a6a595d4ad0531dba
    (cd "$ref" && sha256sum --check --quiet - <<'END'
a641efcafbca466201c74c31f41a3c6fbd1ac69d57dc95b34a4e1caccc992a29  shim/start.S
a337a9472495c1ed6e196b50d20f738abd7df7958daebd9bc2916214031a4eea  scripts/pack-shim.py
END
    )
fi
[[ ! -e $lab && ! -L $3 ]] || exit 2
mkdir -- "$lab"
cd "$lab"
qemu=(qemu-system-aarch64 -accel tcg -cpu cortex-a76 -smp 2 -m 2048
      -nodefaults -nographic -no-reboot -serial stdio -monitor none -nic none)
args='console=ttyAMA0,115200 earlycon=pl011,0x9000000 rdinit=/init -- qemu-poweroff'
run_test() {
    local tag=$1
    shift
    if ! timeout 180s "${qemu[@]}" -M virt,gic-version=3 "$@" > "$tag.log" 2>&1; then
        tail -n 20 "$tag.log" >&2
        return 1
    fi
    grep -q '^ACK618 RAM PID1' "$tag.log"
    grep -q '^kernel=6\.18\.39.* machine=aarch64' "$tag.log"
    grep -q '^board=linux,dummy-virt' "$tag.log"
    grep -q '^ACK618 QEMU PID1 PASS' "$tag.log"
    if grep -Eq 'Kernel panic|Oops:|BUG:|^FAIL ' "$tag.log"; then
        echo "FAIL $tag (inspect $tag.log)" >&2
        return 1
    fi
    echo "PASS $tag"
    grep -E '^(ACK618 |kernel=|board=|UDC )' "$tag.log" | tr -d '\r'
}
qemu-system-aarch64 --version | head -n1
run_test direct -kernel "$image" -initrd "$initrd" -append "$args"
[[ $# == 4 ]] || exit 0

# The reference loader discards x0. Supply the same virtual machine via its
# embedded FDT and put the external cpio in a disjoint part of *guest* RAM.
"${qemu[@]}" -M virt,gic-version=3,dumpdtb=virt.dtb
[[ $(fdtget -ts virt.dtb / compatible) == linux,dummy-virt ]]
[[ $(fdtget -tx virt.dtb /memory@40000000 reg) == '0 40000000 0 80000000' ]]
python3 - "$image" "$initrd" <<'PY'
import struct, sys
from pathlib import Path
image, initrd = map(Path, sys.argv[1:])
with image.open('rb') as f:
    header = f.read(64)
offset, size, flags = struct.unpack_from('<QQQ', header, 8)
if (header[56:60] != b'ARM\x64' or offset or flags & 15 != 10 or
    not 64 <= image.stat().st_size <= size <= 0x10000000 or
    not 0 < initrd.stat().st_size <= 0x01000000):
    raise SystemExit('unexpected Image header or payload outside virtual test limits')
PY
# Keep the loader input path comma-free for QEMU's -device argument.
cp -- "$initrd" guest.cpio.gz
fdtput -ts virt.dtb /chosen bootargs "$args"
fdtput -tx virt.dtb /chosen linux,initrd-start 0 90000000
fdtput -tx virt.dtb /chosen linux,initrd-end 0 "$(printf %x $((0x90000000 + $(stat -c%s guest.cpio.gz))))"
cat > shim.ld <<'EOF'
ENTRY(_head)
SECTIONS {
 . = 0;
 .text : { *(.text.head) *(.text) *(.text.vectors) }
 /DISCARD/ : { *(.comment) *(.note*) }
}
EOF
clang --target=aarch64-none-elf -c "$ref/shim/start.S" -o shim.o
ld.lld -T shim.ld --oformat=binary -o shim.bin shim.o
python3 -I "$ref/scripts/pack-shim.py" shim.bin virt.dtb "$image" virt-only.bin
run_test shim -kernel virt-only.bin \
    -device loader,file=guest.cpio.gz,addr=0x90000000,force-raw=on
