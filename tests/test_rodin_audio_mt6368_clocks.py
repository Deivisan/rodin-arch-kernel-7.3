#!/usr/bin/env python3
"""Gate clocks codec MT6368 (DTS disabled): checker + mutantes reais.

HW=0, NAO-FLASHABLE, zero playback/DL0/FS19xx.  Cada mutacao e um
armamento parcial/trocado do codec MT6368 (clock faltando/trocado,
rate fora, supply ausente/trocada, dai-link, status okay, flip do
provider) aplicado aos DTS reais da arvore; o checker tem de
rejeitar pelo motivo nomeado, nao so com rc != 0.
"""
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

LANE = Path(__file__).resolve().parents[1]
CHECK = LANE / "scripts/check-rodin-audio-mt6368-clocks.py"
DTS = "arch/arm64/boot/dts/mediatek"
FILES = ("mt6899-audio-codec-amp.dtsi", "mt6899-clocks.dtsi",
         "mt6899.dtsi")
AUDIO = f"{DTS}/mt6899-audio-codec-amp.dtsi"
CLOCKS = f"{DTS}/mt6899-clocks.dtsi"


def run_check(root, *extra):
    return subprocess.run(
        ["python3", str(CHECK), "--root", str(root), *extra],
        capture_output=True, text=True, timeout=30)


class Mt6368ClocksDisabled(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp(prefix="lane6-mt6368-clk-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)
        src = LANE / "tree" if (LANE / "tree" / DTS).is_dir() else LANE
        for name in FILES:
            dst = self.tmp / DTS / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src / DTS / name, dst)

    def mutate(self, rel, old, new):
        p = self.tmp / rel
        text = p.read_text()
        self.assertIn(old, text, rel)
        p.write_text(text.replace(old, new, 1))

    def wire_codec(self, props):
        """Insere props no no do codec, antes do status disabled."""
        self.mutate(AUDIO, '\t\tstatus = "disabled";\n\t};\n\n\taw882xx',
                    props + '\t\tstatus = "disabled";\n\t};\n\n\taw882xx')

    def assert_rejected(self, needle):
        r = run_check(self.tmp)
        self.assertNotEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)

    def test_limpo_passa(self):
        r = run_check(self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("codec MT6368/amp disabled", r.stdout)

    def test_self_test_mutantes(self):
        r = subprocess.run(["python3", str(CHECK), "--self-test"],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("mutantes mortos", r.stdout)

    def test_status_okay(self):
        self.mutate(AUDIO, 'status = "disabled";', 'status = "okay";')
        self.assert_rejected('status \'"okay"\'')

    def test_clock_faltando_names_sem_clocks(self):
        self.wire_codec('\t\tclock-names = "mclk";\n')
        self.assert_rejected("clock faltando")

    def test_clocks_sem_names_e_supply_ausente(self):
        self.wire_codec('\t\tclocks = <&topckgen_clk 1>;\n')
        self.assert_rejected("clock-names ausente")
        self.assert_rejected("supply ausente com clock/dai-link")

    def test_aridade_clock_names(self):
        self.wire_codec('\t\tclocks = <&topckgen_clk 1>, <&clk26m>;\n'
                        '\t\tclock-names = "mclk";\n'
                        '\t\tvaud18-supply = <&mt6368_vaud18>;\n')
        self.assert_rejected("aridade clock-names 1 != clocks 2")

    def test_clock_trocado_provider_mt6363(self):
        self.wire_codec('\t\tclocks = <&mt6363_clk 1>;\n'
                        '\t\tclock-names = "mclk";\n'
                        '\t\tvaud18-supply = <&mt6368_vaud18>;\n')
        self.assert_rejected("provider trocado")

    def test_rate_fora(self):
        self.wire_codec('\t\tclocks = <&topckgen_clk 1>;\n'
                        '\t\tclock-names = "mclk";\n'
                        '\t\tassigned-clocks = <&topckgen_clk 1>;\n'
                        '\t\tassigned-clock-rates = <999999999>;\n'
                        '\t\tvaud18-supply = <&mt6368_vaud18>;\n')
        self.assert_rejected("rate fora do envelope 999999999")

    def test_supply_trocada(self):
        self.wire_codec('\t\tvaud18-supply = <&mt6363_vaud18>;\n')
        self.assert_rejected("supply trocada")

    def test_dai_link_sem_clock_supply(self):
        self.wire_codec('\t\tdai-link {\n\t\t};\n')
        self.assert_rejected("clock faltando com dai-link")
        self.assert_rejected("supply ausente com clock/dai-link")

    def test_fiacao_coerente_reprova_disabled(self):
        self.wire_codec('\t\tclocks = <&topckgen_clk 1>;\n'
                        '\t\tclock-names = "mclk";\n'
                        '\t\tassigned-clocks = <&topckgen_clk 1>;\n'
                        '\t\tassigned-clock-rates = <26000000>;\n'
                        '\t\tvaud18-supply = <&mt6368_vaud18>;\n')
        self.assert_rejected("mesmo coerente reprova hoje")

    def test_provider_clock_okay(self):
        self.mutate(CLOCKS, 'status = "disabled";', 'status = "okay";')
        self.assert_rejected("provider topckgen_clk sem status")

    def test_arquivo_ausente(self):
        (self.tmp / AUDIO).unlink()
        self.assert_rejected("ausente ou vazio")


if __name__ == "__main__":
    unittest.main(verbosity=2)
