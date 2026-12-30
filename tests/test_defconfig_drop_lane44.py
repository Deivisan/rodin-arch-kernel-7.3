"""Lane44: drop silencioso de defconfig reprova. NAO-FLASHABLE HW=0.

Rodar: python3 -m unittest tests.test_defconfig_drop_lane44 -v
"""
import importlib.util
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve()
CHECKER = HERE.parents[1] / "scripts/check-rodin-defconfig-drop.py"
spec = importlib.util.spec_from_file_location("drop", CHECKER)
drop = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drop)

SEED = ("# NAO-FLASHABLE HW=0\nCONFIG_ARCH_MEDIATEK=y\n"
        "CONFIG_INPUT=m\n# CONFIG_KGDB is not set\n")


class TestDrop(unittest.TestCase):
    def test_limpo_passa(self):
        findings, _, _ = drop.audit(SEED, resolved_text=SEED)
        self.assertEqual(findings, set())

    def test_inexistente_dropado_nomeado(self):
        findings, _, _ = drop.audit(
            SEED + "CONFIG_SIMBOLO_INEXISTENTE_XYZ=y\n",
            resolved_text=SEED)
        self.assertIn(
            "ROUNDTRIP-DROP:SIMBOLO_INEXISTENTE_XYZ:seed=y,other=absent",
            findings)

    def test_dep_insatisfeita_e_m_forcado_y(self):
        resolved = SEED.replace("CONFIG_ARCH_MEDIATEK=y",
                                "# CONFIG_ARCH_MEDIATEK is not set")
        findings, _, _ = drop.audit(SEED, resolved_text=resolved)
        self.assertTrue(any("ARCH_MEDIATEK" in f for f in findings))
        resolved = SEED.replace("CONFIG_INPUT=m", "CONFIG_INPUT=y")
        findings, _, _ = drop.audit(SEED, resolved_text=resolved)
        self.assertIn("ROUNDTRIP-DROP:INPUT:seed=m,other=y", findings)

    def test_savedefconfig_drop_e_extra(self):
        findings, _, _ = drop.audit(
            SEED, savedefconfig_text=SEED.replace("CONFIG_INPUT=m\n", ""))
        self.assertIn("SAVEDEFCONFIG-DROP:INPUT:seed=m,other=absent",
                      findings)
        findings, _, _ = drop.audit(
            SEED, savedefconfig_text=SEED + "CONFIG_TTY=y\n")
        self.assertIn("SAVEDEFCONFIG-EXTRA:TTY=y", findings)

    def test_sem_prova_e_allowlist_ratchet(self):
        findings, _, _ = drop.audit(SEED)
        self.assertIn("RESOLVED-REQUIRED-MISSING@defconfig", findings)
        findings, _, _ = drop.audit(
            SEED, resolved_text=SEED,
            allow={"INPUT": "motivo longo o bastante aqui"})
        self.assertIn("ALLOW-DROP-STALE:INPUT", findings)
        findings, allowed, _ = drop.audit(
            SEED,
            resolved_text=SEED.replace("CONFIG_INPUT=m",
                                       "CONFIG_INPUT=y"),
            allow={"INPUT": "select forca =y, provado no mini-build"})
        self.assertEqual(findings, set())
        self.assertTrue(any("ALLOW-DROP:ROUNDTRIP:INPUT" in a
                            for a in allowed))

    def test_self_test_cli(self):
        r = subprocess.run([sys.executable, str(CHECKER), "--self-test"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("14/14", r.stdout)


if __name__ == "__main__":
    unittest.main()
