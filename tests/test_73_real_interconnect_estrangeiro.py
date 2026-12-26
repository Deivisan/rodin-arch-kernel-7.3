#!/usr/bin/env python3
"""Lane1879: interconnect estrangeiro residual fail-closed.

NAO-FLASHABLE, HW=0. Pin exato (nunca substring de comentario) do core
e das raizes QCOM/IMX/SAMSUNG/EXYNOS/MTK-outro-SoC/CLK em defconfig,
seed-off e fragmento; qualquer INTERCONNECT*=[ym] reprova, inclusive
sub-simbolo via default/select. Mutacoes provam a guarda.
"""
import importlib.util
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = HERE / "arch/arm64/configs"
CHECKER = HERE / "scripts/check-rodin-interconnect-disabled.py"
spec = importlib.util.spec_from_file_location("icc_checker", CHECKER)
icc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(icc)


def textos_reais():
    return {c: (HERE / c).read_text() for c in icc.FILES}


class InterconnectEstrangeiro(unittest.TestCase):
    def test_pins_exatos_nos_tres_arquivos(self):
        self.assertEqual(icc.validate(textos_reais()), [])
        for caminho in icc.FILES:
            linhas = (HERE / caminho).read_text().splitlines()
            for sym in icc.PINS:
                self.assertEqual(
                    linhas.count(f"# CONFIG_{sym} is not set"), 1,
                    f"{caminho} {sym}")

    def test_checker_ligado_no_mini_build(self):
        mb = (HERE / "scripts/ci/mini-build.sh").read_text()
        self.assertIn(
            'python3 "$ROOT/scripts/check-rodin-interconnect-disabled.py"'
            ' --root "$ROOT"', mb)

    def test_mutacoes_falham(self):
        base = textos_reais()
        d, s, f = icc.FILES
        casos = [
            # religar core / raiz estrangeira / sub-simbolo default-select
            {d: base[d].replace("# CONFIG_INTERCONNECT is not set",
                                "CONFIG_INTERCONNECT=y", 1)},
            {d: base[d] + "CONFIG_INTERCONNECT_QCOM=y\n"},
            {s: base[s] + "CONFIG_INTERCONNECT_QCOM_SM8250=y\n"},
            {s: base[s] + "CONFIG_INTERCONNECT_MTK_MT8196=m\n"},
            {f: base[f] + "CONFIG_INTERCONNECT_IMX8MP=m\n"},
            # pin falso: substring em comentario nao e pin exato
            {d: base[d].replace("# CONFIG_INTERCONNECT_QCOM is not set",
                                "# CONFIG_INTERCONNECT_QCOM is not set (ok)", 1)},
            # pin duplicado e pin removido do espelho/fragmento
            {d: base[d] + "# CONFIG_INTERCONNECT is not set\n"},
            {s: base[s].replace("# CONFIG_INTERCONNECT_SAMSUNG is not set\n",
                                "", 1)},
            {f: None},
        ]
        for mut in casos:
            textos = dict(base)
            textos.update(mut)
            self.assertNotEqual(icc.validate(textos), [], mut)


if __name__ == "__main__":
    unittest.main(verbosity=2)
