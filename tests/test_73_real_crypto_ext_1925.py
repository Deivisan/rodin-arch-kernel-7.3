"""Lane1925: crypto/HWRNG estrangeiro residual off fail-closed.

NAO-FLASHABLE, HW=0. HW_RANDOM_HISI_TRNG/CCTRNG e
CRYPTO_DEV_CCREE/HISI_SEC2/HISI_ZIP/HISI_HPRE vinham =m do seed
arm64/GKI em rodin_defconfig+seed-off.config, sem peca/no no
MT6899 (HiSilicon/ARM CryptoCell), ausentes do 3o espelho
rodin-73-power-failclosed.config e do HARD_OFF do checker orfao
scripts/check-rodin-defconfig-power.py: passavam em silencio e o
merge do fragmento failclosed nao os desligava. Provider rodin
mantido: HW_RANDOM=y + HW_RANDOM_VIRTIO=y (QEMU); FBE software
intacto. Distinto da lane1788 (checker proprio+TEE/AF_ALG, 2
espelhos) e da 1849 (TPM): aqui o fecho e 3 espelhos + HARD_OFF.
Anti-Skipped: nenhum skip; arquivo/checker ausente = FAIL.
Destino no repo: tests/test_73_real_crypto_ext_1925.py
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
EXT = ("HW_RANDOM_HISI_TRNG", "HW_RANDOM_CCTRNG",
       "CRYPTO_DEV_CCREE", "CRYPTO_DEV_HISI_SEC2",
       "CRYPTO_DEV_HISI_ZIP", "CRYPTO_DEV_HISI_HPRE")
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


class TestCryptoExtLane1925(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sem skip: ausencia e FAIL, nao Skipped.
        for name in MIRRORS:
            assert (CFG / name).is_file(), f"espelho ausente: {name}"
        assert CHECKER.is_file(), "checker ausente"
        cls.defc_text = (CFG / "rodin_defconfig").read_text()
        cls.cfgs = {n: parse((CFG / n).read_text()) for n in MIRRORS}

    def test_estrangeiro_off_nos_3_espelhos(self):
        for name, cfg in self.cfgs.items():
            for sym in EXT:
                with self.subTest(mirror=name, sym=sym):
                    self.assertEqual(cfg.get(sym), "n")

    def test_provider_e_fbe_intactos(self):
        cfg = self.cfgs["rodin_defconfig"]
        self.assertEqual(cfg.get("HW_RANDOM"), "y")
        self.assertEqual(cfg.get("HW_RANDOM_VIRTIO"), "y")
        for sym in ("CRYPTO_ADIANTUM", "CRYPTO_HCTR2",
                    "CRYPTO_CHACHA20POLY1305"):
            self.assertEqual(cfg.get(sym), "y", sym)

    def test_checker_passa_no_defconfig(self):
        rc, out = run_checker(self.defc_text)
        self.assertEqual(rc, 0, out)

    def test_mutacao_ressurreicao_e_remocao_reprova(self):
        for sym in EXT:
            off = f"# CONFIG_{sym} is not set"
            self.assertIn(off, self.defc_text)
            for new in (f"CONFIG_{sym}=y", f"CONFIG_{sym}=m", ""):
                with self.subTest(sym=sym, new=new or "<removido>"):
                    rc, out = run_checker(
                        self.defc_text.replace(off, new, 1))
                    self.assertEqual(rc, 1, out)


if __name__ == "__main__":
    unittest.main()
