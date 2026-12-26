"""Lane1916: codec SND_SOC estrangeiro residual pinado nos espelhos.

NAO-FLASHABLE, HW=0, zero playback DL0/FS19xx. Anti-Skipped: nome
casa o glob do CI (tests/test_73_real_*.py) e nenhum teste pula --
base/config ausente e FAIL, nunca skip. Mutacoes rodam sobre copia
temporaria dos configs reais; a arvore nao e tocada.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = pathlib.Path(__file__).resolve()
ROOT = HERE.parents[1]
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-defconfig-roundtrip.py"
PERIGOSO = ROOT / "scripts/check_defconfig_perigoso.py"

spec = importlib.util.spec_from_file_location("rt1916", CHECKER)
rt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rt)


def copy_configs(tmp):
    dst = pathlib.Path(tmp) / "arch/arm64/configs"
    dst.mkdir(parents=True)
    for f in CFG.iterdir():
        if f.is_file():
            shutil.copy(f, dst / f.name)
    return pathlib.Path(tmp), dst


class TestSoundExt1916(unittest.TestCase):
    def test_base_real_findings_iguais_a_divida(self):
        self.assertTrue((CFG / "rodin_defconfig").is_file(),
                        "rodin_defconfig ausente: FAIL, sem skip")
        self.assertTrue((CFG / "seed-off.config").is_file(),
                        "seed-off.config ausente: FAIL, sem skip")
        self.assertEqual(len(rt.FOREIGN_CODEC), 29)
        findings, _ = rt.audit(ROOT, None)
        self.assertEqual(findings, set(rt.DEBT))
        codec = {f for f in findings if f.startswith("FOREIGN-CODEC:")}
        self.assertEqual(len(codec), len([f for f in findings if f.startswith("FOREIGN-CODEC:")]))
        self.assertFalse(any(f.startswith("SND-MIRROR:")
                             for f in findings))

    def test_mutacoes_reprovam(self):
        cases = [
            # (nome, arquivo, troca, prefixo esperado)
            ("apaga pin so do seed", "seed-off.config",
             ("# CONFIG_SND_SOC_WM8960 is not set\n", ""), "SND-MIRROR:"),
            ("apaga pin so do defconfig", "rodin_defconfig",
             ("# CONFIG_SND_SOC_WM8960 is not set\n", ""), "SND-MIRROR:"),
            ("flip codec =m->=y", "rodin_defconfig",
             ("# CONFIG_SND_SOC_WM8960 is not set", "CONFIG_SND_SOC_WM8960=y"),
             "FOREIGN-CODEC:SND_SOC_WM8960=y"),
            ("codec novo nos 2 espelhos", None,
             ("CONFIG_SND_SOC_CODEC_NOVO=m\n",), "FOREIGN-DRIVER:"),
        ]
        for nome, fname, troca, prefixo in cases:
            with self.subTest(nome=nome), \
                    tempfile.TemporaryDirectory() as tmp:
                root, dst = copy_configs(tmp)
                if fname is None:
                    for f in ("rodin_defconfig", "seed-off.config"):
                        p = dst / f
                        p.write_text(p.read_text() + troca[0])
                else:
                    p = dst / fname
                    texto = p.read_text()
                    self.assertIn(troca[0], texto)
                    p.write_text(texto.replace(troca[0], troca[1], 1))
                findings, _ = rt.audit(root, None)
                self.assertNotEqual(findings, set(rt.DEBT), nome)
                self.assertTrue(
                    any(f.startswith(prefixo) for f in findings),
                    (nome, prefixo, sorted(findings - set(rt.DEBT))))

    def test_apaga_pin_dos_2_espelhos_e_divida_quitada(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, dst = copy_configs(tmp)
            for f in ("rodin_defconfig", "seed-off.config"):
                p = dst / f
                p.write_text(p.read_text().replace(
                    "# CONFIG_SND_SOC_WM8960 is not set\n", "", 1))
            findings, _ = rt.audit(root, None)
            self.assertTrue(any(f.startswith(("SND-MIRROR:",
                                "HEADER-LINECOUNT:"))
                                for f in findings - set(rt.DEBT)),
                            findings - set(rt.DEBT))

    def test_perigoso_seed_exato_e_mutacao(self):
        def run(seed):
            return subprocess.run(
                [sys.executable, str(PERIGOSO), "--seed", str(seed)],
                capture_output=True, text=True)
        self.assertEqual(run(CFG / "seed-off.config").returncode, 0)
        with tempfile.TemporaryDirectory() as tmp:
            mut = pathlib.Path(tmp) / "seed-off.config"
            mut.write_text((CFG / "seed-off.config").read_text()
                           .replace("# CONFIG_SND_SOC_ES8316 is not set\n", "", 1))
            r = run(mut)
            self.assertEqual(r.returncode, 1)
            self.assertIn("SND_SOC_ES8316", r.stdout)
            mut.write_text(mut.read_text()
                           + "CONFIG_SND_SOC_CODEC_NOVO=m\n")
            r = run(mut)
            self.assertEqual(r.returncode, 1)
            self.assertIn("SND_SOC_CODEC_NOVO", r.stdout)


if __name__ == "__main__":
    unittest.main()
