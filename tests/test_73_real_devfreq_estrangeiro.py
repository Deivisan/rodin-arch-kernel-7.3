"""Devfreq estrangeiro residual (NAO-FLASHABLE, HW=0).

DRM_LIMA/PANFROST/PANTHOR=m selecionam PM_DEVFREQ=y e
DEVFREQ_GOV_SIMPLE_ONDEMAND=m no Kconfig pinado; sem pin explicito
isso ligava invisivel (ausente de defconfig/fragmentos/checker) e o
mini-build nunca chamava o checker fonte-unica nem negava provider
devfreq de outro SoC no .config. Este teste trava as tres pontas.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-power-fonte-unica.py"
MINI = ROOT / "scripts/ci/mini-build.sh"
FOREIGN = ("CONFIG_ARM_EXYNOS_BUS_DEVFREQ", "CONFIG_ARM_HISI_UNCORE_DEVFREQ",
           "CONFIG_ARM_IMX_BUS_DEVFREQ", "CONFIG_ARM_IMX8M_DDRC_DEVFREQ",
           "CONFIG_ARM_TEGRA_DEVFREQ", "CONFIG_ARM_RK3399_DMC_DEVFREQ",
           "CONFIG_ARM_SUN8I_A33_MBUS_DEVFREQ",
           "CONFIG_DEVFREQ_EVENT_EXYNOS_NOCP",
           "CONFIG_DEVFREQ_EVENT_EXYNOS_PPMU",
           "CONFIG_DEVFREQ_EVENT_ROCKCHIP_DFI")


def run_checker(configs):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--effective",
         "--configs", str(configs)],
        capture_output=True, text=True)


class TestDevfreqEstrangeiro(unittest.TestCase):
    def test_pin_explicito_defconfig_e_seed_off(self):
        for name in ("rodin_defconfig", "seed-off.config"):
            lines = (CONFIGS / name).read_text().splitlines()
            # Linha exata, nao substring em comentario.
            self.assertIn("CONFIG_PM_DEVFREQ=y", lines, name)
            self.assertIn("CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=m",
                          lines, name)
            self.assertEqual(
                lines.count("CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=m"),
                1, name)
        defconfig = (CONFIGS / "rodin_defconfig").read_text().splitlines()
        for sym in ("# CONFIG_DRM_LIMA is not set",
                    "# CONFIG_DRM_PANFROST is not set",
                    "CONFIG_DRM_PANTHOR=m"):
            self.assertIn(sym, defconfig)

    def test_checker_effective_passa_e_negativos_falham(self):
        r = run_checker(CONFIGS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        mutations = (
            ("rodin_defconfig", "CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=m\n",
             ""),
            ("rodin_defconfig", "CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=m",
             "CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=y"),
            ("seed-off.config", "CONFIG_PM_DEVFREQ=y\n", ""),
            ("rodin_defconfig", "CONFIG_PM_DEVFREQ=y",
             "CONFIG_PM_DEVFREQ=y\nCONFIG_ARM_EXYNOS_BUS_DEVFREQ=y"),
            ("rodin_defconfig", "CONFIG_PM_DEVFREQ=y",
             "CONFIG_PM_DEVFREQ=y\nCONFIG_DEVFREQ_EVENT_ROCKCHIP_DFI=m"),
        )
        for name, old, new in mutations:
            with tempfile.TemporaryDirectory() as td:
                cfg = pathlib.Path(td) / "configs"
                shutil.copytree(CONFIGS, cfg)
                path = cfg / name
                text = path.read_text()
                self.assertIn(old, text, name)
                path.write_text(text.replace(old, new, 1))
                rc = run_checker(cfg).returncode
                self.assertNotEqual(rc, 0, f"{name}: {old!r} -> {new!r}")

    def test_mini_build_chama_checker_e_nega_estrangeiro(self):
        text = MINI.read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-power-fonte-unica.py"'
            " --effective", text)
        for sym in FOREIGN:
            self.assertIn(sym, text)
        self.assertIn('grep -qxE "$sym=[ym]" "$OUT/.config"', text)


if __name__ == "__main__":
    unittest.main()
