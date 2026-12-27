"""Allowlist SCP mailbox/rpmsg (NAO-FLASHABLE, HW=0).

Furo fechado: check-rodin-scp-rpmsg.py usa denylist fechada;
binding definindo reg/interrupts/clocks/power-domains, no
com mediatek,ipi-id/interrupts-extended, required sem
status, filho channel@3 e reg no exemplo passavam verde.
Mutacoes em memoria (check_files puro), sem tocar disco.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "scp_mailbox_allowlist",
        ROOT / "scripts/check-rodin-scp-mailbox-allowlist.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = load_checker()
BM, BR = list(CHK.BINDINGS)

DTSI = """
/ {
    scp_mailbox: scp-mailbox {
        compatible = "mediatek,mt6899-scp-mailbox";
        status = "disabled";
    };
    scp_rpmsg: scp-rpmsg {
        compatible = "mediatek,mt6899-scp-rpmsg";
        status = "disabled";
    };
};
"""


def binding(compat):
    return (f"title: x NAO-FLASHABLE\nproperties:\n"
            f"  compatible:\n    const: {compat}\n"
            f"  status:\n    const: disabled\n"
            f"required:\n  - compatible\n  - status\n"
            f"unevaluatedProperties: false\n"
            f"examples:\n  - |\n    node {{\n"
            f"        compatible = \"{compat}\";\n"
            f"        status = \"disabled\";\n    }};\n")


def valid_files():
    return {CHK.DTSI: DTSI,
            BM: binding("mediatek,mt6899-scp-mailbox"),
            BR: binding("mediatek,mt6899-scp-rpmsg")}


class TestScpMailboxAllowlist(unittest.TestCase):
    def test_valido_passa(self):
        self.assertEqual(CHK.check_files(valid_files()), [])

    def test_arvore_real_passa(self):
        files = {}
        for rel in [CHK.DTSI, *CHK.BINDINGS]:
            p = ROOT / rel
            if not p.is_file():
                self.skipTest(f"{rel} ausente nesta arvore")
            files[rel] = p.read_text()
        self.assertEqual(CHK.check_files(files), [])

    def test_binding_provider_falha(self):
        for prop in ("reg", "interrupts", "clocks",
                     "power-domains", "mediatek,ipi-id"):
            files = valid_files()
            files[BM] = files[BM].replace(
                "required:", f"  {prop}:\n    maxItems: 1\n\n"
                "required:")
            self.assertTrue(CHK.check_files(files), prop)

    def test_no_ipi_e_filho_falham(self):
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace(
            'compatible = "mediatek,mt6899-scp-mailbox";',
            'compatible = "mediatek,mt6899-scp-mailbox";\n'
            "        mediatek,ipi-id = <3>;")
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace(
            'status = "disabled";\n    };\n    scp_rpmsg',
            'status = "disabled";\n'
            "        channel@3 { status = \"disabled\"; };\n"
            "    };\n    scp_rpmsg")
        self.assertTrue(CHK.check_files(files))

    def test_required_sem_status_e_exemplo_reg_falham(self):
        files = valid_files()
        files[BR] = files[BR].replace(
            "  - compatible\n  - status\n", "  - compatible\n")
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[BM] = files[BM].replace(
            '        status = "disabled";',
            "        reg = <0x0 0x1c400000 0x0 0x1000>;\n"
            '        status = "disabled";')
        self.assertTrue(CHK.check_files(files))


if __name__ == "__main__":
    unittest.main()
