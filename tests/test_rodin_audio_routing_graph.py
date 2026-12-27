#!/usr/bin/env python3
"""Grafo audio MT6899+MT6368+AW882xx: mutacoes que devem falhar.

NAO-FLASHABLE, HW=0, zero playback/DL0/FS19xx.  Cada mutacao e
uma tentativa real de armar o caminho que os checkers anteriores
nao viam: flip de board do amp/codec (so o dtsi era auditado),
sound-dai/audio-graph-card sem a palavra dai-link, consumidor de
clock do afe_clk e AW882XX ligado no defconfig (sem pin off).
Tudo em memoria via check_texts(): sem tempfile, sem rede.
"""
import importlib.util
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "routing_graph",
    LANE / "scripts/check-rodin-audio-routing-graph.py")
GRAPH = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(GRAPH)

SOC = """
/ {
\tsoc {
\t\tafe: mt6899-afe-pcm@11050000 {
\t\t\tcompatible = "mediatek,mt6899-sound";
\t\t\tstatus = "disabled";
\t\t\tafe_clk: syscon@11050000 {
\t\t\t\tcompatible = "mediatek,mt6899-audiosys", "syscon";
\t\t\t\tstatus = "disabled";
\t\t\t};
\t\t};
\t\taudio_sram: audio-sram@11060000 { status = "disabled"; };
\t\tbtcvsd_snd: mtk-btcvsd-snd@18830000 { status = "disabled"; };
\t};
\tsound: sound {
\t\tcompatible = "mediatek,mt6899-mt6368-sound";
\t\tmediatek,platform = <&afe>;
\t\tstatus = "disabled";
\t};
\tsnd_audio_dsp: snd-audio-dsp { status = "disabled"; };
};
"""
CODEC_AMP = """
/ {
\trodin_mt6368_codec: audio-codec-mt6368 {
\t\tcompatible = "mediatek,mt6368-codec-rodin";
\t\tstatus = "disabled";
\t};
\taw882xx_amp: audio-amplifier-aw882xx {
\t\tcompatible = "awinic,aw882xx-rodin";
\t\tstatus = "disabled";
\t};
};
"""
BOARD = "".join(f'&{label} {{\n\tstatus = "disabled";\n}};\n\n'
                for label in GRAPH.EXPECTED_REFS)
DEFCONFIG = "\n".join(GRAPH.DEFCONFIG_PINS) + "\n"
FRAGMENT = "\n".join(GRAPH.FRAGMENT_PINS) + "\n"


def baseline():
    texts = {"mt6899.dtsi": SOC,
             "mt6899-audio-codec-amp.dtsi": CODEC_AMP,
             "mt6899-rodin.dts": BOARD}
    return texts, DEFCONFIG, FRAGMENT


class RoutingGraph(unittest.TestCase):
    def check(self, texts=None, defconfig=None, fragment=None):
        t, d, f = baseline()
        return GRAPH.check_texts(texts if texts is not None else t,
                                 defconfig if defconfig is not None
                                 else d,
                                 fragment if fragment is not None
                                 else f)

    def test_baseline_passa(self):
        self.assertEqual(self.check(), [])

    def test_flip_board_amp_sem_provider_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD.replace(
            '&aw882xx_amp {\n\tstatus = "disabled";',
            '&aw882xx_amp {\n\tstatus = "okay";')
        self.assertTrue(self.check(texts))

    def test_flip_board_codec_sem_provider_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD.replace(
            '&rodin_mt6368_codec {\n\tstatus = "disabled";',
            '&rodin_mt6368_codec {\n\tstatus = "okay";')
        self.assertTrue(self.check(texts))

    def test_override_codec_ausente_falha(self):
        # Sem override de board o estado depende so do dtsi:
        # ausencia nao e fail-closed explicito.
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD.replace(
            '&rodin_mt6368_codec {\n\tstatus = "disabled";\n};\n\n',
            "")
        self.assertTrue(self.check(texts))

    def test_dai_link_sem_codec_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD + """
/ {
\tsound-card {
\t\tdai-link {
\t\t\tcpu { sound-dai = <&afe>; };
\t\t};
\t};
};
"""
        self.assertTrue(self.check(texts))

    def test_sound_dai_codec_sem_palavra_dai_link_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-extra.dtsi"] = """
/ {
\tcard {
\t\tcompatible = "audio-graph-card";
\t\tport { endpoint { remote-endpoint = <&rodin_mt6368_codec>; }; };
\t};
};
"""
        self.assertTrue(self.check(texts))

    def test_consumidor_clock_afe_clk_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-extra.dtsi"] = \
            "/ { x { clocks = <&afe_clk 1>; }; };\n"
        self.assertTrue(self.check(texts))

    def test_aresta_platform_trocada_falha(self):
        texts, _, _ = baseline()
        texts["mt6899.dtsi"] = SOC.replace("mediatek,platform = <&afe>;",
                                           "mediatek,platform = "
                                           "<&rodin_mt6368_codec>;")
        self.assertTrue(self.check(texts))

    def test_aw882xx_ligado_defconfig_falha(self):
        self.assertTrue(self.check(
            defconfig=DEFCONFIG + "CONFIG_SND_SOC_AW882XX=y\n"))
        self.assertTrue(self.check(
            defconfig=DEFCONFIG.replace(
                "# CONFIG_SND_SOC_AW882XX_AMP_RODIN is not set",
                "CONFIG_SND_SOC_AW882XX_AMP_RODIN=m")))

    def test_pin_defconfig_removido_falha(self):
        self.assertTrue(self.check(defconfig=DEFCONFIG.replace(
            "# CONFIG_SND_SOC_MT6368_CODEC_RODIN is not set\n", "")))

    def test_consumidor_clock_por_path_falha(self):
        # &{/path} funde no dtc igual a &afe_clk, mas nao conta
        # na contagem de &label: consumidor invisivel ao grafo.
        texts, _, _ = baseline()
        texts["mt6899-extra.dtsi"] = (
            "/ { x { clocks = "
            "<&{/soc/mt6899-afe-pcm@11050000/syscon@11050000} 1>; "
            "}; };\n")
        self.assertTrue(self.check(texts))

    def test_redefinicao_por_path_sound_mclk_falha(self):
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD + (
            "/ { sound { assigned-clock-rates = <999999999>; "
            "}; };\n")
        self.assertTrue(self.check(texts))

    def test_redefinicao_por_path_codec_amp_falha(self):
        for node in ("audio-codec-mt6368",
                     "audio-amplifier-aw882xx"):
            texts, _, _ = baseline()
            texts["mt6899-rodin.dts"] = BOARD + (
                f"/ {{ {node} {{ reg = <0x34>; }}; }};\n")
            self.assertTrue(self.check(texts), node)

    def test_overlay_e_alias_por_path_falham(self):
        texts, _, _ = baseline()
        texts["mt6899-extra.dtsi"] = (
            '/ { fragment@0 { target-path = "/sound"; '
            "__overlay__ { assigned-clock-rates = <24576000>; "
            "}; }; };\n")
        self.assertTrue(self.check(texts))
        texts, _, _ = baseline()
        texts["mt6899-rodin.dts"] = BOARD + \
            '/ { aliases { snd = "/sound"; }; };\n'
        self.assertTrue(self.check(texts))

    def test_arquivo_ausente_falha(self):
        self.assertTrue(GRAPH.check_texts({}, "", ""))
        texts, _, _ = baseline()
        del texts["mt6899-rodin.dts"]
        self.assertTrue(self.check(texts))


if __name__ == "__main__":
    unittest.main(verbosity=2)
