"""Lane1903: COMMON_CLK estrangeiro residual off fail-closed.

NAO-FLASHABLE, HW=0. CS2000_CP/PWM/RS9_PCIE/VC3/VC5/XLNX_CLKWZRD
vinham pinados =y/=m do seed arm64/GKI, sem peca/no no MT6899 e
fora do HARD_OFF do checker (passavam em silencio). Provider
rodin e so COMMON_CLK_MT6899=y. Anti-Skipped: nenhum skip; se
arquivo/checker sumir, o teste FAILA (nao pula).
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
EXT = ("COMMON_CLK_CS2000_CP",
       "COMMON_CLK_RS9_PCIE", "COMMON_CLK_VC3",
       "COMMON_CLK_VC5", "COMMON_CLK_XLNX_CLKWZRD")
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


class TestClkExtLane1903(unittest.TestCase):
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

    def test_provider_rodin_intacto(self):
        self.assertEqual(
            self.cfgs["rodin_defconfig"].get("COMMON_CLK_MT6899"),
            "y")
        for sym in ("COMMON_CLK_SCMI", "COMMON_CLK_SCPI"):
            self.assertEqual(
                self.cfgs["rodin_defconfig"].get(sym), "n")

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
