#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Diagnostic only. These drivers are already built into the tested kernel.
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
sources=(drivers/pinctrl/qcom/pinctrl-sm6225.c drivers/clk/qcom/gcc-sm6225.c \
         drivers/phy/qualcomm/phy-qcom-qmp-ufs.c drivers/input/touchscreen/edt-ft5x06.c)
if grep -qx CONFIG_DRM_PANEL_XIAOMI_M7_38_0C_0A=y "$out/.config"; then
    sources+=(drivers/clk/qcom/{dispcc,gpucc}-sm6225.c drivers/gpu/drm/panel/panel-xiaomi-m7-38-0c-0a.c)
fi
for f in "${sources[@]}"; do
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
