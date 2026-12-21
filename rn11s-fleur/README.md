# Redmi Note 11S (fleur / MT6781) — Linux 7.4-rc7 bring-up staging

This branch is a **prototype / reconnaissance tree**, not a claim of a complete working mainline port.

## Target

- Device: Xiaomi Redmi Note 11S 4G
- Codename: `fleur`
- SoC: MediaTek MT6781 / Helio G96
- Mainline baseline: Linux 7.4-rc7

## What is established

Public Xiaomi / community kernel trees expose enough GPL material to recover a first-pass hardware map:

- GICv3 distributor: `0x0c000000`
- GICv3 redistributor: `0x0c040000`
- UART0: `0x11002000`, SPI IRQ 112
- UART1: `0x11003000`, SPI IRQ 113
- watchdog/toprgu: `0x10007000`
- PMIC wrapper: `0x1000d000`, SPI IRQ 194
- GPIO block: `0x10005000`
- EINT block: `0x1000b000`
- DSI0: `0x14013000`, SPI IRQ 311
- MIPI TX0: `0x11c80000`

The public vendor DTS describes six little CPU cores plus two big cores. It labels the big cores as Cortex-A75, while product specifications identify Helio G96 as Cortex-A76. That discrepancy must be resolved from live MIDR values or stock DT/firmware before any upstream-quality CPU description is submitted.

Linux mainline currently has an MT6781 identifier in the MediaTek UFS host driver, but no complete `mt6781.dtsi`, clock driver, pinctrl binding, power-domain description, or Xiaomi fleur board DTS. Therefore this is a **SoC bring-up**, not a single peripheral driver.

## Files in this staging area

- `arch/arm64/boot/dts/mediatek/mt6781-bringup.dtsi` — deliberately minimal early-boot scaffold
- `arch/arm64/boot/dts/mediatek/mt6781-xiaomi-fleur-bringup.dts` — fleur board wrapper
- `REVERSE_ENGINEERING.md` — evidence, unknowns and reverse-engineering plan
- `tools/extract-stock-dt.sh` — recover/decompile DTB/DTBO data from stock images
- `tools/analyze-kernel-binary.sh` — static analysis helper for kernel modules / binaries

## Important limitation

No stock `boot.img`, `vendor_boot.img`, `dtbo.img`, proprietary `.ko`, firmware blob, or live hardware dump was available to this session. Consequently **binary-level reverse engineering has not yet been performed**. The scripts are prepared for that next step.

Do not flash this DTS as if it were a finished port. The scaffold intentionally omits clocks, pinctrl, PMIC/regulators, storage, display, touch, USB, audio, Wi-Fi/BT, modem, thermal, GPU, camera and suspend until their register layouts and bindings are verified.

## Public source anchors

- Xiaomi GPL kernel source: https://github.com/MiCode/Xiaomi_Kernel_OpenSource/tree/fleur-s-oss
- Community MT6781/fleur development: https://github.com/mt6781-devs
- Current community kernel fork: https://github.com/mt6781-devs/android_kernel_xiaomi_mt6781
- Linux mainline: https://github.com/torvalds/linux
