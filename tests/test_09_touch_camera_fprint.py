#!/usr/bin/env python3
"""Lane09: touch dual + fingerprint + camera fail-closed.

GREEN: host C test against the real headers + static contract.
RED: each mutant below must break the host test (compile or
assert), proving the guard it removes is actually exercised.
Offline only: no kernel build, no hardware.
"""
import pathlib
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
HEADERS = (
    "drivers/input/touchscreen/rodin-touch-dual.h",
    "drivers/input/touchscreen/goodix-gt9916r.h",
    "drivers/input/touchscreen/focaltech-ft3683g.h",
    "drivers/input/rodin-fingerprint-gate.h",
    "drivers/media/platform/mediatek/mt6899-rodin-camera/"
    "rodin_camera_policy.h",
    "drivers/media/platform/mediatek/mt6899-rodin-camera/"
    "rodin_camera_seq_gate.h",
)
HOST = "tests/host_test_rodin_touch_camera_fprint.c"

# (header, anchor, replacement) -- each removes one guard.
MUTANTS = (
    # shared+vendor identity drift accepted
    (HEADERS[0], "\tif (shared_compat)\n\t\treturn -EINVAL;",
     "\tif (shared_compat)\n\t\treturn 0;"),
    # latched storm becomes retryable defer
    (HEADERS[0], "return -EIO; /* latched: never retryable defer */",
     "return -EPROBE_DEFER;"),
    # exact-shape helper accepts extra cells
    (HEADERS[0], "return len == 4 && val == expected;",
     "return val == expected;"),
    # focal valid frame clears the rate window (storm dodges)
    (HEADERS[2], "\tif (frame_valid) {\n\t\tg->consecutive_invalid = 0;",
     "\tif (frame_valid) {\n\t\tg->window_invalid = 0;\n"
     "\t\tg->consecutive_invalid = 0;"),
    # focal latch needs a 6th episode
    (HEADERS[2], "++g->episodes >= FT3683G_STORM_EPISODES_MAX",
     "++g->episodes > FT3683G_STORM_EPISODES_MAX"),
    # goodix valid header clears the rate window (mixed storm dodges)
    (HEADERS[1], "\tif (header_valid) {\n\t\tg->consecutive_invalid = 0;",
     "\tif (header_valid) {\n\t\tg->window_invalid = 0;\n"
     "\t\tg->consecutive_invalid = 0;"),
    # goodix valid header resets episodes (oscillation never latches)
    (HEADERS[1], "\t\tgt9916r_storm_guard_decay(g, now_ms);\n"
     "\t\treturn GT9916R_STORM_KEEP;",
     "\t\tg->episodes = 0;\n\t\treturn GT9916R_STORM_KEEP;"),
    # focal valid frame resets episodes (oscillation never latches)
    (HEADERS[2], "\t\tft3683g_storm_guard_decay(g, now_ms);\n"
     "\t\treturn FT3683G_STORM_KEEP;",
     "\t\tg->episodes = 0;\n\t\treturn FT3683G_STORM_KEEP;"),
    # goodix NULL guard keeps IRQ instead of latching
    (HEADERS[1], "if (!g || !backoff_ms)\n\t\treturn GT9916R_STORM_LATCH_OFF;",
     "if (!g || !backoff_ms)\n\t\treturn GT9916R_STORM_KEEP;"),
    # fingerprint ambiguous compatible accepted
    (HEADERS[3], "data->wiring_described || data->ambiguous_compatible",
     "data->wiring_described"),
    # camera capture claim accepted / success path
    (HEADERS[4], "if (!data || data->hw_validated || data->capture_claimed)",
     "if (!data)"),
    (HEADERS[4], "\treturn -ENODEV;\n}\n\nstatic inline int rodin_camera_probe_result",
     "\treturn 0;\n}\n\nstatic inline int rodin_camera_probe_result"),
)


def build_and_run(root):
    exe = root / "host09"
    r = subprocess.run(
        ["cc", "-std=c11", "-Wall", "-Wextra", "-Werror", "-O1",
         str(root / HOST), "-o", str(exe)],
        capture_output=True, text=True)
    if r.returncode != 0:
        return r
    return subprocess.run([str(exe)], capture_output=True, text=True)


class HostTest(unittest.TestCase):
    def _stage(self, root):
        for rel in HEADERS + (HOST,):
            dst = root / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / rel, dst)

    def test_green_pristine(self):
        with tempfile.TemporaryDirectory() as d:
            root = pathlib.Path(d)
            self._stage(root)
            r = build_and_run(root)
            print(r.stdout)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertIn("PASS", r.stdout)

    def test_mutants_red(self):
        for rel, anchor, repl in MUTANTS:
            with self.subTest(mutant=anchor[:40]):
                with tempfile.TemporaryDirectory() as d:
                    root = pathlib.Path(d)
                    self._stage(root)
                    p = root / rel
                    txt = p.read_text()
                    self.assertIn(anchor, txt)
                    p.write_text(txt.replace(anchor, repl, 1))
                    r = build_and_run(root)
                    self.assertNotEqual(
                        r.returncode, 0,
                        f"mutant survived: {rel} {anchor!r}")


