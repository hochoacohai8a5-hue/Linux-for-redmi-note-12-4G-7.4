#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Check ELF modversions against this build; source lists are a separate hint."""
from pathlib import Path
import argparse
import re
import struct
import subprocess
import tempfile


def names(path):
    return {s for line in path.read_text().splitlines()
            if re.fullmatch(r'[A-Za-z_]\w*', s := line.split('#')[0].strip())}


def versions(mod):
    with tempfile.TemporaryDirectory() as temp:
        section = Path(temp)/'versions'
        subprocess.run(['llvm-objcopy', '--dump-section', '__versions='+str(section),
                        str(mod), str(Path(temp)/'discard')], check=True)
        data = section.read_bytes()
    if not data or len(data) % 64:
        raise ValueError('expected arm64 CONFIG_BASIC_MODVERSIONS')
    return {s.split(b'\0',1)[0].decode('ascii'):crc for crc,s in struct.iter_unpack('<Q56s',data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ('common','out','modules'):
        parser.add_argument(key, type=Path)
    a = parser.parse_args()
    root = a.common/'gki/aarch64/symbols'
    qcom = names(root/'qcom')
    union = set().union(*(names(f) for f in root.iterdir() if f.is_file()))
    symbols = {r[1]: int(r[0],16) for line in (a.out/'vmlinux.symvers').read_text().splitlines()
               if len(r := line.split()) >= 3}
    distinct = set()
    drivers = ['pinctrl-sm6225','gcc-sm6225','phy-qcom-qmp-ufs','edt-ft5x06']
    if 'CONFIG_DRM_PANEL_XIAOMI_M7_38_0C_0A=y' in (a.out/'.config').read_text().splitlines():
        drivers += ['dispcc-sm6225', 'gpucc-sm6225', 'panel-xiaomi-m7-38-0c-0a']
    for driver in drivers:
        mod = a.modules/(driver+'.ko')
        with mod.open('rb') as f:
            h = f.read(20)
        if h[:6] != b'\x7fELF\x02\x01' or h[16:20] != struct.pack('<HH',1,183):
            raise SystemExit('wrong ELF type '+mod.name)
        imports = set(subprocess.check_output(['llvm-nm','-u','-j',str(mod)],text=True).splitlines())
        table = versions(mod)
        bad = sorted(name for name in set(table)|imports|{'module_layout'}
                     if name not in table or not table[name] or table[name] != symbols.get(name))
        if bad or not imports:
            raise SystemExit('inconsistent imports '+mod.name+' '+str(bad))
        distinct |= imports
        print(f'{mod.name}: {len(imports)} imports, {len(table)} version records match local vmlinux')
        print('  outside qcom source list:', ', '.join(sorted(imports-qcom)) or 'none')
        print('  outside union of literal source lists:', ', '.join(sorted(imports-union)) or 'none')
    print('Distinct imports', len(distinct))
    print('Distinct outside literal source lists', len(distinct-union))
    print('Source membership is not an ABI check or a release allowlist. Do not install these probes.')


if __name__ == '__main__':
    main()
