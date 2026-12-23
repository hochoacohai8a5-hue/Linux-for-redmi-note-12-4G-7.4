#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Run on a trusted patched worktree. All mutations target temporary DTB copies."""
import argparse
import contextlib
import io
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from verify_bringup import check_board


class Wiring(unittest.TestCase):
    def broken(self, node, prop, values):
        with tempfile.TemporaryDirectory() as tmp:
            src = args.out/'arch/arm64/boot/dts/qcom/sm6225-xiaomi-tapas-display-lab.dtb'
            copy = Path(tmp)/src.name
            shutil.copyfile(src, copy)
            subprocess.run(['fdtput', '-t', 'u', str(copy), node, prop, *values.split()], check=True)
            with self.assertRaisesRegex(SystemExit, prop):
                check_board(copy, 'tapas', '20022', display=True)

    def test_valid_boards(self):
        with contextlib.redirect_stdout(io.StringIO()):
            for model, bid in (('tapas', '20022'), ('topaz', '30022')):
                dt = args.out/f'arch/arm64/boot/dts/qcom/sm6225-xiaomi-{model}-display-lab.dtb'
                check_board(dt, model, bid, display=True)

    def test_lane_swap(self):
        self.broken('/soc@0/display-subsystem@5e00000/dsi@5e94000/ports/port@1/endpoint',
                    'data-lanes', '1 0 2 3')

    def test_broken_return_path(self):
        self.broken('/soc@0/display-subsystem@5e00000/dsi@5e94000/panel@0/port/endpoint',
                    'remote-endpoint', '0')

    def test_missing_rail(self):
        self.broken('/soc@0/display-subsystem@5e00000/dsi@5e94000/panel@0',
                    'vddio-supply', '0')

    def test_storage_enabled(self):
        with tempfile.TemporaryDirectory() as tmp:
            src = args.out/'arch/arm64/boot/dts/qcom/sm6225-xiaomi-topaz-display-lab.dtb'
            copy = Path(tmp)/src.name
            shutil.copyfile(src, copy)
            subprocess.run(['fdtput', '-t', 's', str(copy), '/soc@0/ufshc@4804000',
                            'status', 'okay'], check=True)
            with self.assertRaisesRegex(SystemExit, 'ufshc@4804000 status'):
                check_board(copy, 'topaz', '30022', display=True)


class Backlight(unittest.TestCase):
    def test_read_write_dcs_errors(self):
        # Compile the actual two callbacks with a mock transport. No MMIO or DSI bus.
        panel = args.common/'drivers/gpu/drm/panel/panel-xiaomi-m7-38-0c-0a.c'
        source = panel.read_text()
        start = source.index('static int xiaomi_m7_38_0c_0a_bl_update_status(')
        end = source.index('static const struct backlight_ops', start)
        harness = r"""
typedef unsigned short u16;
struct mipi_dsi_device { unsigned long mode_flags; };
struct backlight_device { struct mipi_dsi_device *dsi; };
#define MIPI_DSI_MODE_LPM (1UL << 11)
#define bl_get_data(bl) ((bl)->dsi)
#define backlight_get_brightness(bl) 307
static int result, calls;
static int mipi_dsi_dcs_set_display_brightness_large(struct mipi_dsi_device *d, u16 v)
{
    if (v != 307 || d->mode_flags != 17)
        __builtin_trap();
    calls++;
    return result;
}
static int mipi_dsi_dcs_get_display_brightness_large(struct mipi_dsi_device *d, u16 *v)
{
    if (d->mode_flags != 17)
        __builtin_trap();
    calls++;
    if (result >= 0)
        *v = 2047;
    return result;
}
""" + source[start:end] + r"""
int main(void)
{
    for (int lpm = 0; lpm < 2; ++lpm) {
        unsigned long flags = 17 | (lpm ? MIPI_DSI_MODE_LPM : 0);
        struct mipi_dsi_device d = { flags };
        struct backlight_device b = { &d };
        for (int failed = 0; failed < 2; ++failed) {
            result = failed ? -5 : 0;
            if (xiaomi_m7_38_0c_0a_bl_update_status(&b) != result || d.mode_flags != flags)
                return 1;
            if (xiaomi_m7_38_0c_0a_bl_get_brightness(&b) != (failed ? -5 : 2047)
                || d.mode_flags != flags)
                return 2;
        }
    }
    return calls != 8;
}
"""
        with tempfile.TemporaryDirectory() as tmp:
            binary = str(Path(tmp)/'backlight')
            subprocess.run(['clang', '-std=c11', '-Wall', '-Werror', '-x', 'c',
                            '-', '-o', binary], input=harness, text=True, check=True)
            subprocess.run([binary], check=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('common', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    unittest.main(argv=['test_display.py'], verbosity=2)