class StaticContract(unittest.TestCase):
    def read(self, rel):
        return (ROOT / rel).read_text()

    def test_drivers_enforce_dual_contract(self):
        for rel, vendor in (
                ("drivers/input/touchscreen/focaltech-ft3683g.c",
                 "RODIN_TOUCH_FOCALTECH_FT3683G"),
                ("drivers/input/touchscreen/goodix-gt9916r.c",
                 "RODIN_TOUCH_GOODIX_GT9916R")):
            src = self.read(rel)
            self.assertIn('#include "rodin-touch-dual.h"', src)
            self.assertIn(f"rodin_touch_claim_check({vendor}", src)
            self.assertIn("rodin_touch_decide(&gates, &vendor)", src)
            # id_match never asserted from DT presence
            self.assertNotIn("id_match = true", src)
            self.assertNotIn("protocol_ported = true", src)
            for banned in ("spi_write", "spi_read", "spi_sync",
                           "gpiod_", "regulator_enable",
                           "request_irq", "input_register",
                           "request_firmware"):
                self.assertNotIn(banned, src, f"{rel}: {banned}")

    def test_mini_build_copies_dual_header(self):
        mini = self.read("scripts/ci/mini-build.sh")
        # latent entry (focal, 1x: 2x quebra unicidade
        # checkpatch) + cp list = 2 ocorrencias
        self.assertGreaterEqual(
            mini.count("drivers/input/touchscreen/rodin-touch-dual.h"),
            2)

    def test_bindings_disabled_only(self):
        for rel in (
                "Documentation/devicetree/bindings/input/touchscreen/"
                "focaltech,ft3683g.yaml",
                "Documentation/devicetree/bindings/input/touchscreen/"
                "goodix,gt9916r.yaml",
                "Documentation/devicetree/bindings/input/touchscreen/"
                "xiaomi,touch-spi.yaml",
                "Documentation/devicetree/bindings/input/"
                "xiaomi,xiaomi-fp.yaml",
                "Documentation/devicetree/bindings/input/"
                "mediatek,goodix-fp.yaml",
                "Documentation/devicetree/bindings/media/"
                "mediatek,mt6899-rodin-camera.yaml"):
            txt = self.read(rel)
            self.assertIn("const: disabled", txt, rel)
            self.assertNotIn('status = "okay"', txt, rel)
            m = re.search(r"(?m)^required:\n((?:  - .*\n)+)", txt)
            self.assertIsNotNone(m, rel)
            self.assertIn("  - status", m.group(1), rel)
            self.assertIn("unevaluatedProperties: false", txt, rel)
        focal = self.read(
            "Documentation/devicetree/bindings/input/touchscreen/"
            "focaltech,ft3683g.yaml")
        self.assertNotIn('"^goodix,.*$": true', focal)

    def test_dts_still_disabled(self):
        for rel in ("arch/arm64/boot/dts/mediatek/"
                    "mt6899-touch-goodix.dtsi",
                    "arch/arm64/boot/dts/mediatek/"
                    "mt6899-touch-focaltech.dtsi",
                    "arch/arm64/boot/dts/mediatek/"
                    "mt6899-fingerprint.dtsi",
                    "arch/arm64/boot/dts/mediatek/"
                    "mt6899-camera.dtsi"):
            code = re.sub(r"/\*.*?\*/", "", self.read(rel), flags=re.S)
            code = re.sub(r"//[^\n]*", "", code)
            self.assertNotIn('status = "okay"', code, rel)
            self.assertNotIn('status = "ok"', code, rel)
            self.assertIn('status = "disabled"', code, rel)

    def test_configs_off_or_module_only(self):
        self.assertIn("# CONFIG_TOUCHSCREEN_GOODIX_GT9916R is not set",
                      self.read("arch/arm64/configs/"
                                "rodin-73-touch-goodix.config"))
        self.assertIn("# CONFIG_INPUT_RODIN_FINGERPRINT is not set",
                      self.read("arch/arm64/configs/"
                                "rodin-73-fingerprint.config"))
        self.assertIn("# CONFIG_VIDEO_MT6899_RODIN_CAMERA is not set",
                      self.read("arch/arm64/configs/"
                                "rodin-73-camera.config"))
        dual = self.read("arch/arm64/configs/rodin-73-touch-dual.config")
        self.assertIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m", dual)
        self.assertNotIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y", dual)


if __name__ == "__main__":
    unittest.main()
