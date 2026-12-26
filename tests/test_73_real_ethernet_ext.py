"""Ethernet/PHY estrangeiros off: PASS real + negativos (HW=0).

Roda o checker na arvore real e em copias mutadas: religar driver,
apagar pin, pin falso em comentario, fragmento ligando, duplicado e
tirar a chamada do mini-build tem que FAIL (nunca PASS silencioso).
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-ethernet-ext-disabled.py"


def run(root):
    return subprocess.run(
        [sys.executable, "-B", str(CHECKER), "--root", str(root)],
        capture_output=True, text=True, timeout=30)


class TestEthernetExt(unittest.TestCase):
    def test_arvore_real_pass(self):
        res = run(ROOT)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("51 pins off", res.stdout)

    def _mutada(self, mutate):
        tmp = pathlib.Path(tempfile.mkdtemp(prefix="eth-ext-"))
        self.addCleanup(shutil.rmtree, tmp, True)
        cfg = tmp / "arch/arm64/configs"
        cfg.mkdir(parents=True)
        for src in (ROOT / "arch/arm64/configs").glob("*.config"):
            shutil.copy(src, cfg / src.name)
        shutil.copy(ROOT / "arch/arm64/configs/rodin_defconfig",
                    cfg / "rodin_defconfig")
        mini = tmp / "scripts/ci"
        mini.mkdir(parents=True)
        shutil.copy(ROOT / "scripts/ci/mini-build.sh",
                    mini / "mini-build.sh")
        mutate(tmp)
        return run(tmp)

    def _troca(self, tmp, rel, velho, novo):
        path = tmp / rel
        text = path.read_text()
        self.assertIn(velho, text)
        path.write_text(text.replace(velho, novo, 1))

    def test_religar_r8169_fail(self):
        res = self._mutada(lambda t: self._troca(
            t, "arch/arm64/configs/rodin_defconfig",
            "# CONFIG_R8169 is not set", "CONFIG_R8169=m"))
        self.assertNotEqual(res.returncode, 0, res.stdout)

    def test_apagar_pin_ethernet_fail(self):
        res = self._mutada(lambda t: self._troca(
            t, "arch/arm64/configs/seed-off.config",
            "# CONFIG_ETHERNET is not set\n", ""))
        self.assertNotEqual(res.returncode, 0, res.stdout)

    def test_pin_falso_em_comentario_fail(self):
        res = self._mutada(lambda t: self._troca(
            t, "arch/arm64/configs/rodin_defconfig",
            "# CONFIG_ETHERNET is not set",
            "# nota: CONFIG_ETHERNET is not set (substring)"))
        self.assertNotEqual(res.returncode, 0, res.stdout)

    def test_fragmento_ligando_stmmac_fail(self):
        def mut(tmp):
            frag = tmp / "arch/arm64/configs/rodin-73-usb.config"
            frag.write_text(frag.read_text() + "CONFIG_STMMAC_ETH=m\n")
        self.assertNotEqual(self._mutada(mut).returncode, 0)

    def test_pin_duplicado_fail(self):
        def mut(tmp):
            path = tmp / "arch/arm64/configs/rodin_defconfig"
            path.write_text(path.read_text()
                            + "# CONFIG_ETHERNET is not set\n")
        self.assertNotEqual(self._mutada(mut).returncode, 0)

    def test_sem_chamada_no_mini_build_fail(self):
        res = self._mutada(lambda t: self._troca(
            t, "scripts/ci/mini-build.sh",
            "check-rodin-ethernet-ext-disabled.py", "checker-removido.py"))
        self.assertNotEqual(res.returncode, 0, res.stdout)


if __name__ == "__main__":
    unittest.main()
