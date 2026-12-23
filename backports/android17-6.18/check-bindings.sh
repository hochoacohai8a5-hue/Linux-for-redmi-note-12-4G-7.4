#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Validate these two board trees only. dt-validate may return zero on mismatches.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: bash check-bindings.sh common out /new/validation" >&2; exit 2; }
bindings=$(realpath -e -- "$1/Documentation/devicetree/bindings")
dt=$(realpath -e -- "$2/arch/arm64/boot/dts/qcom")
lab=$(realpath -m -- "$3")
[[ ! -e $lab && ! -L $3 ]] || exit 2
mkdir -- "$lab"
cd "$lab"
dt-doc-validate --version
dt-doc-validate "$bindings/clock/qcom,gcc-sm6225.yaml" \
    "$bindings/input/touchscreen/edt-ft5x06.yaml" \
    "$bindings/phy/qcom,sc8280xp-qmp-ufs-phy.yaml" \
    "$bindings/pinctrl/qcom,sm6225-tlmm.yaml"
dt-mk-schema -j "$bindings" > schema.json 2>schema.log
dt-validate -s schema.json "$dt"/sm6225-xiaomi-{tapas,topaz}-ram.dtb > results.log 2>&1
for b in tapas topaz; do
    echo "$b: $(grep -c "$b-ram.dtb:" results.log || true) diagnostics"
done
if [[ -s results.log || -s schema.log ]]; then
    echo 'Review results.log and schema.log. Validation is not clean.' >&2
    exit 1
fi
