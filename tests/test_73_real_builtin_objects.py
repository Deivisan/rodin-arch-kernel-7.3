#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane42: check-builtin-objects itemiza 21 subsistemas, fail-closed.
Fixture completa PASSA; mutantes (sem clocks, clocks=m, simbolo
ambiguo, System.map vazio) REPROVAM. NAO-FLASHABLE, HW=0.
Roda no runner pelo glob test_73_real_* de run-lane-tests.sh."""
import pathlib, subprocess, sys, tempfile, unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECK = ROOT / "scripts/ci/check-builtin-objects.py"
SYMS = ["__dtb_mt6899_rodin_begin", "clk_mt6899_probe",
        "pinctrl_mt6899_probe", "mt6899_mtu3_probe"]
KOS = ["mtk_dsi_mt6899", "panthor", "focaltech-ft3683g",
       "mt6375-rodin", "mediatek-cpufreq-hw", "nfc-mt6899-rodin"]

def ar(members):
    out = b"!<arch>\n"
    for name in members:
        hdr = f"{name + '/':<16}{0:<12}{0:<6}{0:<6}{0o100644:<8}{0:<10}`\n"
        assert len(hdr) == 60
        out += hdr.encode()
    return out

def fixture(d, syms=SYMS, kos=KOS, builtin=("clk-mt6899.o",)):
    d = pathlib.Path(d)
    (d / "System.map").write_text(
        "".join(f"ffff0000{i:08x} T {s}\n" for i, s in enumerate(syms)))
    for k in kos:
        (d / f"{k}.ko").write_bytes(b"")
    (d / "built-in.a").write_bytes(ar(list(builtin)))
    return d

def run(d):
    return subprocess.run([sys.executable, "-B", str(CHECK), "--out", str(d)],
                          capture_output=True, text=True)

class BuiltinObjects(unittest.TestCase):
    def test_completa_passa_deterministica(self):
        with tempfile.TemporaryDirectory() as t:
            fixture(t)
            r1, r2 = run(t), run(t)
            self.assertEqual(r1.returncode, 0, r1.stdout)
            self.assertEqual(r1.stdout, r2.stdout)  # byte a byte
            self.assertIn("image=4 modulo=6 sem-objeto=11", r1.stdout)
    def test_mutante_sem_clocks(self):
        with tempfile.TemporaryDirectory() as t:
            fixture(t, syms=[s for s in SYMS if "clk_" not in s], builtin=())
            r = run(t); self.assertNotEqual(r.returncode, 0)
            self.assertIn("clocks", r.stdout)
    def test_mutante_clocks_modulo_nao_e_image(self):
        with tempfile.TemporaryDirectory() as t:
            fixture(t, syms=[s for s in SYMS if "clk_" not in s],
                    kos=KOS + ["clk-mt6899"], builtin=())
            r = run(t); self.assertNotEqual(r.returncode, 0)
            self.assertIn("=m nao satisfaz Image", r.stdout)
    def test_mutante_simbolo_ambiguo(self):
        with tempfile.TemporaryDirectory() as t:
            fixture(t, syms=SYMS + ["clk_mt6899_pinctrl_mt6899_x"])
            r = run(t); self.assertNotEqual(r.returncode, 0)
            self.assertIn("ambiguidade", r.stdout)
    def test_mutante_system_map_vazio(self):
        with tempfile.TemporaryDirectory() as t:
            fixture(t); pathlib.Path(t, "System.map").write_text("")
            r = run(t); self.assertNotEqual(r.returncode, 0)
            self.assertIn("System.map ausente/vazio", r.stdout)

if __name__ == "__main__":
    unittest.main()
