"""Fonte unica power rodin 7.3: positivo efetivo + negativos.

NAO-FLASHABLE, HW=0. Cada mutacao abaixo tem de FAILar: checker
que so passa no arquivo bom nao prova nada. Base real via
RODIN_CONFIGS (staging) ou arch/arm64/configs do repo (integrado);
seed idem via RODIN_SEED ou configs/rodin-73-power-fonte-unica.config.
"""
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-power-fonte-unica.py"
CONFIGS = pathlib.Path(os.environ.get(
    "RODIN_CONFIGS", ROOT / "arch/arm64/configs"))
SEED = pathlib.Path(os.environ.get(
    "RODIN_SEED", CONFIGS / "rodin-73-power-fonte-unica.config"))


def run(configs, seed=None, effective=True):
    cmd = [sys.executable, str(CHECKER), "--configs", str(configs)]
    if effective:
        cmd += ["--effective", "--seed", str(seed)]
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    return r.returncode, r.stdout + r.stderr


class FonteUnica(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.cfg = pathlib.Path(self.td.name) / "configs"
        shutil.copytree(CONFIGS, self.cfg)
        self.seed = pathlib.Path(self.td.name) / "seed.config"
        shutil.copy(SEED, self.seed)

    def tearDown(self):
        self.td.cleanup()

    def edit(self, name, old, new):
        p = self.cfg / name
        t = p.read_text()
        self.assertIn(old, t, f"{name}: {old}")
        p.write_text(t.replace(old, new, 1))

    def test_efetivo_real_passa(self):
        rc, out = run(self.cfg, self.seed)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS: fonte-unica power", out)

    def test_auditoria_real_falha_com_divergencias_medidas(self):
        # Defconfig cru ainda nao e fonte unica: FAIL nomeando os
        # desvios, nunca PASS com WARN escondendo atuacao.
        rc, out = run(self.cfg, effective=False)
        self.assertEqual(rc, 1, out)
        for sym in ("DEVFREQ_GOV_PERFORMANCE", "DEVFREQ_GOV_POWERSAVE",
                    "RPMSG_VIRTIO", "RPMSG_QCOM_GLINK_RPM",
                    "ARM_MEDIATEK_CPUFREQ_HW", "PM_OPP",
                    "MTK_SCP_MT6899", "MFD_MT6375_RODIN",
                    "THERMAL_GOV_FAIR_SHARE", "MTK_MT6899_LVTS_THERMAL"):
            self.assertIn(sym, out)

    def test_ressurreicao_familia_e_membro_novo_falham(self):
        for sym in ("CHARGER_BQ25985", "REGULATOR_MT6375",
                    "MFD_MT6363", "POWER_RESET_MTK",
                    "THERMAL_GOV_NOVO", "BATTERY_NOVA",
                    "CPU_FREQ_GOV_NOVO"):
            with self.subTest(sym=sym):
                p = self.cfg / "rodin_defconfig"
                orig = p.read_text()
                p.write_text(orig + f"CONFIG_{sym}=m\n")
                rc, out = run(self.cfg, self.seed)
                self.assertEqual(rc, 1, out)
                p.write_text(orig)

    def test_atuacao_conhecida_falha(self):
        for old, new in (
                ("# CONFIG_CPU_THERMAL is not set",
                 "CONFIG_CPU_THERMAL=m"),  # =m tambem registra cooling
                ("# CONFIG_HIBERNATION is not set",
                 "CONFIG_HIBERNATION=y"),
                ("# CONFIG_MTK_SVS is not set", "CONFIG_MTK_SVS=y"),
                ("CONFIG_BATTERY_BQ27XXX=m",
                 "CONFIG_BATTERY_BQ27XXX=y"),  # gauge par quebrado
                ("CONFIG_BATTERY_BQ27XXX_I2C=m\n", "")):
            with self.subTest(new=new):
                p = self.cfg / "rodin_defconfig"
                orig = p.read_text()
                self.edit("rodin_defconfig", old, new)
                rc, out = run(self.cfg, self.seed)
                self.assertEqual(rc, 1, out)
                p.write_text(orig)

    def test_fragmento_conflito_e_divergencia_power_falham(self):
        (self.cfg / "zz-conflito.config").write_text(
            "# CONFIG_CPU_FREQ is not set\n")
        rc, out = run(self.cfg, self.seed)
        self.assertEqual(rc, 1, out)  # ordem de merge nao decide
        (self.cfg / "zz-conflito.config").write_text(
            "CONFIG_CHARGER_BQ25980=m\n")
        rc, out = run(self.cfg, self.seed)
        self.assertEqual(rc, 1, out)

    def test_seed_incompleto_redundante_e_errado_falham(self):
        orig = self.seed.read_text()
        for bad in (orig.replace("CONFIG_PM_OPP=y\n", ""),
                    orig + "CONFIG_CPU_FREQ=y\n",       # redundante
                    orig + "CONFIG_PCI=y\n",            # nao-power
                    orig.replace("CONFIG_PM_OPP=y",
                                 "# CONFIG_PM_OPP is not set"),
                    orig.replace("CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m",
                                 "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=y")):
            with self.subTest(bad=bad[-60:]):
                self.seed.write_text(bad)
                rc, out = run(self.cfg, self.seed)
                self.assertEqual(rc, 1, out)
        self.seed.write_text(orig)

    def test_seed_off_divergencia_power_falha(self):
        self.edit("seed-off.config", "# CONFIG_HIBERNATION is not set",
                  "CONFIG_HIBERNATION=y")
        rc, out = run(self.cfg, self.seed)
        self.assertEqual(rc, 1, out)

    def test_malformado_duplicado_e_ausente_falham(self):
        p = self.cfg / "rodin_defconfig"
        orig = p.read_text()
        for bad in (orig + "CONFIG_BT=false\n",
                    orig + "CONFIG_POWER_SUPPLY=y\n",  # duplicado
                    orig.replace("NAO-FLASHABLE", "FLASHABLE")):
            with self.subTest(bad=bad[-40:]):
                p.write_text(bad)
                rc, out = run(self.cfg, self.seed)
                self.assertEqual(rc, 1, out)
        p.write_text(orig)
        rc, _ = run(self.cfg / "nao-existe", self.seed)
        self.assertEqual(rc, 2)
        rc, _ = run(self.cfg, self.cfg / "nao-existe.config")
        self.assertEqual(rc, 2)


if __name__ == "__main__":
    unittest.main()
