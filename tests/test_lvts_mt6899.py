#!/usr/bin/env python3
"""Testes LVTS fail-closed em memoria (NAO-FLASHABLE, HW=0).

Lane 27-placar4: substitui o copytree da arvore inteira (que
falhava por ambiente e custava dezenas de segundos) por
mutacoes em memoria via check_texts() do checker. Positivo le
a arvore real + DTS real; negativos cobrem escrita HW, cooling
inventado, gate flipado, config on/malformada, Kconfig default
y, binding aberto, DTS okay/cooling e entrada ilegivel (CLI).
Roda: python3 -B -m unittest tests.test_lvts_mt6899
"""
import importlib.util
import os
import pathlib
import subprocess
import sys
import unittest

HERE = pathlib.Path(__file__).resolve()
DTS_REL = "arch/arm64/boot/dts/mediatek/mt6899.dtsi"


def _root():
    cands = [os.environ.get("RODIN73_ROOT"), str(HERE.parents[1]),
             str(HERE.parents[4] / "73-consolidado-local" / "repo") if len(HERE.parents) > 4 else ""]
    for c in cands:
        if c and (pathlib.Path(c) / DTS_REL).is_file():
            return pathlib.Path(c)
    raise AssertionError(f"arvore rodin nao achada: {cands}")


ROOT = _root()


def _checker():
    # path-final (staging) vence: e a versao com check_texts();
    # integrado, scripts/ da arvore ja e essa versao.
    cands = [HERE.parents[1] / "scripts/check-lvts-mt6899.py",
             ROOT / "scripts/check-lvts-mt6899.py"]
    for c in cands:
        if c.is_file():
            spec = importlib.util.spec_from_file_location("lvtschk", c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "check_texts"):
                return mod, c
    raise AssertionError("checker lvts com check_texts nao achado")


CHK, CHECKER = _checker()
GOOD = {k: (ROOT / rel).read_text() for k, rel in CHK.FILES.items()}
DTS = (ROOT / DTS_REL).read_text()


def mut(key, old, new, dts=DTS):
    assert old in GOOD[key], (key, old)
    txt = dict(GOOD)
    txt[key] = GOOD[key].replace(old, new, 1)
    return CHK.check_texts(txt, dts)[0]


