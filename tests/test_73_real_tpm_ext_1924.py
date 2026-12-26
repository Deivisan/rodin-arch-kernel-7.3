"""Lane1924: TPM discreto estrangeiro residual off fail-closed.

NAO-FLASHABLE, HW=0. TCG_TPM/TIS/TIS_SPI/SPI_CR50/I2C_CR50/
I2C_INFINEON vinham pinados =y/=m do seed arm64/GKI em
rodin_defconfig+seed-off.config, sem espelho no fragmento
rodin-73-power-failclosed.config, fora do HARD_OFF/FAMILY do
checker orfao scripts/check-rodin-defconfig-power.py (fora do
CI: mini-build roda tests/test_73_real_*.py) e sem no DTS
cr50/infineon/tpm no MT6899 (code search base 7f75f7fa: so os
2 configs + lab/ historico). DTPM (powercap) e outra familia,
ja off nos 3 espelhos -- nao confundir com TCG_TPM.
Anti-Skipped: nome casa o glob do CI, nenhum skip; arquivo ou
checker ausente = FAIL. Mutacao roda o checker em copia
temporaria do defconfig real e exige FAIL citando o simbolo
(nao exige PASS global: falha pre-existente alheia nao mascara
nem reprova esta lane).
Destino no repo: tests/test_73_real_tpm_ext_1924.py
"""
import pathlib
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
CHECKER = ROOT / "scripts/check-rodin-defconfig-power.py"
EXT = ("TCG_TPM", "TCG_TIS", "TCG_TIS_SPI", "TCG_TIS_SPI_CR50",
       "TCG_TIS_I2C_CR50", "TCG_TIS_I2C_INFINEON")
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config")


def parse(text):
    cfg = {}
    for line in text.splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.+)$", line) or \
            re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            cfg[m.group(1)] = m.group(2) if "=" in line else "n"
    return cfg


def run_checker(text):
    with tempfile.TemporaryDirectory() as td:
        dc = pathlib.Path(td) / "rodin_defconfig"
        dc.write_text(text)
        r = subprocess.run([sys.executable, str(CHECKER), str(dc)],
                           capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


class TestTpmExt1924(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sem skip: ausencia e FAIL, nao Skipped.
        for name in MIRRORS:
            assert (CFG / name).is_file(), f"espelho ausente: {name}"
        assert CHECKER.is_file(), "checker ausente"
        cls.defc_text = (CFG / "rodin_defconfig").read_text()
        cls.checker_text = CHECKER.read_text()
        cls.cfgs = {n: parse((CFG / n).read_text()) for n in MIRRORS}

    def test_tpm_estrangeiro_off_nos_3_espelhos(self):
        for name, cfg in self.cfgs.items():
            for sym in EXT:
                with self.subTest(mirror=name, sym=sym):
                    self.assertEqual(cfg.get(sym), "n")

    def test_dtpm_intacto_e_distinto(self):
        for name, cfg in self.cfgs.items():
            for sym in ("DTPM", "DTPM_CPU", "DTPM_DEVFREQ"):
                with self.subTest(mirror=name, sym=sym):
                    self.assertEqual(cfg.get(sym), "n")

    def test_checker_canoniza_tcg(self):
        for sym in EXT:
            self.assertIn(sym, self.checker_text)
        self.assertIn('"TCG_"', self.checker_text)

    def test_sem_fail_tcg_no_defconfig_patchado(self):
        rc, out = run_checker(self.defc_text)
        self.assertIn(rc, (0, 1), out)
        for sym in EXT:
            self.assertNotIn(f"CONFIG_{sym}=", out)
            self.assertNotIn(f"CONFIG_{sym} absent", out)

    def test_mutacao_ressurreicao_e_remocao_reprova(self):
        for sym in EXT:
            off = f"# CONFIG_{sym} is not set"
            self.assertIn(off, self.defc_text)
            for new in (f"CONFIG_{sym}=y", f"CONFIG_{sym}=m", ""):
                with self.subTest(sym=sym, new=new or "<removido>"):
                    rc, out = run_checker(
                        self.defc_text.replace(off, new, 1))
                    self.assertEqual(rc, 1, out)
                    self.assertIn(sym, out)

    def test_mutacao_membro_novo_tcg_reprova(self):
        # Familia TCG_ fechada: membro futuro =y e FAIL mesmo
        # sem estar nomeado no HARD_OFF.
        rc, out = run_checker(
            self.defc_text + "\nCONFIG_TCG_TIS_I2C_NOVO=y\n")
        self.assertEqual(rc, 1, out)
        self.assertIn("TCG_TIS_I2C_NOVO", out)


if __name__ == "__main__":
    unittest.main()
