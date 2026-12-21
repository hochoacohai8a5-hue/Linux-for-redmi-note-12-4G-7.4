# MT6781 / fleur reverse-engineering notes

## 1. Current evidence

### SoC topology

Expected physical topology for Helio G96 / MT6781:

- CPU0..CPU5: Cortex-A55
- CPU6..CPU7: Cortex-A76
- PSCI boot

Vendor DTS currently says Cortex-A75 for CPU6/CPU7. Treat that as untrusted until hardware verification.

### Confirmed register map from public vendor DTS

| Block | Base | Notes |
|---|---:|---|
| GICD | 0x0c000000 | size 0x40000 |
| GICR | 0x0c040000 | size 0x200000 |
| topckgen | 0x10000000 | clocks, not mainlined for MT6781 |
| infracfg_ao | 0x10001000 | clocks/resets |
| GPIO | 0x10005000 | vendor GPIO block |
| SPM | 0x10006000 | low power |
| WDT/toprgu | 0x10007000 | compatible with MTK watchdog family |
| EINT | 0x1000b000 | external interrupt controller |
| apmixed | 0x1000c000 | PLL |
| pwrap | 0x1000d000 | PMIC wrapper |
| UART0 | 0x11002000 | IRQ 112 |
| UART1 | 0x11003000 | IRQ 113 |
| I2C0 | 0x11007000 | IRQ 105 |
| DSI0 | 0x14013000 | IRQ 311 |
| MIPI TX0 | 0x11c80000 | display PHY |

### fleur-specific clues

- Display resolution: 1080x2400
- Vendor/community defconfig enables two `K7S_38_0C_0A/0B` DSI panel variants.
- Touchscreen framework enables FocalTech support.
- A vendor touch DTS variant uses I2C address `0x38`, IRQ GPIO15, reset GPIO16.
- The board DTS uses GPIO97 for DSI TE.
- The public source contains charger, audio amp, haptics, NFC and fingerprint data, but these need per-SKU verification before mainline conversion.

## 2. Why binary reverse engineering is still required

The GPL tree is not sufficient to prove the exact shipping hardware state. The remaining unknowns include:

- exact panel controller / panel revision per SKU
- exact touchscreen IC and firmware
- clock gate bit layout and parent topology
- pinctrl register tables
- power domains / SPM handshake details
- PMIC subdevice wiring and regulator names
- display MMSYS routing
- GPU power/clock integration
- modem / SCP / connectivity firmware interfaces
- suspend/resume constraints
- any downstream changes present in the final 4.19.191 shipping kernel but absent from Xiaomi's published source

## 3. Required binary inputs

Collect from an actual Redmi Note 11S stock build matching the hardware:

```
boot.img
vendor_boot.img
dtbo.img
vbmeta.img
vendor_dlkm.img   # when present
vendor/lib/modules/*.ko
vendor/firmware/*
odm/firmware/*
```

For a running rooted test device, also capture:

```
cat /proc/device-tree/compatible
cat /proc/cpuinfo
for c in /sys/devices/system/cpu/cpu*/regs/identification/midr_el1; do
    printf '%s: ' "$c"; cat "$c"; done
cat /proc/interrupts
cat /sys/kernel/debug/clk/clk_summary
cat /sys/kernel/debug/regulator/regulator_summary
dmesg
```

## 4. Binary analysis workflow

### Device tree

1. Extract DTBs from `boot.img` / `vendor_boot.img`.
2. Split `dtbo.img` into overlays.
3. Decompile every DTB/DTBO using `dtc -I dtb -O dts`.
4. Normalize phandles and compare against Xiaomi's `fleur-s-oss`.
5. Treat register addresses, IRQs, GPIOs and supply relationships that agree across shipped DT + GPL source as high-confidence evidence.

### Kernel modules

For each `.ko`:

1. `modinfo`
2. `readelf -h -S -s -r`
3. `llvm-objdump -dr`
4. `strings -a`
5. inspect exported/imported symbols
6. match MMIO constants against DTS register blocks
7. identify register offsets from repeated load/store patterns
8. reconstruct state machines in Ghidra only after symbol/relocation information has been harvested

Do **not** blindly translate decompiled C back into a driver. Mainline drivers need to be rewritten around existing kernel frameworks and bindings.

## 5. Mainline decomposition

A credible MT6781 port should be split roughly as:

1. dt-bindings: clocks/resets/pinctrl/power
2. clk: topckgen + infracfg + apmixed + subsystem gates
3. pinctrl/GPIO/EINT
4. watchdog/reset
5. PMIC wrapper + PMIC/regulators
6. MMC/UFS
7. I2C/SPI/UART
8. IOMMU + SMI
9. power domains
10. DRM MMSYS + DSI + PHY + panel
11. touch/input
12. USB/Type-C/charger
13. audio
14. GPU
15. Wi-Fi/BT/connectivity
16. thermal/DVFS/suspend
17. camera/modem last

A one-file "Redmi Note 11S driver" would be architecturally wrong.
