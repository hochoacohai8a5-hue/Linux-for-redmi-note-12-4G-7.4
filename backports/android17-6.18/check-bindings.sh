#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-only
# Check RAM DTs plus display DTs when present. dt-validate may return zero on mismatches.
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
dt-doc-validate "$bindings"/clock/qcom,sm6225-{disp,gpu}cc.yaml \
    "$bindings/display/msm/qcom,sm6225-mdss.yaml" "$bindings/display/msm/dsi-phy-7nm.yaml" \
    "$bindings/display/msm/qcom,sc7180-dpu.yaml" "$bindings/display/panel/xiaomi,m7-38-0c-0a.yaml"
boards=("$dt"/sm6225-xiaomi-{tapas,topaz}-ram.dtb)
if [[ -f "$dt/sm6225-xiaomi-tapas-display-lab.dtb" || -f "$dt/sm6225-xiaomi-topaz-display-lab.dtb" ]]; then
    boards+=("$dt"/sm6225-xiaomi-{tapas,topaz}-display-lab.dtb)
fi
for b in "${boards[@]}"; do [[ -s $b ]] || exit 2; done
dt-mk-schema -j "$bindings" > schema.json 2>schema.log
dt-validate -s schema.json "${boards[@]}" > results.log 2>&1
for b in "${boards[@]}"; do
    echo "$(basename "$b") $(grep -Fc "$(basename "$b"):" results.log || true) diagnostics"
done
if [[ -s results.log || -s schema.log ]]; then
    echo 'Review results.log and schema.log. Validation is not clean.' >&2
    exit 1
fi
