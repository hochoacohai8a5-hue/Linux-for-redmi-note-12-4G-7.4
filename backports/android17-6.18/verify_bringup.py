#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail on silent Kconfig drops, wrong ELF architecture or unsafe RAM DT changes."""
import argparse
import hashlib
import re
import struct
import subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
OBJECTS = """
drivers/pinctrl/qcom/pinctrl-sm6225.o
drivers/clk/qcom/clk-alpha-pll.o
drivers/clk/qcom/gcc-sm6225.o
drivers/phy/qualcomm/phy-qcom-qmp-ufs.o
drivers/input/touchscreen/edt-ft5x06.o
drivers/ufs/host/ufs-qcom.o
drivers/soc/qcom/ice.o
drivers/usb/dwc3/dwc3-qcom-legacy.o
drivers/interconnect/qcom/sm6115.o
""".split()
DISPLAY_OBJECTS = """
drivers/clk/qcom/dispcc-sm6225.o
drivers/clk/qcom/gpucc-sm6225.o
drivers/gpu/drm/panel/panel-xiaomi-m7-38-0c-0a.o
drivers/gpu/drm/msm/msm_mdss.o
drivers/gpu/drm/msm/disp/dpu1/dpu_hw_catalog.o
drivers/gpu/drm/msm/disp/dpu1/dpu_kms.o
drivers/gpu/drm/msm/disp/dpu1/dpu_core_perf.o
drivers/gpu/drm/msm/dsi/phy/dsi_phy.o
drivers/gpu/drm/msm/dsi/phy/dsi_phy_7nm.o
drivers/gpu/drm/msm/adreno/a6xx_catalog.o
""".split()
BASE = """
ARM64 ARM64_4K_PAGES BLK_DEV_INITRD REGULATOR PINCTRL IOMMU_SUPPORT
SCSI_UFSHCD SCSI_UFSHCD_PLATFORM BLK_DEV_SD SCSI_UFS_CRYPTO USB_DWC3
USB_CONFIGFS USB_CONFIGFS_F_FS PSTORE_RAM ANDROID_BINDER_IPC ANDROID_BINDERFS
EROFS_FS F2FS_FS DM_VERITY DM_DEFAULT_KEY FS_ENCRYPTION
FS_ENCRYPTION_INLINE_CRYPT BLK_INLINE_ENCRYPTION
""".split()


def require(condition, message):
    if not condition:
        raise SystemExit("FAIL " + message)


def digest(file):
    print(hashlib.sha256(file.read_bytes()).hexdigest(), file.name, file.stat().st_size)


def check_config(out, dwarf, display):
    cfg = dict(re.findall(r'^(CONFIG_\w+)=(.+)$', (out/'.config').read_text(), re.M))
    expected = {'CONFIG_'+key: 'y' for key in BASE}
    fragments = ['sm6225-bringup.config']
    if dwarf:
        fragments.append('dwarf.config')
    if display:
        fragments.append('display.config')
    for name in fragments:
        fragment = (HERE/name).read_text()
        expected.update(re.findall(r'^(CONFIG_\w+)=(.+)$', fragment, re.M))
        for opt in re.findall(r'^# (CONFIG_\w+) is not set$', fragment, re.M):
            expected[opt] = 'n'
    errors = [f"{k} want {v} got {cfg.get(k,'unset')}" for k,v in expected.items()
              if cfg.get(k, 'n') != v]
    require(not errors, '\n'.join(errors))
    print("Kconfig PASS", len(expected), "requirements including disabled options")
    digest(out/'.config')


