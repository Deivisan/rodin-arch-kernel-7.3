"""Devfreq/DVFSRC/EMI MT6899 fail-closed (NAO-FLASHABLE, HW=0).

Mutacao-alvo: no devfreq status="okay" sem clock/regulator
provider tem que reprovar -- PM_DEVFREQ ja esta armado por select
do panthor, entao o flip sozinho criaria device probeavel sem
prova. Mutacoes em memoria sobre validate(), sem escrever arvore.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location(
    "check_devfreq_dvfsrc",
    ROOT / "scripts/check-rodin-devfreq-dvfsrc-disabled.py")
checker = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(checker)


def load():
    texts = {}
    for caminho in (checker.DTSI, checker.BOARD, checker.BINDING) \
            + checker.CONFIGS:
        p = ROOT / caminho
        texts[caminho] = p.read_text() if p.is_file() else None
    # Censo vigia-1833 lane4: todo fragmento extra tambem entra,
    # senao test_arvore_real_passa nao prova o censo na arvore real.
    for p in sorted((ROOT / "arch/arm64/configs").glob("*")):
        if p.is_file():
            texts.setdefault(f"arch/arm64/configs/{p.name}",
                             p.read_text())
    dts = {}
    for p in sorted((ROOT / checker.DTS_DIR).glob("*.dts*")):
        dts[f"{checker.DTS_DIR}/{p.name}"] = p.read_text()
    return texts, dts


class TestDevfreqDvfsrcDisabled(unittest.TestCase):
    def test_arvore_real_passa(self):
        texts, dts = load()
        self.assertEqual(checker.validate(texts, dts), [])

    def test_okay_sem_clock_regulator_falha(self):
        texts, dts = load()
        frag = texts[checker.DTSI]
        # So o primeiro no (dvfsrc) vira okay, sem clocks/supply.
        texts[checker.DTSI] = frag.replace(
            'status = "disabled";', 'status = "okay";', 1)
        erros = checker.validate(texts, dts)
        self.assertTrue(any("dvfsrc" in e and "clocks" in e
                            and "regulator" in e for e in erros), erros)

    def test_okay_com_clocks_supply_sem_provider_falha(self):
        texts, dts = load()
        frag = texts[checker.DTSI]
        texts[checker.DTSI] = frag.replace(
            'compatible = "mediatek,mt6899-emi-devfreq";\n'
            '\t\t\tstatus = "disabled";',
            'compatible = "mediatek,mt6899-emi-devfreq";\n'
            '\t\t\tclocks = <&clk26m>;\n'
            '\t\t\tvcore-supply = <&vcore>;\n'
            '\t\t\tstatus = "okay";', 1)
        self.assertNotEqual(texts[checker.DTSI], frag)
        erros = checker.validate(texts, dts)
        self.assertTrue(any("emi_devfreq" in e for e in erros), erros)

    def test_interconnects_sem_provider_falha(self):
        texts, dts = load()
        dts[checker.BOARD] += "\n&gpu { interconnects = <&dvfsrc 0>; };\n"
        erros = checker.validate(texts, dts)
        self.assertTrue(any("interconnects" in e for e in erros), erros)

    def test_pin_removido_e_provider_ligado_falham(self):
        texts, dts = load()
        frag_cfg = checker.CONFIGS[2]
        texts[frag_cfg] = texts[frag_cfg].replace(
            "# CONFIG_INTERCONNECT_MTK_DVFSRC_EMI is not set\n",
            "CONFIG_INTERCONNECT_MTK_DVFSRC_EMI=y\n", 1)
        erros = checker.validate(texts, dts)
        self.assertTrue(any("INTERCONNECT_MTK_DVFSRC_EMI" in e
                            for e in erros), erros)

    def test_overlay_label_prearma_provider_falha(self):
        # &dvfsrc { reg/clocks/supply } fundiria no DTB com status
        # disabled: passava no checker e no binding (lane0912).
        texts, dts = load()
        dts[checker.BOARD] += (
            "\n&dvfsrc { reg = <0 0x1c000000 0 0x1000>; "
            "clocks = <&clk26m>; vcore-supply = <&vcore>; };\n")
        erros = checker.validate(texts, dts)
        self.assertTrue(any("&dvfsrc" in e for e in erros), erros)

    def test_overlay_label_status_okay_falha(self):
        texts, dts = load()
        dts[checker.BOARD] += '\n&emi_devfreq { status = "okay"; };\n'
        erros = checker.validate(texts, dts)
        self.assertTrue(any("&emi_devfreq" in e for e in erros), erros)

    def test_governor_polling_e_opp_v1_falham(self):
        texts, dts = load()
        frag = texts[checker.DTSI].replace(
            'compatible = "mediatek,mt6899-emi-devfreq";',
            'compatible = "mediatek,mt6899-emi-devfreq";\n'
            '\t\t\tgovernor = "performance";\n'
            '\t\t\tpolling-ms = <10>;\n'
            '\t\t\toperating-points = <800000 800000>;', 1)
        texts[checker.DTSI] = frag
        dts[checker.DTSI] = frag
        erros = checker.validate(texts, dts)
        for prop in ("governor", "polling-ms", "operating-points"):
            self.assertTrue(any(prop in e for e in erros), erros)

    def test_opp_table_filho_falha(self):
        texts, dts = load()
        frag = texts[checker.DTSI].replace(
            'compatible = "mediatek,mt6899-emi-devfreq";',
            'compatible = "mediatek,mt6899-emi-devfreq";\n'
            '\t\t\temi_opp: opp-table { compatible = '
            '"operating-points-v2"; };', 1)
        texts[checker.DTSI] = frag
        dts[checker.DTSI] = frag
        erros = checker.validate(texts, dts)
        self.assertTrue(any("opp-table" in e for e in erros), erros)

    def test_fragmento_extra_devfreq_ligado_falha(self):
        # Vigia-1833 lane4: merge_config funde todo fragmento; um
        # governor/provider devfreq ligado fora dos 3 pinados
        # escapava deste checker e do de interconnect.
        texts, dts = load()
        extra = "arch/arm64/configs/rodin-73-gpu-panthor.config"
        for mut in ("CONFIG_DEVFREQ_GOV_PERFORMANCE=y\n",
                    "CONFIG_ARM_MEDIATEK_CCI_DEVFREQ=m\n",
                    " CONFIG_DEVFREQ_GOV_USERSPACE=y\n",
                    "CONFIG_DTPM_DEVFREQ=y\n"):
            caso = dict(texts)
            caso[extra] = mut
            erros = checker.validate(caso, dts)
            self.assertTrue(any(extra in e for e in erros),
                            (mut, erros))

    def test_fragmento_extra_core_armado_passa(self):
        # Legitimo real: power-failclosed liga GOV_PASSIVE e
        # PM_DEVFREQ_EVENT (ALLOWED_ON); pin off nao e ligacao.
        texts, dts = load()
        texts["arch/arm64/configs/rodin-73-extra.config"] = (
            "CONFIG_DEVFREQ_GOV_PASSIVE=y\n"
            "CONFIG_PM_DEVFREQ_EVENT=y\n"
            "# CONFIG_DEVFREQ_GOV_PERFORMANCE is not set\n")
        self.assertEqual(checker.validate(texts, dts), [])

    def test_include_removido_falha(self):
        texts, dts = load()
        texts[checker.BOARD] = texts[checker.BOARD].replace(
            '#include "mt6899-devfreq-dvfsrc.dtsi"\n', "", 1)
        erros = checker.validate(texts, dts)
        self.assertTrue(any("include" in e for e in erros), erros)


if __name__ == "__main__":
    unittest.main()
