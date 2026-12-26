"""Fbdev legado estrangeiro off no rodin 7.3 (NAO-FLASHABLE, HW=0).

FB/FB_EFI/LOGO vinham =y do seed generico: FB_EFI exige GOP EFI que o
LK (atag,videolfb, nao descrito no DTS) nao fornece, VT=y e
console virtual sem fbcon e o caminho de display e DRM. Pin explicito nas tres fontes + checker
chamado no mini-build; familia FB_*/FRAMEBUFFER_* ligada = FAIL.
"""
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
SOURCES = ("rodin_defconfig", "seed-off.config",
           "rodin-73-display-touch.config")
PINS = ("FB", "FB_EFI", "LOGO")
SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.*)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def parse(text):
    out = {}
    for line in text.splitlines():
        m = SET_RE.match(line) or OFF_RE.match(line)
        if m:
            out.setdefault(m.group(1), []).append(
                m.group(2) if SET_RE.match(line) else "n")
    return out


class TestFbdevDisabled(unittest.TestCase):
    def test_pins_off_nas_tres_fontes(self):
        for name in SOURCES:
            cfg = parse((CFG / name).read_text())
            for sym in PINS:
                self.assertEqual(cfg.get(sym), ["n"], f"{name} {sym}")
            for sym, vals in cfg.items():
                if sym.startswith(("FB_", "FRAMEBUFFER")):
                    self.assertNotIn("y", vals, f"{name} {sym}")
                    self.assertNotIn("m", vals, f"{name} {sym}")

    def test_checker_chamado_no_mini_build(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check_defconfig_display_touch.py", mini)

    def run_checker(self, mutate):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            dst = root / "arch/arm64/configs"
            dst.mkdir(parents=True)
            for name in SOURCES:
                shutil.copy(CFG / name, dst / name)
            mutate(dst / "rodin_defconfig")
            return subprocess.run(
                [sys.executable,
                 str(ROOT / "scripts/check_defconfig_display_touch.py"),
                 "--root", str(root)],
                capture_output=True, text=True).returncode

    def test_checker_aceita_base_e_reprova_mutacoes(self):
        self.assertEqual(self.run_checker(lambda p: None), 0)
        def add_fb_simple(p):
            p.write_text(p.read_text() + "CONFIG_FB_SIMPLE=y\n")
        self.assertNotEqual(self.run_checker(add_fb_simple), 0)
        def religa_fb(p):
            p.write_text(p.read_text().replace(
                "# CONFIG_FB is not set", "CONFIG_FB=y"))
        self.assertNotEqual(self.run_checker(religa_fb), 0)
        def pin_em_comentario(p):
            p.write_text(p.read_text().replace(
                "# CONFIG_FB is not set", "# pin: CONFIG_FB is not set"))
        self.assertNotEqual(self.run_checker(pin_em_comentario), 0)


if __name__ == "__main__":
    unittest.main()
