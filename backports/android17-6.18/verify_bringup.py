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


def check_config(out, dwarf):
    cfg = dict(re.findall(r'^(CONFIG_\w+)=(.+)$', (out/'.config').read_text(), re.M))
    expected = {'CONFIG_'+key: 'y' for key in BASE}
    fragments = ['sm6225-bringup.config']
    if dwarf:
        fragments.append('dwarf.config')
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


def check_board(file, board, board_id):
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
    eq(fb, 'format', 'a8b8g8r8')
    for key, value in [('width','1080'), ('height','2400'), ('stride','4320')]:
        eq(fb, key, value, 'u')
    soc = '/soc@0/'
    eq(soc+'pinctrl@500000', 'compatible', 'qcom,sm6225-tlmm')
    eq(soc+'clock-controller@1400000', 'compatible', 'qcom,gcc-sm6225')
    eq(soc+'phy@4807000', 'compatible', 'qcom,sm6225-qmp-ufs-phy')
    for n in ('mmc@4744000','mmc@4784000','ufshc@4804000','phy@4807000',
              'phy@1615000','gpu@5900000','display-subsystem@5e00000',
              'clock-controller@5990000','clock-controller@5f00000'):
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
    print(board, "DT PASS; RAM size is zero by design. DO NOT BOOT without fixups.")
    digest(file)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('out', type=Path, nargs='?')
    p.add_argument('--objects', action='store_true', help='print make targets and exit')
    p.add_argument('--config-only', action='store_true')
    p.add_argument('--image', action='store_true', help='also check the final Image and vmlinux')
    p.add_argument('--dwarf', action='store_true', help='require DWARF5 and gendwarfksyms')
    a = p.parse_args()
    if a.objects:
        print(' '.join(OBJECTS))
        return
    if not a.out:
        p.error("need the Kbuild output directory")
    check_config(a.out, a.dwarf)
    if a.config_only:
        return
    for path in OBJECTS:
        with (a.out/path).open('rb') as f:
            h = f.read(20)
        require(h[:6] == b'\x7fELF\x02\x01' and struct.unpack_from('<HH',h,16) == (1,183),
                'expected ELF64 little-endian AArch64 ET_REL in '+path)
        digest(a.out/path)
    print('ELF PASS', len(OBJECTS), 'AArch64 objects')
    boot = a.out/'arch/arm64/boot'
    for board, number in [('tapas','20022'), ('topaz','30022')]:
        check_board(boot/'dts/qcom'/f'sm6225-xiaomi-{board}-ram.dtb', board, number)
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
