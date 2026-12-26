"""Devfreq estrangeiro: pins off explicitos (NAO-FLASHABLE, HW=0).

Os 10 providers/events devfreq de outro SoC (Kconfig pinado
drivers/devfreq{,/event}) nao tinham pin em defconfig/seed-off/
fragmento, nao estavam no HARD_OFF nem no canonico OFF, e nenhum
checker power era chamado pelo mini-build: CONFIG_*_DEVFREQ=y de
Exynos/Hisi/i.MX/Tegra/RK3399/sun8i passava com 0 erros no
check-rodin-defconfig-power.py. Este teste trava pin exato (linha
inteira, nunca substring/comentario), espelho nos 3 arquivos,
checkers ligados no mini-build e mutacoes FAIL.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
MINI = ROOT / "scripts/ci/mini-build.sh"
FOREIGN = ("ARM_EXYNOS_BUS_DEVFREQ", "ARM_HISI_UNCORE_DEVFREQ",
           "ARM_IMX_BUS_DEVFREQ", "ARM_IMX8M_DDRC_DEVFREQ",
           "ARM_TEGRA_DEVFREQ", "ARM_RK3399_DMC_DEVFREQ",
           "ARM_SUN8I_A33_MBUS_DEVFREQ", "DEVFREQ_EVENT_EXYNOS_NOCP",
           "DEVFREQ_EVENT_EXYNOS_PPMU", "DEVFREQ_EVENT_ROCKCHIP_DFI")
FILES = ("rodin_defconfig", "seed-off.config",
         "rodin-73-power-failclosed.config")


def run(script, *args):
    return subprocess.run([sys.executable, str(ROOT / "scripts" / script),
                           *args], capture_output=True, text=True)


class TestDevfreqEstrangeiroPins(unittest.TestCase):
    def test_pin_off_exato_espelhado(self):
        for name in FILES:
            lines = (CONFIGS / name).read_text().splitlines()
            for sym in FOREIGN:
                pin = f"# CONFIG_{sym} is not set"
                # Linha exata uma vez; substring em comentario nao conta.
                self.assertEqual(lines.count(pin), 1, f"{name} {pin}")
                self.assertNotIn(f"CONFIG_{sym}=y", lines)
                self.assertNotIn(f"CONFIG_{sym}=m", lines)

    def test_checkers_ligados_e_passam(self):
        text = MINI.read_text()
        self.assertIn('python3 "$ROOT/scripts/'
                      'check-rodin-defconfig-power.py"', text)
        self.assertIn('python3 "$ROOT/scripts/'
                      'check-rodin-power-fonte-unica.py" --effective',
                      text)
        self.assertEqual(run("check-rodin-defconfig-power.py")
                         .returncode, 0)
        self.assertEqual(run("check-rodin-power-fonte-unica.py",
                             "--effective").returncode, 0)

    def test_mutacoes_falham(self):
        sym = FOREIGN[0]
        pin = f"# CONFIG_{sym} is not set"
        mutations = (
            # flip no defconfig, remocao do pin, pin virando comentario
            # (substring presente, linha exata ausente), flip no
            # fragmento e flip so no seed-off (espelho quebrado).
            ("rodin_defconfig", pin, f"CONFIG_{sym}=y"),
            ("rodin_defconfig", pin + "\n", ""),
            ("rodin_defconfig", pin, f"# CONFIG_{sym}=y (comentario)"),
            ("rodin-73-power-failclosed.config", pin,
             f"CONFIG_{sym}=m"),
            ("seed-off.config", pin, f"CONFIG_{sym}=y"),
        )
        for name, old, new in mutations:
            with tempfile.TemporaryDirectory() as td:
                cfg = pathlib.Path(td) / "configs"
                shutil.copytree(CONFIGS, cfg)
                path = cfg / name
                text = path.read_text()
                self.assertIn(old, text, name)
                path.write_text(text.replace(old, new, 1))
                rc_dp = run("check-rodin-defconfig-power.py",
                            str(cfg / "rodin_defconfig")).returncode
                rc_fu = run("check-rodin-power-fonte-unica.py",
                            "--effective", "--configs",
                            str(cfg)).returncode
                self.assertTrue(rc_dp != 0 or rc_fu != 0,
                                f"{name}: {old!r} -> {new!r} passou")


if __name__ == "__main__":
    unittest.main()
