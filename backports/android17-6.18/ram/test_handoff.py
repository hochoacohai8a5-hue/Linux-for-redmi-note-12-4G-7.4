#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Synthetic fixtures only. Their addresses and sizes are not phone measurements."""
import struct
import subprocess
import tempfile
import unittest
from pathlib import Path

from check_handoff import audit


class Bounds(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.image = self.root/'Image'
        head = bytearray(64)
        head[56:60] = b'ARM\x64'
        struct.pack_into('<QQQ', head, 8, 0, 0x2000000, 10)
        self.image.write_bytes(head)
        self.board = self.tree('board', banks='0 0x80000000 0 0')
        self.load = 0x40000000

    def tree(self, name='abl', banks='0 0x40000000 0 0x10000000 0 0x80000000 0 0x10000000',
             board='0x20022', hole='0x89000000', reserve=''):
        text = f"""/dts-v1/;
{reserve}
/ {{
    compatible = "xiaomi,tapas", "qcom,sm6225";
    qcom,msm-id = <518 0x10000>;
    qcom,board-id = <{board} 0>;
    #address-cells = <2>;
    #size-cells = <2>;
    memory@40000000 {{
        device_type = "memory";
        reg = <{banks}>;
    }};
    reserved-memory {{
        #address-cells = <2>;
        #size-cells = <2>;
        ranges;
        memory@{hole[2:]} {{ reg = <0 {hole} 0 0x100000>; no-map; }};
        dynamic {{ size = <0 0x40000>; }};
    }};
}};"""
        path = self.root/(name+'.dtb')
        subprocess.run(['dtc','-I','dts','-O','dtb','-o',str(path)], check=True,
                       input=text, text=True)
        return path

    def check(self, **opts):
        return audit(self.image, self.board, self.tree(**opts), self.load)

    def test_separate_banks(self):
        model, banks, _, runtime = self.check()
        self.assertEqual((model,len(banks),runtime), ('xiaomi,tapas',2,(0x80000000,0x82000000)))

    def test_src_reservation(self):
        with self.assertRaisesRegex(ValueError,'static reservation'):
            self.check(hole='0x40100000')

    def test_bss_reservation(self):
        with self.assertRaisesRegex(ValueError,'static reservation'):
            self.check(hole='0x81f00000')

    def test_memreserve(self):
        with self.assertRaisesRegex(ValueError,'static reservation'):
            self.check(reserve='/memreserve/ 0x81000000 0x20000;')

    def test_missing_bank(self):
        with self.assertRaisesRegex(ValueError,'outside a RAM bank'):
            self.check(banks='0 0x40000000 0 0x10000000')

    def test_placeholder(self):
        with self.assertRaisesRegex(ValueError,'empty'):
            self.check(banks='0 0x80000000 0 0')

    def test_wrong_variant(self):
        with self.assertRaisesRegex(ValueError,'board-id'):
            self.check(board='0x30022')

    def test_overlap(self):
        self.load = 0x80000000
        with self.assertRaisesRegex(ValueError,'relocation overlaps'):
            self.check()

    def test_truncated_input(self):
        self.board.write_bytes(self.board.read_bytes()[:-1])
        with self.assertRaisesRegex(ValueError,'truncated'):
            self.check()


if __name__ == '__main__':
    unittest.main()
