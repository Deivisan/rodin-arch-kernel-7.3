#!/usr/bin/env python3
"""Drift defconfig/seed/fragmentos + pin GPU fail-closed (noite-0400).

NAO-FLASHABLE, HW=0. A base real ja espelha (2044 simbolos, seed
byte-identico ao gerado, 55 fragmentos); o furo era drift por
delecao consistente e allowlist fragmento-only sem arquivo canonico
-- ambos passavam no regen. Anti-Skipped: arquivo ausente = FAIL.
"""
import importlib.util
import pathlib
import shutil
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
SCRIPT = ROOT / "scripts/regen-rodin-defconfig.py"


def load_regen():
    assert SCRIPT.is_file(), f"ausente: {SCRIPT}"
    spec = importlib.util.spec_from_file_location("regen", SCRIPT)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class TestRegenDrift(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.regen = load_regen()
        for name in ("rodin_defconfig", "seed-off.config",
                     "rodin-73-display-touch.config",
                     "rodin-73-modem-ccci-skeleton.config"):
            assert (CFG / name).is_file(), f"espelho ausente: {name}"

    def audit_mutant(self, mutate):
        with tempfile.TemporaryDirectory() as td:
            dst = pathlib.Path(td)
            shutil.copytree(CFG, dst / "arch/arm64/configs")
            mutate(dst / "arch/arm64/configs")
            findings, _, _ = self.regen.audit(dst)
            return findings

    def test_base_real_sem_drift(self):
        findings, stats, generated = self.regen.audit(ROOT)
        self.assertEqual(findings, [])
        self.assertEqual(stats["defconfig_syms"], 2080)  # +2 pins off ff917a2
        self.assertEqual(stats["fragments"], 64)
        self.assertEqual(
            generated, (CFG / "seed-off.config").read_text())

    def test_pin_gpu_presente(self):
        text = (CFG / "rodin_defconfig").read_text()
        self.assertIn("\nCONFIG_DRM_PANTHOR=m\n", text)
        self.assertIn("\n# CONFIG_DRM_PANFROST is not set\n", text)
        self.assertNotIn("CONFIG_DRM_PANTHOR=y", text)
        self.assertNotIn("CONFIG_DRM_PANFROST=m", text)

    def test_delecao_consistente_gpu_pega(self):
        def mutate(cfg):
            for name in ("rodin_defconfig", "seed-off.config",
                         "rodin-73-display-touch.config"):
                p = cfg / name
                p.write_text("".join(
                    line for line in
                    p.read_text().splitlines(keepends=True)
                    if "CONFIG_DRM_PANTHOR" not in line
                    and "CONFIG_DRM_PANFROST" not in line))
            entries = self.regen.parse(
                (cfg / "rodin_defconfig").read_text(),
                "rodin_defconfig", [])
            (cfg / "seed-off.config").write_text(
                self.regen.render_seed(entries))
        findings = self.audit_mutant(mutate)
        self.assertTrue(any("CONFIG_DRM_PANTHOR" in f
                            for f in findings), findings)

    # PINNED_OFF de check-rodin-defconfig-regen.py: REQUIRED_PINS
    # do regen tem de exigir os mesmos 10 =n (noite-0512/08).
    PINNED_OFF = (
        "CONFIG_RODIN_MT6899_GPU",
        "CONFIG_INPUT_RODIN_FINGERPRINT",
        "CONFIG_RODIN_CONNSYS_NMEA",
        "CONFIG_SND_SOC_AW882XX_AMP_RODIN",
        "CONFIG_SND_SOC_MT6899_MT6363_RODIN",
        "CONFIG_SND_SOC_MT6368_CODEC_RODIN",
        "CONFIG_DRM_MEDIATEK_DISP_DSC_MT6899",
        "CONFIG_RODIN_MT6899_SENSORS",
        "CONFIG_RODIN_MT6899_USB",
        "CONFIG_SCSI_UFS_MT6899_GATE",
    )

    def test_pinned_off_required_e_presente(self):
        text = (CFG / "rodin_defconfig").read_text()
        for sym in self.PINNED_OFF:
            with self.subTest(sym=sym):
                self.assertEqual(
                    self.regen.REQUIRED_PINS.get(sym), "n")
                self.assertIn(f"\n# {sym} is not set\n", text)

    def test_delecao_consistente_pinned_off_pega(self):
        for sym in self.PINNED_OFF:
            with self.subTest(sym=sym):
                def mutate(cfg, sym=sym):
                    names = ["rodin_defconfig", "seed-off.config"]
                    names += sorted(
                        p.name for p in cfg.glob("rodin-73-*.config"))
                    for name in names:
                        p = cfg / name
                        p.write_text("".join(
                            line for line in
                            p.read_text().splitlines(keepends=True)
                            if sym not in line))
                    entries = self.regen.parse(
                        (cfg / "rodin_defconfig").read_text(),
                        "rodin_defconfig", [])
                    (cfg / "seed-off.config").write_text(
                        self.regen.render_seed(entries))
                findings = self.audit_mutant(mutate)
                self.assertTrue(
                    any(sym in f and "pin fail-closed" in f
                        for f in findings), findings)

    def test_allowlist_fora_do_canon_pega(self):
        def mutate(cfg):
            with open(cfg / "rodin-73-usb.config", "a") as fh:
                fh.write("# CONFIG_MTK_CCCI_MT6899 is not set\n")
        findings = self.audit_mutant(mutate)
        self.assertTrue(any("fora do canon" in f
                            for f in findings), findings)

    def test_allowlist_sumida_pega(self):
        def mutate(cfg):
            p = cfg / "rodin-73-modem-ccci-skeleton.config"
            p.write_text("".join(
                line for line in p.read_text().splitlines(keepends=True)
                if "CONFIG_MTK_CCCI_MT6899" not in line))
        findings = self.audit_mutant(mutate)
        self.assertTrue(any("sumiu do fragmento" in f
                            for f in findings), findings)


    def test_quase_not_set_pega(self):
        def mutate(cfg):
            with open(cfg / "rodin-73-usb.config", "a") as fh:
                fh.write("# CONFIG_INPUT is not set \n")
        findings = self.audit_mutant(mutate)
        self.assertTrue(any("quase-not-set" in f for f in findings),
                        findings)

    def test_fonte_desconhecida_pega(self):
        def mutate(cfg):
            (cfg / "extra.config").write_text(
                "# CONFIG_INPUT is not set\n")
        findings = self.audit_mutant(mutate)
        self.assertTrue(
            any("fonte-desconhecida" in f for f in findings),
            findings)


if __name__ == "__main__":
    unittest.main()