def check_board(file, board, board_id, display=False):
    def prop(node, name, fmt='s'):
        return subprocess.check_output(['fdtget', '-t', fmt, str(file), node, name],
                                       text=True).strip()

    def eq(node, name, value, fmt='s'):
        got = prop(node, name, fmt)
        require(got == value, f"{board} {node} {name}: {got!r} != {value!r}")

    eq('/', 'compatible', 'xiaomi,'+board+' qcom,sm6225')
    eq('/', 'qcom,msm-id', '206 10000', 'x')
    eq('/', 'qcom,board-id', board_id+' 0', 'x')
    eq('/memory@80000000', 'reg', '0 80000000 0 0', 'x')
    eq('/chosen', 'bootargs', 'console=tty0')
    fb = '/chosen/framebuffer@5c000000'
    reserved = '/reserved-memory/memory@5c000000'
    for node in (fb, reserved):
        eq(node, 'reg', '0 5c000000 0 f00000', 'x')
    eq(fb, 'status', 'disabled' if display else 'okay')
    eq(fb, 'format', 'a8b8g8r8')
    for key, value in [('width','1080'), ('height','2400'), ('stride','4320')]:
        eq(fb, key, value, 'u')
    soc = '/soc@0/'
    eq(soc+'pinctrl@500000', 'compatible', 'qcom,sm6225-tlmm')
    eq(soc+'clock-controller@1400000', 'compatible', 'qcom,gcc-sm6225')
    eq(soc+'phy@4807000', 'compatible', 'qcom,sm6225-qmp-ufs-phy')
    for n in ('mmc@4744000','mmc@4784000','ufshc@4804000','phy@4807000',
              'phy@1615000','gpu@5900000','iommu@59a0000','clock-controller@5990000'):
        eq(soc+n, 'status', 'disabled')
    usb, phy = soc+'usb@4ef8800', soc+'phy@1613000'
    core = usb+'/usb@4e00000'
    eq(usb, 'status', 'okay')
    eq(phy, 'status', 'okay')
    eq(phy, 'clock-names', 'cfg_ahb ref')
    rpm = '/remoteproc/glink-edge/rpm-requests/regulators/'
    for supply, rail in [('vdda-pll','l4'), ('vdda18','l12'), ('vdda33','l15')]:
        eq(phy, supply+'-supply', prop(rpm+rail, 'phandle', 'x'), 'x')
    eq(core, 'phys', prop(phy, 'phandle', 'x'), 'x')
    eq(core, 'phy-names', 'usb2-phy')
    eq(core, 'dr_mode', 'peripheral')
    eq(core, 'maximum-speed', 'high-speed')
    props = subprocess.check_output(['fdtget','-p',str(file),core],text=True).splitlines()
    require('usb-role-switch' not in props, 'USB role switch still active')
    mdss = soc+'display-subsystem@5e00000'
    cc = soc+'clock-controller@5f00000'
    dpu = mdss+'/display-controller@5e01000'
    dsi = mdss+'/dsi@5e94000'
    dphy = mdss+'/phy@5e94400'
    for n in (mdss, cc, dsi, dphy):
        eq(n, 'status', 'okay' if display else 'disabled')
    if display:
        def ph(node):
            value = prop(node, 'phandle', 'u')
            require(0 < int(value) < 0xffffffff, 'invalid phandle '+node)
            return value

        def link(a, b):
            eq(a, 'remote-endpoint', ph(b), 'u')
            eq(b, 'remote-endpoint', ph(a), 'u')

        panel = dsi+'/panel@0'
        tlmm = soc+'pinctrl@500000'
        te = tlmm+'/te-active-state'
        gp = soc+'spmi@1c40000/pmic@0/gpio@c000'
        for node, name in ((cc,'sm6225-dispcc'), (mdss,'sm6225-mdss'),
                           (dpu,'sm6225-dpu'), (dphy,'sm6225-dsi-phy-7nm')):
            eq(node, 'compatible', 'qcom,'+name)
        eq(dsi, 'compatible', 'qcom,sm6115-dsi-ctrl qcom,mdss-dsi-ctrl')
        eq(panel, 'compatible', 'xiaomi,m7-38-0c-0a')
        eq(panel, 'reg', '0', 'u')
        eq(panel, 'vddio-supply', ph(rpm+'l9'), 'u')
        eq(dsi, 'vdda-supply', ph(rpm+'l18'), 'u')
        eq(panel, 'reset-gpios', ph(tlmm)+' 82 0', 'u')
        eq(panel, 'enable-gpios', ph(gp)+' 9 0', 'u')
        eq(tlmm, 'gpio-ranges', ph(tlmm)+' 0 0 114', 'u')
        eq(panel, 'pinctrl-0', ph(te), 'u')
        eq(te, 'pins', 'gpio81')
        eq(te, 'function', 'mdp_vsync')
        eq(dsi, 'phys', ph(dphy), 'u')
        link(dpu+'/ports/port@0/endpoint', dsi+'/ports/port@0/endpoint')
        out_ep = dsi+'/ports/port@1/endpoint'
        eq(out_ep, 'data-lanes', '0 1 2 3', 'u')
        link(out_ep, panel+'/port/endpoint')
        c, g, x, r = (ph(cc), ph(soc+'clock-controller@1400000'), ph(dphy),
                      ph('/remoteproc/glink-edge/rpm-requests/clock-controller'))
        eq(dsi, 'assigned-clock-parents', f'{x} 0 {x} 1', 'u')
        eq(dsi, 'assigned-clocks', f'{c} 4 {c} 14', 'u')
        eq(cc, 'clocks', f'{r} 0 {g} 75 {x} 0 {x} 1', 'u')
        eq(dphy, 'clocks', f'{c} 1 {r} 0', 'u')
        eq(dsi, 'clocks', f'{c} 3 {c} 6 {c} 13 {c} 7 {c} 1 {g} 76', 'u')
        eq(dpu, 'clocks', f'{g} 76 {c} 1 {c} 15 {c} 11 {c} 9 {c} 19 {g} 78', 'u')
        eq(dpu, 'operating-points-v2', ph(dpu+'/opp-table'), 'u')
        for hz in (19200000, 200000000, 300000000, 383000000, 470000000, 560000000):
            eq(dpu+f'/opp-table/opp-{hz}', 'opp-hz', f'0 {hz}', 'u')
        print(board, 'display graph PASS (static only)')
    print(file.name, "DT PASS; RAM size is zero by design. DO NOT BOOT without fixups.")
    digest(file)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path, nargs='?')
    p.add_argument('--objects', action='store_true', help='print make targets and exit')
    p.add_argument('--config-only', action='store_true')
    p.add_argument('--image', action='store_true', help='also check the final Image and vmlinux')
    p.add_argument('--dwarf', action='store_true', help='require DWARF5 and gendwarfksyms')
    p.add_argument('--display', action='store_true', help='verify display drivers and DTs')
    a = p.parse_args()
    objects = OBJECTS + (DISPLAY_OBJECTS if a.display else [])
    if a.objects:
        print(' '.join(objects))
        return
    if not a.out:
        p.error("need the Kbuild output directory")
    check_config(a.out, a.dwarf, a.display)
    if a.config_only:
        return
    for path in objects:
        with (a.out/path).open('rb') as f:
            h = f.read(20)
        require(h[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<HH',h,16) == (1,183),
                'expected ELF64 little-endian AArch64 ET_REL in '+path)
        digest(a.out/path)
    print('ELF PASS', len(objects), 'AArch64 objects')
    boot = a.out/'arch/arm64/boot'
    for board, number in [('tapas','20022'), ('topaz','30022')]:
        check_board(boot/'dts/qcom'/f'sm6225-xiaomi-{board}-ram.dtb', board, number)
        if a.display:
            check_board(boot/'dts/qcom'/f'sm6225-xiaomi-{board}-display-lab.dtb',
                        board, number, display=True)
    if a.image:
        image = boot/'Image'
        with image.open('rb') as f:
            h = f.read(64)
        require(h[56:60] == b'ARM\x64', 'bad Image magic')
        offset, size, flags = struct.unpack_from('<QQQ', h, 8)
        require(size >= image.stat().st_size and (flags & 7) == 2, 'unexpected arm64 header')
        symbols = subprocess.check_output(['llvm-nm','--defined-only',str(a.out/'vmlinux')],text=True)
        for sym in ('sm6225_tlmm_probe','gcc_sm6225_probe','qmp_ufs_probe',
                    'edt_ft5x06_ts_probe','ufs_qcom_init','qcom_ice_enable'):
            require(re.search(r' \w '+sym+r'(\.\S+)?$',symbols,re.M), 'missing symbol '+sym)
        if a.display:
            for sym in ('disp_cc_sm6225_probe','gpu_cc_sm6225_probe','dpu_sm6225_cfg',
                        'dsi_pll_7nm_init','a6xx_gpus','xiaomi_m7_38_0c_0a_probe'):
                require(re.search(r' \w '+sym+r'(\.\S+)?$',symbols,re.M), 'missing symbol '+sym)
            print('Display/GPU link PASS (six symbols)')
        print('Image PASS, text_offset', hex(offset), 'image_size',hex(size), 'flags',hex(flags))
        digest(image)
        versions = a.out/'vmlinux.symvers'
        rows = [line.split() for line in versions.read_text().splitlines()]
        require(len(rows) > 0, 'empty vmlinux.symvers')
        exports = {name: crc for crc, name, *_ in rows}
        sample = ('cpufreq_frequency_table_verify', 'inet_rcv_saddr_equal',
                  'inet_sk_get_local_port_range', 'inet_csk_get_port')
        for name in sample:
            require(name in exports, 'missing export ' + name)
            print(name, exports[name])
        zero = [name for name, crc in exports.items() if int(crc,16) == 0]
        print('Zero CRC exports', len(zero), *zero)
        if zero:
            print('WARNING: no KMI sign-off. Do not use this Image for vendor modules.')
            require(not a.dwarf, 'DWARF run has unversioned exports')


if __name__ == '__main__':
    main()
