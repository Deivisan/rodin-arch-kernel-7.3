"""Lane1923: espelho defconfig x seed, PCIE_DW_PLAT_EP off.

NAO-FLASHABLE, HW=0. Flag da lane1903: PCIE_DW_PLAT_EP estava
off no rodin_defconfig e =y no seed-off.config -- unica
divergencia do espelho (1420 simbolos em cada, auditoria
completa lane1923). Pin correto = off: PCI_ENDPOINT,
PCI_ENDPOINT_CONFIGFS e PCI_EPF_TEST sao n nos dois arquivos,
o rodin e host (PCIE_MEDIATEK_GEN3=m) e nao ha no endpoint
DW no DTS; =y no seed era orfao que o olddefconfig descartaria
em silencio (ou ressuscitaria via select). Anti-Skipped:
nenhum skip; arquivo/checker ausente = FAIL, nao pula.
Destino no repo: tests/test_defconfig_seed_espelho_lane1923.py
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
SYM = "PCIE_DW_PLAT_EP"
MIRRORS = ("rodin_defconfig", "seed-off.config",
           "rodin-73-power-failclosed.config",
           "rodin-73-pcie.config", "rodin-73-pcie-host.config")


def parse(text):
    cfg, dup = {}, []
    for line in text.splitlines():
        m = re.match(r"CONFIG_([A-Z0-9_]+)=(.+)$", line) or \
            re.match(r"# CONFIG_([A-Z0-9_]+) is not set$", line)
        if m:
            if m.group(1) in cfg:
                dup.append(m.group(1))
            cfg[m.group(1)] = m.group(2) if "=" in line else "n"
    return cfg, dup


def run_checker(text):
    with tempfile.TemporaryDirectory() as td:
        dc = pathlib.Path(td) / "rodin_defconfig"
        dc.write_text(text)
        r = subprocess.run([sys.executable, str(CHECKER), str(dc)],
                           capture_output=True, text=True, timeout=30)
        return r.returncode, r.stdout + r.stderr


class TestSeedEspelhoLane1923(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Sem skip: ausencia e FAIL, nao Skipped.
        for name in MIRRORS:
            assert (CFG / name).is_file(), f"espelho ausente: {name}"
        assert CHECKER.is_file(), "checker ausente"
        cls.defc_text = (CFG / "rodin_defconfig").read_text()
        cls.cfgs = {n: parse((CFG / n).read_text()) for n in MIRRORS}

    def test_ep_off_em_todos_os_espelhos(self):
        for name, (cfg, dup) in self.cfgs.items():
            with self.subTest(mirror=name):
                self.assertEqual(dup, [])
                self.assertEqual(cfg.get(SYM), "n")

    def test_espelho_exato_defconfig_seed(self):
        # O coracao da lane: dict completo identico, sem excecao.
        defc, _ = self.cfgs["rodin_defconfig"]
        seed, _ = self.cfgs["seed-off.config"]
        self.assertEqual(defc, seed)

    def test_contexto_endpoint_off_host_intacto(self):
        defc, _ = self.cfgs["rodin_defconfig"]
        for sym in ("PCI_ENDPOINT", "PCI_ENDPOINT_CONFIGFS",
                    "PCI_EPF_TEST", "PCI_ENDPOINT_TEST"):
            self.assertEqual(defc.get(sym), "n", sym)
        self.assertEqual(defc.get("PCI"), "y")
        self.assertEqual(defc.get("PCIE_MEDIATEK_GEN3"), "m")

    def test_checker_passa_no_defconfig(self):
        rc, out = run_checker(self.defc_text)
        self.assertEqual(rc, 0, out)

    def test_mutacao_ressurreicao_e_remocao_reprova(self):
        off = f"# CONFIG_{SYM} is not set"
        self.assertIn(off, self.defc_text)
        for new in (f"CONFIG_{SYM}=y", f"CONFIG_{SYM}=m", ""):
            with self.subTest(new=new or "<removido>"):
                rc, out = run_checker(
                    self.defc_text.replace(off, new, 1))
                self.assertEqual(rc, 1, out)
                self.assertIn(SYM, out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
