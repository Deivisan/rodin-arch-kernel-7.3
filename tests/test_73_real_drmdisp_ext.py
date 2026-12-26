"""Lane1870: DRM display controller estrangeiro off (NAO-FLASHABLE, HW=0).

HDLCD/MALI_DISPLAY/KOMEDA (Arm), HISI_HIBMC/HISI_KIRIN (HiSilicon),
PL111 (Arm) e TIDSS (TI) nao sao o pipeline MT6899: pinados off no
defconfig e espelhados no fragmento display-touch, conferidos pelo
checker existente (parse ancorado, substring em comentario nao vale)
e chamados pelo mini-build. Roda no CI pelo glob tests/test_73_real_*.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check_defconfig_display_touch.py"
CFG = "arch/arm64/configs"
EXT = ("DRM_HDLCD", "DRM_MALI_DISPLAY", "DRM_KOMEDA", "DRM_HISI_HIBMC",
       "DRM_HISI_KIRIN", "DRM_PL111", "DRM_TIDSS")


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=60)


class TestDrmDispExt(unittest.TestCase):
    def test_arvore_real_pass_e_wiring(self):
        r = run(ROOT)
        self.assertEqual(r.returncode, 0, r.stderr)
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check_defconfig_display_touch.py" '
            '--root "$ROOT"', mini.splitlines())

    def _mutant(self, mutate):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / CFG).mkdir(parents=True)
        for name in ("rodin_defconfig", "seed-off.config", "rodin-73-display-touch.config"):
            shutil.copy(ROOT / CFG / name, tmp / CFG / name)
        mutate(tmp)
        r = run(tmp)
        self.assertNotEqual(r.returncode, 0, "mutacao passou: " + r.stdout)
        return r.stderr

    def _edit(self, tmp, name, old, new):
        p = tmp / CFG / name
        t = p.read_text()
        self.assertIn(old, t)
        p.write_text(t.replace(old, new, 1))

    def test_cada_estrangeiro_m_no_defconfig_barra(self):
        for sym in EXT:
            with self.subTest(sym=sym):
                err = self._mutant(lambda tmp, s=sym: self._edit(
                    tmp, "rodin_defconfig",
                    f"# CONFIG_{s} is not set", f"CONFIG_{s}=m"))
                self.assertIn(sym, err)

    def test_sem_espelho_no_fragmento_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin-73-display-touch.config",
            "# CONFIG_DRM_KOMEDA is not set\n", ""))

    def test_pin_falso_em_comentario_barra(self):
        self._mutant(lambda tmp: self._edit(
            tmp, "rodin_defconfig",
            "# CONFIG_DRM_HDLCD is not set",
            "# CONFIG_DRM_HDLCD is not set (comentario)"))


if __name__ == "__main__":
    unittest.main()