class TestLvts(unittest.TestCase):
    def test_positivo_arvore_e_dts_reais(self):
        errors, _warn, zones = CHK.check_texts(GOOD, DTS)
        self.assertEqual(errors, [])
        self.assertEqual(zones, 29)

    def test_positivo_cli(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER), "--staging", str(ROOT),
             "--dts", str(ROOT / DTS_REL)],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn('"authorizes_flip": false', r.stdout)

    def test_negativo_escrita_hw(self):
        self.assertTrue(mut("c", "mt6899_lvts_probe_guard",
                            "mt6899_lvts_probe_guard writel"))

    def test_negativo_cooling_inventado_dts(self):
        self.assertTrue(CHK.check_texts(
            GOOD, DTS + "\nzone { cooling-maps { }; };\n")[0])

    def test_negativo_gate_flipado(self):
        self.assertTrue(mut("h", ".hw_validated = false",
                            ".hw_validated = true"))

    def test_negativo_config_on_e_malformada(self):
        self.assertTrue(mut(
            "config", "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
            "CONFIG_MTK_MT6899_LVTS_THERMAL=y"))
        txt = dict(GOOD)
        txt["config"] = GOOD["config"] + 'CONFIG_X="false"\n'
        # malformada so conta p/ simbolo conhecido do fragmento:
        txt["config"] = GOOD["config"].replace(
            "# CONFIG_THERMAL_EMULATION is not set",
            'CONFIG_THERMAL_EMULATION="false"', 1)
        self.assertTrue(CHK.check_texts(txt, DTS)[0])

    def test_negativo_kconfig_default_y(self):
        txt = dict(GOOD)
        txt["kconfig"] = GOOD["kconfig"] + "\n\tdefault y\n"
        self.assertTrue(CHK.check_texts(txt, DTS)[0])

    def test_negativo_binding_aberto(self):
        self.assertTrue(mut("binding", "unevaluatedProperties: false",
                            "unevaluatedProperties: true"))

    def test_negativo_dts_okay(self):
        node = DTS.split("lvts: thermal-sensor@10315000", 1)
        self.assertEqual(len(node), 2)
        bad = node[0] + "lvts: thermal-sensor@10315000" + \
            node[1].replace('status = "disabled"',
                            'status = "okay"', 1)
        self.assertTrue(CHK.check_texts(GOOD, bad)[0])

    def test_negativo_canais(self):
        bad = DTS.replace("thermal-sensors = <&lvts 28>",
                          "thermal-sensors = <&lvts 29>", 1)
        self.assertNotEqual(bad, DTS)
        self.assertTrue(CHK.check_texts(GOOD, bad)[0])

    def test_negativo_num_channels_macro(self):
        self.assertTrue(mut("h", "#define MT6899_LVTS_NUM_CHANNELS 29U",
                            "#define MT6899_LVTS_NUM_CHANNELS 28U"))
        self.assertTrue(mut(
            "h", ".num_channels = MT6899_LVTS_NUM_CHANNELS",
            ".num_channels = 28"))

    def test_negativo_build_compile_only_removido(self):
        # E-LVTS: tirar objeto/gate.h/guarda pos-Image do mini-build
        # tem que reprovar (build nao pode voltar a ser papel).
        self.assertTrue(mut(
            "minibuild", "\tdrivers/thermal/mt6899-lvts.o\n", ""))
        self.assertTrue(mut(
            "minibuild", "drivers/thermal/mt6899-lvts-gate.h",
            "drivers/thermal/mt6899-lvts-gateXh"))
        self.assertTrue(mut(
            "minibuild", "mt6899_lvts_probe", "mt6899_lvts_probX"))
        self.assertTrue(mut(
            "minibuild", "mt6899-lvts.ko", "mt6899-lvts.kX"))

    def test_negativo_ilegivel_exit2(self):
        r = subprocess.run(
            [sys.executable, "-B", str(CHECKER),
             "--staging", "/nonexistent"],
            capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 2)
        self.assertIn('"authorizes_flip": false', r.stdout)

    def test_negativo_binding_status_okay_ou_opcional(self):
        # status opcional = okay por omissao em DT.
        self.assertTrue(mut("binding", "  status:\n    const: disabled",
                            "  status: true"))
        self.assertTrue(mut("binding", "  - status\n", ""))
        self.assertTrue(mut("binding", "const: disabled",
                            "const: okay"))

    def test_negativo_log_gate_sem_arg_ou_fora_de_ordem(self):
        # Regressao: formato tinha provider-gate=%d sem o arg
        # provider_gate (8 conversoes, 7 args = UB varargs) e o
        # checker passava. Remover/trocar tem que reprovar.
        # Forma real atual: log ganhou arm-gate/trip-armed/
        # cooling-armed apos provider_gate (11 conversoes/args),
        # entao a ancora e a tripla calib/provider/arm, unica
        # no driver. B10.
        ancora = "calib_gate, provider_gate, arm_gate,"
        self.assertEqual(GOOD["c"].count(ancora), 1)
        self.assertTrue(mut("c", ancora, "calib_gate, arm_gate,"))
        self.assertTrue(mut(
            "c", ancora, "provider_gate, calib_gate, arm_gate,"))
        self.assertTrue(mut("c", " provider-gate=%d", ""))
        self.assertTrue(mut("c", ancora, ancora + " 0,"))

    def test_negativo_binding_calibracao_porta_dos_fundos(self):
        # Denylist antiga nao via nvmem-cell-names nem
        # mediatek,*; patternProperties/allOf/$ref avaliam a
        # calibracao por schema composto. Tudo tem que reprovar.
        self.assertTrue(mut(
            "binding", "  status:\n    const: disabled",
            "  nvmem-cell-names:\n    maxItems: 9\n"
            "  status:\n    const: disabled"))
        self.assertTrue(mut(
            "binding", "  status:\n    const: disabled",
            "  mediatek,lvts-e-data:\n    maxItems: 9\n"
            "  status:\n    const: disabled"))
        self.assertTrue(mut(
            "binding", "unevaluatedProperties: false",
            "patternProperties:\n  \"^mediatek,\": true\n"
            "unevaluatedProperties: false"))
        self.assertTrue(mut(
            "binding", "unevaluatedProperties: false",
            "allOf:\n  - $ref: /schemas/nvmem/nvmem.yaml#\n"
            "unevaluatedProperties: false"))
        self.assertTrue(mut(
            "binding", "unevaluatedProperties: false",
            "additionalProperties: true\n"
            "unevaluatedProperties: false"))
        self.assertTrue(mut("binding", "  - reg\n", ""))

    def test_negativo_sem_presence_gate(self):
        self.assertTrue(mut("h", "mt6899_lvts_efuse_presence_gate",
                            "mt6899_lvts_efuse_presence_gatX"))
        self.assertTrue(mut("c", "mt6899_lvts_efuse_presence_gate",
                            "mt6899_lvts_efuse_names_gate"))


if __name__ == "__main__":
    unittest.main()
