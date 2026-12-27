#!/usr/bin/env python3
"""Negative tests orch3-05: every mutant must FAIL (fail-closed)."""
import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
REPO = HERE
sys.path.insert(0, str(HERE / "scripts"))
import check_panel_o10 as chk  # noqa: E402

DTS = (REPO / chk.DEFAULT_DTS).read_text(encoding="utf-8")
DPHY = (REPO / chk.DEFAULT_DPHY).read_text(encoding="utf-8")
MATRIZ = json.loads((HERE / "data" / "panel_o10_matriz.json").read_text())


class TestPanelO10(unittest.TestCase):
    def test_pristine(self):
        self.assertEqual(chk.check_matriz(copy.deepcopy(MATRIZ)), [])
        self.assertEqual(chk.check_dts(DTS, DPHY), [])

    def test_dts_mutantes(self):
        muts = {
            "panel okay": DTS.replace(
                'gate-ic = <4831>;\n\t\t\t\tstatus = "disabled";',
                'gate-ic = <4831>;\n\t\t\t\tstatus = "okay";', 1),
            "timing vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\thactive = <1220>;", 1),
            "brightness vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\tmax-brightness = <4095>;", 1),
            "dsc vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\tslice-width = <610>;", 1),
            "supply vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\tvio18-supply = <&x>;", 1),
            "reset-gpio vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\treset-gpios = <&pio 41 0>;", 1),
            "compatible errado": DTS.replace(
                "o10_42_02_0a_dsc_vdo,lcm", "o10_42_02_0a_vdo,lcm"),
            "gate-ic errado": DTS.replace("gate-ic = <4831>;",
                                          "gate-ic = <4832>;", 1),
            "comentario vendor removido": DTS.replace(
                "reset-gpios = <&pio 41 0>", "reset removido"),
            "1220x2712 removido": DTS.replace("1220x2712", "desconhecido"),
            "segundo okay": DTS.replace(
                '&pio {\n\tstatus = "disabled";',
                '&pio {\n\tstatus = "okay";'),
            "panel ausente": DTS.replace("panel2@1", "panelX@1"),
            # Lanes DSI nao extraidas: incoerente (2 vs 1) e
            # coerente inventada falham igual ate extracao.
            "lanes incoerentes": DTS.replace(
                "remote-endpoint = <&panel_in1>;",
                "remote-endpoint = <&panel_in1>;\n"
                "\t\t\t\t\tdata-lanes = <1 2>;\n"
                "\t\t\t\t\tlane-polarities = <0>;", 1),
            "lanes coerentes inventadas": DTS.replace(
                "remote-endpoint = <&panel_in1>;",
                "remote-endpoint = <&panel_in1>;\n"
                "\t\t\t\t\tdata-lanes = <1 2 3 4>;\n"
                "\t\t\t\t\tlane-polarities = <0 0 0 0>;", 1),
            "link-frequencies vivo": DTS.replace(
                "remote-endpoint = <&panel_in1>;",
                "remote-endpoint = <&panel_in1>;\n"
                "\t\t\t\t\tlink-frequencies = /bits/ 64 "
                "<1000000000>;", 1),
            "num-lanes vivo": DTS.replace(
                "gate-ic = <4831>;",
                "gate-ic = <4831>;\n\t\t\t\tnum-lanes = <4>;", 1),
            "clock-lane vivo": DTS.replace(
                "remote-endpoint = <&panel_in1>;",
                "remote-endpoint = <&panel_in1>;\n"
                "\t\t\t\t\tclock-lane = <0>;", 1),
        }
        for nome, txt in muts.items():
            with self.subTest(nome):
                self.assertNotEqual(txt, DTS, "mutante nao aplicou")
                self.assertTrue(chk.check_dts(txt, DPHY), nome)

    def test_dphy_okay(self):
        mut = DPHY.replace('status = "disabled";',
                           'status = "okay";', 1)
        self.assertTrue(chk.check_dts(DTS, mut))

    def test_matriz_mutantes(self):
        def mut(fn):
            m = copy.deepcopy(MATRIZ)
            fn(m)
            return m
        casos = {
            "authorizes 0": mut(lambda m: m.update(authorizes=0)),
            "authorizes 'false'": mut(lambda m: m.update(
                authorizes="false")),
            "flashable true": mut(lambda m: m.update(flashable=True)),
            "hw bool": mut(lambda m: m.update(hw_executado=False)),
            "hw 1": mut(lambda m: m.update(hw_executado=1)),
            "gate PASS inventado": mut(lambda m: m["gates"].update(
                dtc="PASS")),
            "chave extra": mut(lambda m: m.update(extra=1)),
            "timing solto": mut(lambda m: m["timing"].update(hfp=10)),
            "brightness solto": mut(lambda m: m["brightness"].update(
                max=4095)),
            "dsc solto": mut(lambda m: m["dsc"].update(bpp_x16=128)),
            "panel okay": mut(lambda m: m["paineis"][0].update(
                status="okay")),
            "resolucao errada": mut(lambda m: m.update(
                resolucao_live_66={"hactive": 1080, "vactive": 2400})),
            "gpio vendor errado": mut(lambda m: m[
                "vendor_comentario_apenas"].update(reset_gpio=42)),
        }
        for nome, m in casos.items():
            with self.subTest(nome):
                self.assertTrue(chk.check_matriz(m), nome)

    def test_extraido_sem_proveniencia_e_aritmetica(self):
        m = copy.deepcopy(MATRIZ)
        m["brightness"] = {"estado": "EXTRAIDO", "proveniencia": None,
                           "tipo": "dcs", "max": 4095, "default": 1024}
        self.assertTrue(chk.check_matriz(m))
        m["brightness"]["proveniencia"] = {
            "fonte": "binding", "metodo": "extracao_overlay",
            "sha256": "a" * 64}
        self.assertTrue(chk.check_matriz(m))
        m["brightness"]["proveniencia"] = {
            "fonte": "vendor", "metodo": "extracao_overlay",
            "sha256": "XYZ"}
        self.assertTrue(chk.check_matriz(m))
        # DSC aritmetica errada mesmo com proveniencia valida.
        m = copy.deepcopy(MATRIZ)
        m["dsc"] = {"estado": "EXTRAIDO",
                    "proveniencia": {"fonte": "vendor",
                                     "metodo": "extracao_overlay",
                                     "sha256": "b" * 64},
                    "bpp_x16": 128, "slice_width": 610,
                    "slice_count": 3, "chunk_size_bytes": 610}
        self.assertTrue(chk.check_matriz(m))
        # Timing que nao fecha exato.
        m = copy.deepcopy(MATRIZ)
        m["timing"] = {"estado": "EXTRAIDO",
                       "proveniencia": {"fonte": "hw66",
                                        "metodo": "medicao_hw66",
                                        "sha256": "c" * 64},
                       "hfp": 10, "hbp": 10, "hsync": 10, "vfp": 10,
                       "vbp": 10, "vsync": 10,
                       "pixel_clock_hz": 100000000,
                       "refresh_millihz": 60000}
        self.assertTrue(chk.check_matriz(m))

    def test_json_estrito(self):
        for raw in ('{"a":1,"a":2}', '{"a":NaN}', '{"a":1.5}', ''):
            with self.subTest(raw):
                with self.assertRaises(ValueError):
                    chk.strict_json(raw)

    def test_cli(self):
        script = str(HERE / "scripts" / "check_panel_o10.py")
        base = ["--dts", str(REPO / chk.DEFAULT_DTS),
                "--dphy", str(REPO / chk.DEFAULT_DPHY),
                "--matriz", str(HERE / "data" / "panel_o10_matriz.json")]
        r = subprocess.run([sys.executable, script, *base],
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        with tempfile.TemporaryDirectory() as td:
            vazio = Path(td) / "vazio.dts"
            vazio.write_text("")
            r = subprocess.run([sys.executable, script, "--dts",
                                str(vazio), *base[2:]],
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2)
            r = subprocess.run([sys.executable, script, "--dts",
                                str(Path(td) / "nao-existe.dts"),
                                *base[2:]],
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2)
            r = subprocess.run([sys.executable, script, "--bogus", "x"],
                               capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
