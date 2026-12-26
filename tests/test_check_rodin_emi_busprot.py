#!/usr/bin/env python3
"""Testes do gate EMI bus-protection contra DTS/header reais (copias
mutadas em tmp). Rodar da raiz do repo:
  python3 -B -m unittest tests.test_check_rodin_emi_busprot -v
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-emi-busprot.py"
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-scpsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899.dtsi",
    "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
    "include/dt-bindings/power/mediatek,mt6899-power.h",
]
SCPSYS = FILES[0]
HEADER = FILES[2]


class EmiBusprotGate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="emi-busprot-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_checker(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER), "--root", str(self.tmp)],
            capture_output=True, text=True, timeout=60)
        return r.returncode, r.stdout + r.stderr

    def mutate(self, rel, old, new, count=1):
        p = self.tmp / rel
        t = p.read_text()
        self.assertIn(old, t, f"anchor missing in {rel}: {old!r}")
        p.write_text(t.replace(old, new, count))

    def test_real_tree_passes_disabled_incomplete(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertIn("total=32", out)
        self.assertIn("counted=0/62", out)

    def test_flip_scpsys_okay_fails(self):
        self.mutate(SCPSYS, 'status = "disabled";', 'status = "okay";')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("scpsys status='okay'", out)

    def test_flip_hfrpsys_okay_fails(self):
        p = self.tmp / SCPSYS
        t = p.read_text()
        head, sep, tail = t.partition("\nhfrpsys:")
        p.write_text(head + sep + tail.replace(
            'status = "disabled";', 'status = "okay";', 1))
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("hfrpsys status='okay'", out)

    def test_override_okay_in_mt6899_dtsi_fails(self):
        p = self.tmp / FILES[1]
        p.write_text(p.read_text() +
                     '\n&scpsys {\n\tstatus = "okay";\n};\n')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("override", out)

    def test_missing_status_is_okay_and_fails(self):
        self.mutate(SCPSYS, '\tstatus = "disabled";\n', "", count=1)
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)

    def test_lying_ported_define_fails(self):
        self.mutate(HEADER, "#define MT6899_BP_PORTED_STEPS\t\t0",
                    "#define MT6899_BP_PORTED_STEPS\t\t62")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("!= counted 0", out)

    def test_enable_allowed_without_bp_fails(self):
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("ENABLE_ALLOWED=1 but bp_cfg incomplete", out)

    def test_partial_regmap_fails(self):
        self.mutate(SCPSYS, 'status = "disabled";',
                    'mediatek,bus-prot = <&emi_nemicfg_ao>;\n'
                    '\t/* emi-nemicfg-ao */\n\tstatus = "disabled";')
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("partial bus-prot regmaps", out)

    def test_hwv_domain_on_direct_ctl_fails(self):
        self.mutate(SCPSYS, "power-domain@13 {",
                    "power-domain@1 {\n\t\treg = <1>;\t/* isp-vcore HWV */\n"
                    "\t};\n\n\tpower-domain@13 {")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("HW-voter/mm-infra", out)

    def test_domain_outside_id_space_fails(self):
        self.mutate(SCPSYS, "reg = <24>;", "reg = <25>;")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("outside HFRP id space", out)

    def test_complete_bp_allows_flip(self):
        # Tabela completa sintetica: 62 steps contaveis + 4 regmaps +
        # allowed=1 => flip deixa de ser violacao do gate (HW segue 0;
        # isto so prova que o gate nao e um "nunca" disfarcado).
        steps = "\n".join(
            f"MT6899_BP_STEP({i % 32}, infra, 0x{i * 4:x});"
            for i in range(62))
        self.mutate(HEADER, "#define MT6899_BP_PORTED_STEPS\t\t0",
                    "#define MT6899_BP_PORTED_STEPS\t\t62")
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1\n" + steps)
        self.mutate(SCPSYS, 'status = "disabled";',
                    "/* infra-ifrbus-ao emi-nemicfg-ao emi-semicfg-ao "
                    "vlpcfg */\n"
                    'mediatek,bus-prot = <&infra_ifrbus_ao &emi_nemicfg_ao '
                    '&emi_semicfg_ao &vlpcfg>;\n\tstatus = "okay";')
        # regmap names must survive comment stripping: put them as
        # string props too, like a real binding would carry labels.
        p = self.tmp / SCPSYS
        p.write_text(p.read_text().replace(
            "/* infra-ifrbus-ao emi-nemicfg-ao emi-semicfg-ao vlpcfg */",
            'bus-prot-names = "infra-ifrbus-ao", "emi-nemicfg-ao", '
            '"emi-semicfg-ao", "vlpcfg";'))
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)


if __name__ == "__main__":
    unittest.main()
