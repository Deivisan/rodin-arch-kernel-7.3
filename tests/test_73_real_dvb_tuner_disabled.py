#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Lane1869: DVB/tuner estrangeiro fail-closed (NAO-FLASHABLE, HW=0)."""
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-dvb-tuner-disabled.py"
CORE = ("MEDIA_DIGITAL_TV_SUPPORT", "MEDIA_ANALOG_TV_SUPPORT", "MEDIA_TUNER",
        "DVB_CORE", "DVB_NET", "DVB_USB", "DVB_USB_V2")
OFFS = "".join(f"# CONFIG_{s} is not set\n" for s in CORE)


def build_tree(base):
    cfg = base / "arch/arm64/configs"
    dts = base / "arch/arm64/boot/dts/mediatek"
    cfg.mkdir(parents=True)
    dts.mkdir(parents=True)
    (cfg / "rodin_defconfig").write_text(OFFS)
    (cfg / "seed-off.config").write_text(OFFS)
    (cfg / "rodin-73-dvb-tuner.config").write_text(OFFS)
    (dts / "mt6899-rodin.dts").write_text('/dts-v1/;\n/ { model = "rodin"; };\n')
    return base


def run(root):
    return subprocess.run([sys.executable, str(CHECKER), "--root", str(root)],
                          capture_output=True, text=True)


class DvbTunerDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        build_tree(self.tmp)

    def test_positivo_sintetico_e_real(self):
        self.assertEqual(run(self.tmp).returncode, 0)
        if (ROOT / "arch/arm64/configs/rodin_defconfig").is_file():
            self.assertEqual(run(ROOT).returncode, 0, run(ROOT).stderr)

    def test_dvb_core_ligado_em_fragmento(self):
        p = self.tmp / "arch/arm64/configs/rodin-73-outro.config"
        p.write_text("CONFIG_DVB_CORE=y\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_tuner_ligado_no_defconfig(self):
        p = self.tmp / "arch/arm64/configs/rodin_defconfig"
        p.write_text(p.read_text() + "CONFIG_TUNER_XC2028=m\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_off_removido_e_comentario_nao_conta(self):
        p = self.tmp / "arch/arm64/configs/seed-off.config"
        p.write_text(p.read_text().replace(
            "# CONFIG_DVB_CORE is not set\n",
            "# nota: CONFIG_DVB_CORE is not set aqui nao e pin\n"))
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_off_duplicado(self):
        p = self.tmp / "arch/arm64/configs/rodin-73-dvb-tuner.config"
        p.write_text(p.read_text() + "# CONFIG_DVB_NET is not set\n")
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_no_dvb_no_dts(self):
        p = self.tmp / "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
        p.write_text(p.read_text() +
                     '/ { tuner@60 { compatible = "vendor,dvb-tuner"; }; };\n')
        self.assertEqual(run(self.tmp).returncode, 2)

    def test_fragmento_ausente(self):
        (self.tmp / "arch/arm64/configs/rodin-73-dvb-tuner.config").unlink()
        self.assertEqual(run(self.tmp).returncode, 2)


if __name__ == "__main__":
    unittest.main()
