"""SCP mailbox/rpmsg fail-closed (NAO-FLASHABLE, HW=0).

Furo fechado (noite-0650 lane08): mailbox tinysys/rpmsg do SCP
nao tinham no, binding nem checker -- rpmsg okay sem mboxes
(mailbox) e sem memory-region (reserved-memory) passava, e
CONFIG_RPMSG/CONFIG_RPMSG_QCOM_GLINK, pinados off no defconfig
e no seed-off, estavam fora do canon fonte-unica
(family("RPMSG") is None), entao =y passava --effective.
Mutacoes sao em memoria (check_files puro), sem tocar disco.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load_checker():
    spec = importlib.util.spec_from_file_location(
        "scp_rpmsg", ROOT / "scripts/check-rodin-scp-rpmsg.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


CHK = load_checker()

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
RODIN = """
#include "mt6899-scp-rpmsg.dtsi"
&scp_mailbox { status = "disabled"; };
&scp_rpmsg { status = "disabled"; };
"""


def binding(compat):
    return (f"title: x NAO-FLASHABLE\nproperties:\n"
            f"  compatible:\n    const: {compat}\n"
            f"  status:\n    const: disabled\n"
            f"unevaluatedProperties: false\n")


def config(pins):
    lines = ["CONFIG_MAILBOX=y"]
    lines += [f"# CONFIG_{s} is not set" for s in pins]
    return "\n".join(lines) + "\n"


def valid_files():
    return {
        CHK.DTSI: DTSI,
        CHK.RODIN: RODIN,
        CHK.BIND_MBOX: binding("mediatek,mt6899-scp-mailbox"),
        CHK.BIND_RPMSG: binding("mediatek,mt6899-scp-rpmsg"),
        CHK.DEFCONFIG: config(CHK.OFF_PINS),
        CHK.SEED_OFF: config(CHK.OFF_PINS),
        CHK.FRAG: config(CHK.FRAG_PINS),
        CHK.FONTE: 'sym == "RPMSG"\nRPMSG RPMSG_QCOM_GLINK\n',
        CHK.MINI: 'python3 "$ROOT/scripts/'
                  'check-rodin-scp-rpmsg.py" "$ROOT"\n',
    }


class TestScpRpmsg(unittest.TestCase):
    def test_valido_passa(self):
        self.assertEqual(CHK.check_files(valid_files()), [])

    def test_arvore_real_passa(self):
        files = {}
        for rel in CHK.FILES:
            p = ROOT / rel
            if not p.is_file():
                self.skipTest(f"{rel} ausente nesta arvore")
            files[rel] = p.read_text()
        self.assertEqual(CHK.check_files(files), [])

    def test_rpmsg_okay_sem_mailbox_reserved_falha(self):
        # Mutacao central: flip okay sem mboxes/memory-region.
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace(
            'compatible = "mediatek,mt6899-scp-rpmsg";\n'
            '        status = "disabled";',
            'compatible = "mediatek,mt6899-scp-rpmsg";\n'
            '        status = "okay";')
        errors = CHK.check_files(files)
        self.assertTrue(any("rpmsg" in e and "mailbox" in e
                            for e in errors), errors)

    def test_rpmsg_okay_no_board_sem_provider_falha(self):
        files = valid_files()
        files[CHK.RODIN] = RODIN + """
        rpmsg-foo {
            compatible = "mediatek,mt6899-scp-rpmsg";
            status = "okay";
        };
        """
        errors = CHK.check_files(files)
        self.assertTrue(any("reserved-memory" in e
                            for e in errors), errors)

    def test_rpmsg_okay_pareamento_quebrado_falha(self):
        # Lane noite-0912/05: guarda generica era substring;
        # canal p/ provider sem #mbox-cells, mbox-names 2:1,
        # memory-region-names 1:2 e firmware-name passavam.
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace("\n};\n", """
    foo-rpmsg {
        compatible = "mediatek,mt6899-foo-rpmsg";
        mboxes = <&scp_mailbox>;
        mbox-names = "tx", "rx";
        memory-region = <&scp_share>, <&scp_share2>;
        memory-region-names = "only";
        firmware-name = "scp.bin";
        status = "okay";
    };
};
""", 1)
        errors = CHK.check_files(files)
        for needle in ("#mbox-cells", "mbox-names",
                       "memory-region-names", "firmware-name"):
            self.assertTrue(any(needle in e for e in errors),
                            (needle, errors))

    def test_rpmsg_okay_substring_e_filho_nao_contam(self):
        # "mboxes memory-region" em string, props so no filho
        # e status sem espacos nao satisfazem a guarda.
        for extra in (
                'mediatek,note = "mboxes memory-region";',
                'child { mboxes = <&scp_mailbox 0>;'
                ' memory-region = <&scp_share>; };'):
            files = valid_files()
            files[CHK.DTSI] = DTSI.replace("\n};\n", f"""
    bar-rpmsg {{
        compatible = "mediatek,mt6899-bar-rpmsg";
        {extra}
        status="okay";
    }};
}};
""", 1)
            self.assertTrue(CHK.check_files(files), extra)

    def test_rpmsg_okay_pareado_com_provider_passa(self):
        # Flip futuro legitimo: provider com #mbox-cells=<1>,
        # canal com 1 cell, nomes/regioes pareados 1:1.
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace("\n};\n", """
    prov: mailbox@0 {
        compatible = "mediatek,mt6899-prov-mailbox";
        #mbox-cells = <1>;
        status = "disabled";
    };
    foo-rpmsg {
        compatible = "mediatek,mt6899-foo-rpmsg";
        mboxes = <&prov 0>;
        mbox-names = "tx";
        memory-region = <&scp_share>;
        memory-region-names = "share";
        status = "okay";
    };
};
""", 1)
        self.assertEqual(CHK.check_files(files), [])

    def test_provider_e_firmware_falham(self):
        for prop in ('mboxes = <&scp_mailbox 0>;',
                     'memory-region = <&scp_share>;',
                     'firmware-name = "scp.bin";',
                     '#mbox-cells = <1>;',
                     'reg = <0x0 0x1c400000 0x0 0x1000>;'):
            files = valid_files()
            files[CHK.DTSI] = DTSI.replace(
                'status = "disabled";\n    };\n};',
                f'status = "disabled";\n        {prop}\n'
                '    };\n};')
            self.assertTrue(CHK.check_files(files), prop)

    def test_mailbox_okay_e_espelho_okay_falham(self):
        files = valid_files()
        files[CHK.DTSI] = DTSI.replace(
            'compatible = "mediatek,mt6899-scp-mailbox";\n'
            '        status = "disabled";',
            'compatible = "mediatek,mt6899-scp-mailbox";\n'
            '        status = "okay";')
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[CHK.RODIN] = RODIN.replace(
            '&scp_rpmsg { status = "disabled"; };',
            '&scp_rpmsg { status = "okay"; };')
        self.assertTrue(CHK.check_files(files))

    def test_sem_include_ou_binding_falha(self):
        files = valid_files()
        files[CHK.RODIN] = RODIN.replace(
            '#include "mt6899-scp-rpmsg.dtsi"\n', "")
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[CHK.BIND_RPMSG] = ""
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[CHK.BIND_MBOX] = binding(
            "mediatek,mt6899-scp-mailbox").replace(
                "const: disabled", "const: okay")
        self.assertTrue(CHK.check_files(files))

    def test_config_flip_e_pin_apagado_falham(self):
        for sym in ("RPMSG", "RPMSG_QCOM_GLINK",
                    "MTK_ADSP_MBOX", "REMOTEPROC"):
            files = valid_files()
            files[CHK.DEFCONFIG] = files[CHK.DEFCONFIG].replace(
                f"# CONFIG_{sym} is not set",
                f"CONFIG_{sym}=y")
            errors = CHK.check_files(files)
            self.assertTrue(any(sym in e for e in errors), sym)
            files = valid_files()
            files[CHK.SEED_OFF] = files[CHK.SEED_OFF].replace(
                f"# CONFIG_{sym} is not set\n", "")
            self.assertTrue(CHK.check_files(files), sym)

    def test_canon_e_mini_build_orfaos_falham(self):
        files = valid_files()
        files[CHK.FONTE] = ""
        self.assertTrue(CHK.check_files(files))
        files = valid_files()
        files[CHK.MINI] = ""
        self.assertTrue(CHK.check_files(files))


if __name__ == "__main__":
    unittest.main()
