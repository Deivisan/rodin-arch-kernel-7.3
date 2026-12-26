#!/usr/bin/env python3
"""Testes do gate SCPSYS/HFRP domains contra fontes reais (copias
mutadas em tmp). Rodar da raiz do repo:
  python3 -B -m unittest tests.test_check_rodin_scpsys_hfrp_domains -v
NAO-FLASHABLE, HW=0: nenhum teste liga dominio, so muta texto.
"""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKER = ROOT / "scripts/check-rodin-scpsys-hfrp-domains.py"
DTS_DIR = "arch/arm64/boot/dts/mediatek"
FILES = [
    f"{DTS_DIR}/mt6899-scpsys.dtsi",
    "drivers/pmdomain/mediatek/mt6899-pm-domains.h",
    "include/dt-bindings/power/mediatek,mt6899-power.h",
]
SCPSYS, HEADER, BINDINGS = FILES


class ScpsysHfrpDomainsGate(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="scpsys-hfrp-"))
        for rel in FILES:
            dst = self.tmp / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / rel, dst)
        # consumidores: todos os mt6899*.dts* reais
        for src in (ROOT / DTS_DIR).glob("mt6899*.dts*"):
            shutil.copy2(src, self.tmp / DTS_DIR / src.name)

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
        self.assertIn(old, t, f"padrao nao achado em {rel}: {old!r}")
        p.write_text(t.replace(old, new, count))

    def assert_fails(self, needle):
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn(needle, out)

    def test_base_real_passa(self):
        rc, out = self.run_checker()
        self.assertEqual(rc, 0, out)
        self.assertIn("ENABLE_ALLOWED=0", out)

    def test_status_okay_falha(self):
        # ancora no controlador: o 1o status do arquivo e de um
        # syscon vizinho (infra-ifrbus-ao), nao do scpsys
        self.mutate(SCPSYS,
                    '\t#size-cells = <0>;\n\tstatus = "disabled";\n\n'
                    '\tpower-domain@0 {',
                    '\t#size-cells = <0>;\n\tstatus = "okay";\n\n'
                    '\tpower-domain@0 {')
        self.assert_fails("status 'okay'")

    def test_consumidor_shape_okay_falha(self):
        # base passa so porque mutex/ovl do shape estao disabled;
        # virar um p/ okay tem que falhar (sem isencao de arquivo)
        self.mutate(f"{DTS_DIR}/mt6899-rodin-display-ports-shape.dts",
                    'power-domains = <&hfrpsys 21>;\n\t\tstatus = "disabled";',
                    'power-domains = <&hfrpsys 21>;\n\t\tstatus = "okay";')
        self.assert_fails("consumidor referencia &hfrpsys")

    def test_status_de_filho_nao_mascara_consumidor(self):
        p = self.tmp / DTS_DIR / "mt6899-usb.dtsi"
        p.write_text(p.read_text() +
                     '\n&usb { power-domains = <&scpsys 3>;'
                     ' filho { status = "disabled"; }; };\n')
        self.assert_fails("consumidor referencia &scpsys")

    def test_consumidor_disabled_id_hwv_falha(self):
        # isp-vcore (1) e HW-voter nao exposto: nem disabled pode
        p = self.tmp / DTS_DIR / "mt6899-usb.dtsi"
        p.write_text(p.read_text() +
                     '\n&usb { power-domains = <&hfrpsys 1>;'
                     ' status = "disabled"; };\n')
        self.assert_fails("nao-exposto")

    def test_consumidor_disabled_id_inventado_falha(self):
        p = self.tmp / DTS_DIR / "mt6899-usb.dtsi"
        p.write_text(p.read_text() +
                     '\n&usb { power-domains = <&hfrpsys 99>;'
                     ' status = "disabled"; };\n')
        self.assert_fails("nao-exposto")

    def test_override_okay_falha(self):
        p = self.tmp / DTS_DIR / "mt6899-rodin.dts"
        p.write_text(p.read_text() + '\n&hfrpsys { status = "okay"; };\n')
        self.assert_fails("override &hfrpsys")

    def test_enable_allowed_1_falha(self):
        self.mutate(HEADER, "#define MT6899_SCPSYS_ENABLE_ALLOWED\t0",
                    "#define MT6899_SCPSYS_ENABLE_ALLOWED\t1")
        self.assert_fails("ENABLE_ALLOWED")

    def test_consumidor_provider_disabled_falha(self):
        # peri-audio (id 3) e a rota que nao pode encostar em DL0
        p = self.tmp / DTS_DIR / "mt6899-usb.dtsi"
        p.write_text(p.read_text() +
                     "\n&usb { power-domains = <&scpsys 3>; };\n")
        self.assert_fails("consumidor referencia &scpsys")

    def test_filho_hwv_exposto_falha(self):
        # isp-vcore (1) e HW-voter: nao pode virar filho direct-ctl
        self.mutate(SCPSYS, "\tpower-domain@2 {\n\t\treg = <2>;\t/* isp-main */",
                    "\tpower-domain@1 {\n\t\treg = <1>;\n\t};\n\n"
                    "\tpower-domain@2 {\n\t\treg = <2>;\t/* isp-main */")
        self.assert_fails("filhos DTS")

    def test_filho_faltando_falha(self):
        self.mutate(SCPSYS, "\tpower-domain@18 {\n\t\treg = <24>;\t/* csi-rx */\n\t};\n",
                    "")
        self.assert_fails("filhos DTS")

    def test_unit_divergente_falha(self):
        self.mutate(SCPSYS, "power-domain@18 {", "power-domain@19 {")
        self.assert_fails("__unit_mismatch__")

    def test_aninhamento_quebrado_falha(self):
        # cam-mraw fora de cam-main: fecha cam-main antes dele
        self.mutate(SCPSYS,
                    "\t\t#size-cells = <0>;\n\n\t\tpower-domain@b {",
                    "\t\t#size-cells = <0>;\n\t};\n\n\tpower-domain@b {")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)

    def test_ctl_duplicado_falha(self):
        self.mutate(HEADER, 'MT6899_HFRP_DOMAIN("isp-traw", 0xE40)',
                    'MT6899_HFRP_DOMAIN("isp-traw", 0xE48)')
        self.assert_fails("ctl_offs 0xe48 duplicado")

    def test_ctl_desalinhado_falha(self):
        self.mutate(HEADER, 'MT6899_HFRP_DOMAIN("dp-tx", 0xEB0)',
                    'MT6899_HFRP_DOMAIN("dp-tx", 0xEB2)')
        self.assert_fails("ctl_offs invalido")

    def test_pwr_sta_divergente_falha(self):
        self.mutate(HEADER, ".ctl_offs = 0xE00,\n\t\t.pwr_sta_offs = 0xE00,",
                    ".ctl_offs = 0xE00,\n\t\t.pwr_sta_offs = 0xF28,")
        self.assert_fails("pwr_sta != ctl_offs")

    def test_nome_divergente_falha(self):
        self.mutate(HEADER, '.name = "peri-usb0",', '.name = "peri-usb1",')
        self.assert_fails("name 'peri-usb1'")

    def test_hole_mm_infra_preenchido_falha(self):
        self.mutate(HEADER, "[MT6899_POWER_DOMAIN_ISP_MAIN] =",
                    '[MT6899_POWER_DOMAIN_MM_INFRA] =\n'
                    '\t\tMT6899_HFRP_DOMAIN("mm-infra", 0xE3C),\n'
                    "\t[MT6899_POWER_DOMAIN_ISP_MAIN] =")
        self.assert_fails("sobreposicao")

    def test_hwv_shift_duplicado_falha(self):
        self.mutate(HEADER, 'MT6899_HWV_DOMAIN("vde0", 3)',
                    'MT6899_HWV_DOMAIN("vde0", 0)')
        self.assert_fails("shift invalido/duplicado")

    def test_id_renumerado_falha(self):
        self.mutate(BINDINGS, "#define MT6899_POWER_DOMAIN_CSI_RX\t\t\t24",
                    "#define MT6899_POWER_DOMAIN_CSI_RX\t\t\t25")
        rc, out = self.run_checker()
        self.assertEqual(rc, 1, out)
        self.assertIn("nao-contiguos", out)

    def test_reg_base_divergente_falha(self):
        # a divergencia vendor 1ec3e000 nao pode voltar
        self.mutate(SCPSYS, "hfrpsys: power-controller@1163e000",
                    "hfrpsys: power-controller@1ec3e000")
        self.assert_fails("unit/reg")


if __name__ == "__main__":
    unittest.main()
