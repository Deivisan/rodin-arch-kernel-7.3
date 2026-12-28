#!/usr/bin/env python3
"""L9 G1/G2: mutantes dos furos de escopo dos gates (HW=0).

Cada mutante passava verde no HEAD 7ad134b: compatible inventado
em 2a posicao/fora do glob do ratchet, #include quoted com caminho
saindo do dir varrido, no provider extra one-line/fora do glob
invisivel ao parser por linha. Pos-patch todos reprovam; o caso
legitimo continua passando. NAO-FLASHABLE, sem flip.
"""
import importlib.util
import pathlib
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class L9GatesMutantes(unittest.TestCase):
    def ratchet_rc(self, extra):
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        for rel in ("arch/arm64/boot/dts/mediatek",
                    "Documentation/devicetree/bindings/x",
                    "scripts/ci"):
            (tmp / rel).mkdir(parents=True)
        dts = tmp / "arch/arm64/boot/dts/mediatek"
        (dts / "mt6899-rodin.dts").write_text(
            '/ { compatible = "xiaomi,rodin"; };\n')
        (dts / "mt6899-x.dtsi").write_text(
            'a { compatible = "mediatek,mt6899-i2c"; };\n')
        (tmp / "Documentation/devicetree/bindings/x/i2c.yaml"
         ).write_text("properties:\n  compatible:\n"
                      "    const: mediatek,mt6899-i2c\n")
        (tmp / "scripts/ci/base.tsv").write_text(
            "# cobertura-minima-casados: 1\n"
            "xiaomi,rodin\trodin-novo\tboard\n")
        (tmp / "scripts/ci/up.tsv").write_text("# c\tp\tf\n")
        extra(dts)
        return subprocess.run(
            [sys.executable,
             str(ROOT / "scripts/ci/check-rodin-compatible-ratchet.py"),
             "--root", str(tmp), "--baseline", "scripts/ci/base.tsv",
             "--upstream", "scripts/ci/up.tsv"],
            capture_output=True, text=True).returncode

    def test_ratchet_2a_posicao_inventada_falha(self):
        rc = self.ratchet_rc(lambda d: (d / "mt6899-x.dtsi").write_text(
            'a { compatible = "mediatek,mt6899-i2c",'
            ' "acme,inventado"; };\n'))
        self.assertNotEqual(rc, 0)

    def test_ratchet_arquivo_fora_do_glob_falha(self):
        for name in ("rodin-extra.dtsi", "mt6899-extra.dts"):
            rc = self.ratchet_rc(
                lambda d, n=name: (d / n).write_text(
                    'b { compatible = "acme,inventado";'
                    ' status = "disabled"; };\n'))
            self.assertNotEqual(rc, 0, name)

    def status_enum_errors(self, include_line):
        mod = load("se_l9", "scripts/check-rodin-dts-status-enum.py")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        dts = tmp / mod.DTS_DIR
        dts.mkdir(parents=True)
        (dts / "mt6899-rodin.dts").write_text(
            include_line + '\n&uart0 { status = "okay"; };\n')
        (dts / "mt6899-x.dtsi").write_text(
            'a { status = "disabled"; };\n')
        errors = []
        mod.check_dts(tmp, 1, errors)
        return errors

    def test_include_com_caminho_falha(self):
        for inc in ('#include "../evil.dtsi"',
                    '#include "sub/evil.dtsi"',
                    '#include "mt6899-ausente.dtsi"'):
            self.assertTrue(self.status_enum_errors(inc), inc)

    def test_include_legitimo_passa(self):
        self.assertEqual(
            self.status_enum_errors('#include "mt6899-x.dtsi"'), [])

    def providers_new_problems(self, name, text):
        mod = load("pb_l9", "scripts/ci/check-providers-binding.py")
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        (tmp / "mt6899-x.dtsi").write_text(
            'spmi@1cc04000 {\n\tcompatible = "mediatek,mt6899-spmi";\n'
            '\tstatus = "disabled";\n};\n')
        base = []
        mod.check_dts(tmp, base)
        (tmp / name).write_text(text)
        mut = []
        mod.check_dts(tmp, mut)
        return sorted(set(mut) - set(base))

    def test_provider_extra_one_line_falha(self):
        self.assertTrue(self.providers_new_problems(
            "mt6899-y.dtsi",
            'x { compatible = "mediatek,mt6899-spmi";'
            ' status = "disabled"; };\n'))

    def test_provider_extra_fora_do_glob_falha(self):
        self.assertTrue(self.providers_new_problems(
            "rodin-extra.dtsi",
            'x {\n\tcompatible = "mediatek,mt6899-spmi";\n'
            '\tstatus = "disabled";\n};\n'))


if __name__ == "__main__":
    unittest.main()
