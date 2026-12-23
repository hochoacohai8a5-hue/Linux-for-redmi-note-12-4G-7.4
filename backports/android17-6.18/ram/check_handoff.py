#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Read-only range audit for a trusted, final ABL FDT and the pinned shim layout.

Never writes a DT, packs a boot image or approves a device boot. A loader that
discards x0 still has to transfer the validated banks and reservations.
"""
import argparse
import struct
from pathlib import Path

import libfdt

KERNEL_OFFSET = 0x200000
DTB_OFFSET = 0x2000
DEST = 0x80000000
LIMIT = 1 << 64
QUIET = libfdt.QUIET_NOTFOUND


def need(ok, why):
    if not ok:
        raise ValueError(why)


def dtb(path):
    need(path.is_file() and 40 <= path.stat().st_size <= 2**21, 'expected one DTB, 40 B to 2 MiB')
    data = bytearray(path.read_bytes())
    need(int.from_bytes(data[4:8], 'big') == len(data), 'trailing or truncated DTB data')
    need(libfdt.fdt_check_full(data, len(data)) == 0, 'invalid FDT structure')
    return libfdt.Fdt(data)


def interval(base, length):
    need(0 <= base < LIMIT and 0 < length <= LIMIT-base, 'invalid, empty or overflowing range')
    return base, base+length


def overlaps(a, b):
    return max(a[0], b[0]) < min(a[1], b[1])


def children(f, parent):
    child = f.first_subnode(parent, QUIET)
    while child >= 0:
        status = f.getprop(child, 'status', QUIET)
        if status == -libfdt.FDT_ERR_NOTFOUND or status is None or bytes(status) in (b'ok\0', b'okay\0'):
            yield child
        child = f.next_subnode(child, QUIET)


def widths(f, parent):
    a, s = (f.getprop(parent, name).as_uint32() for name in ('#address-cells', '#size-cells'))
    need(a in (1, 2) and s in (1, 2), 'unsupported address or size width')
    return a*4, s*4


def ranges(f, node, width):
    a, s = width
    reg = f.getprop(node, 'reg')
    need(reg and len(reg) % (a+s) == 0, 'incomplete reg tuple')
    for i in range(0, len(reg), a+s):
        yield interval(int.from_bytes(reg[i:i+a], 'big'),
                       int.from_bytes(reg[i+a:i+a+s], 'big'))


def memory(f):
    banks = []
    for node in children(f, 0):
        if f.getprop(node, 'device_type', QUIET) == b'memory\0':
            need(not f.hasprop(node, 'linux,usable-memory'), 'restricted memory node needs review')
            banks.extend(ranges(f, node, widths(f, 0)))
    chosen = f.path_offset('/chosen', QUIET)
    if chosen >= 0:
        for key in ('linux,usable-memory-range','linux,elfcorehdr'):
            need(not f.hasprop(chosen, key), key+' needs review')
    banks.sort()
    need(banks and all(a[1] <= b[0] for a,b in zip(banks, banks[1:])),
         'missing or overlapping RAM banks')
    return banks


def reserved(f):
    result = [interval(*f.get_mem_rsv(i)) for i in range(f.num_mem_rsv())]
    node = f.path_offset('/reserved-memory')
    need(bytes(f.getprop(node, 'ranges')) == b'', 'translated reservations need review')
    for child in children(f, node):
        if f.hasprop(child, 'reg'):
            result.extend(ranges(f, child, widths(f, node)))
        else:
            need(f.hasprop(child, 'size'), 'reserved-memory child without reg or size')
            # Dynamic reservations have no fixed address before Linux allocates them.
    return result


def audit(image, board, abl, load):
    need(image.is_file(), 'use an uncompressed Image')
    with image.open('rb') as stream:
        head = stream.read(64)
    need(head[56:60] == b'ARM\x64', 'bad arm64 Image magic')
    offset, size, flags = struct.unpack_from('<QQQ', head, 8)
    length = image.stat().st_size
    need(offset == 0 and size >= length and (flags & 15) == 10, 'unexpected arm64 Image layout')
    src, target = dtb(abl), dtb(board)
    compatible = target.getprop(0, 'compatible').as_stringlist()
    names = {'xiaomi,tapas': 0x20022, 'xiaomi,topaz': 0x30022}
    need(compatible and compatible[0] in names and 'qcom,sm6225' in compatible, 'unknown target')
    for key, expected in [('qcom,msm-id',[518,0x10000]), ('qcom,board-id',[names[compatible[0]],0])]:
        for tree in (src, target):
            need(tree.getprop(0, key).as_uint32_list() == expected, key+' missing or ambiguous')
    need(DTB_OFFSET + board.stat().st_size <= KERNEL_OFFSET, 'board DTB exceeds shim slot')
    need(load >= 0 and load % 0x200000 == 0, 'supply a measured 2 MiB aligned shim base')
    banks = memory(src)
    holes = reserved(src)+reserved(target)
    packed = interval(load, (KERNEL_OFFSET+length+4095) & ~4095)
    runtime = interval(DEST, size)
    need(not overlaps(packed,runtime), 'primary relocation overlaps source; no alternate assumed')
    for name, region in [('shim+DTB+Image',packed), ('Image+BSS',runtime)]:
        need(any(lo <= region[0] and region[1] <= hi for lo,hi in banks), name+' outside a RAM bank')
        need(not any(overlaps(region,hole) for hole in holes), name+' hits a static reservation')
    return compatible[0], banks, packed, runtime


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ('image','board','abl'):
        parser.add_argument(arg, type=Path)
    parser.add_argument('--load', required=True, type=lambda s:int(s,0),
                        help='measured address of shim, not the kernel destination')
    args = parser.parse_args()
    try:
        model, banks, packed, runtime = audit(**vars(args))
    except (OSError, ValueError, TypeError, struct.error, libfdt.FdtException) as exc:
        parser.exit(2, 'BLOCK: '+str(exc)+'\n')
    print(model, len(banks), 'RAM banks; static ranges only')
    for label, (lo, hi) in [('payload',packed),('runtime',runtime)]:
        print(label, f'[{lo:#x}, {hi:#x})')
    print('DO NOT BOOT. Memory fixups, complete reservations, extra initramfs,')
    print('loader allocations, framebuffer, power rails and board identity require review.')


if __name__ == '__main__':
    main()
