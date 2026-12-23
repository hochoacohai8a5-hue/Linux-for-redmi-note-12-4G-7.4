#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Diagnostic only. The four drivers are already built into the tested kernel.
set -euo pipefail
[[ $# == 3 ]] || { echo 'usage: bash module-probe.sh common out /new/modules' >&2; exit 2; }
src=$(realpath -e -- "$1")
out=$(realpath -e -- "$2")
lab=$(realpath -m -- "$3")
kit=$(cd -- "$(dirname -- "$0")" && pwd -P)
[[ ! -e $lab && ! -L $3 && -s "$out/vmlinux.symvers" && $lab != *[[:space:]]* ]] || exit 2
mkdir -- "$lab"
export ARCH=arm64 LLVM=1
make -C "$src" O="$out" -j"${JOBS:-2}" modules_prepare
cd "$lab"
for f in drivers/pinctrl/qcom/pinctrl-sm6225.c drivers/clk/qcom/gcc-sm6225.c \
         drivers/phy/qualcomm/phy-qcom-qmp-ufs.c drivers/input/touchscreen/edt-ft5x06.c; do
    cp "$src/$f" .
    printf 'obj-m += %s.o\n' "$(basename "$f" .c)" >> Kbuild
    printf 'CFLAGS_%s.o += -I$(srctree)/%s\n' "$(basename "$f" .c)" "$(dirname "$f")" >> Kbuild
done
extra=()
if [[ ! -s $out/Module.symvers ]]; then
    extra+=("KBUILD_EXTRA_SYMBOLS=$out/vmlinux.symvers")
    echo 'Image-only build. Pass vmlinux.symvers as extra symbols. No in-tree .ko symbol table.'
fi
make -C "$src" O="$out" M="$lab" -j"${JOBS:-2}" "${extra[@]}" modules
echo "Diagnostic objects only. DO NOT LOAD or install."
python3 -B "$kit/module_versions.py" "$src" "$out" "$lab" | tee "$lab/probe.txt"
