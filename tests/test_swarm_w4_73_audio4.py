#!/usr/bin/env python3
"""Testes offline w4-73-audio4: cenarios/politica de rota sem DL0, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-audio4"
spec = importlib.util.spec_from_file_location("check_audio4",
                                               LANE / "check_audio4.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
FLAGS = ("flashable", "executar", "authorizes", "dl0_autorizado",
         "fs19xx_autorizado", "playback_autorizado", "captura_autorizada",
         "chamada_voz_autorizada", "bt_sco_autorizado",
         "usb_audio_autorizado", "hdmi_audio_autorizado",
         "gravacao_autorizada", "mixer_write_autorizado",
         "clock_enable_autorizado", "firmware_load_autorizado",
         "dsp_offload_autorizado", "alsa_open_autorizado",
         "hw_params_autorizado", "trigger_autorizado",
         "regulator_enable_autorizado", "gpio_toggle_autorizado",
         "suspend_cycle_autorizado", "flash_reboot_ufs_autorizado")


class W473Audio4(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-cenarios-offline.json"))
        self.assertEqual(
            r["veredito"],
            "CENARIOS_OFFLINE_COMPLETOS_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_AUDIO4_SEM_DL0",
                             f.name)

    def test_matriz_integra_sem_dl0(self):
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertIs(m["flashable"], False)
        self.assertIs(m["executar"], False)
        self.assertIs(m["authorizes"], False)
        self.assertTrue({"DL0", "FS19xx", "playback", "captura",
                         "chamada-voz", "bt-sco", "usb-audio",
                         "hdmi-audio", "gravacao", "mixer-write",
                         "clock-enable", "firmware-load", "dsp-offload",
                         "alsa-open", "hw-params", "trigger",
                         "regulator-enable", "gpio-toggle",
                         "suspend-cycle"} <= set(m["proibidos_sempre"]))
        ids = [d["id"] for d in m["dimensoes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 12)
        for d in m["dimensoes"]:
            self.assertIn(d["estado"], ("quarentena", "desenho"), d["id"])
            self.assertEqual(d["acoes_permitidas"], [], d["id"])
            for campo in ("criterio_offline", "gate", "evidencia",
                          "lacuna", "risco"):
                self.assertTrue(d[campo].strip(), (d["id"], campo))

    def test_quarentena_criticas_e_altas(self):
        m = json.loads((LANE / "matriz.json").read_text())
        q = {d["id"]: d for d in m["dimensoes"]
             if d["estado"] == "quarentena"}
        for i in ("cenario-midia-altofalante", "cenario-chamada-voz",
                  "cenario-bt-sco-hfp", "cenario-hdmi-dp-audio",
                  "privacidade-microfone", "aec-reducao-ruido",
                  "volume-seguro-limite", "emergencia-voz"):
            self.assertIn(i, q)
        self.assertEqual(q["cenario-midia-altofalante"]["risco"], "critico")
        self.assertEqual(q["volume-seguro-limite"]["risco"], "critico")

    def test_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-cenarios-offline.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "DL0", 0,
                  {"dimensoes": "DL0"}, {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_promocao_gate_lacuna_e_contrabando_bloqueiam(self):
        p = load("pass-cenarios-offline.json")
        for d in p["dimensoes"]:
            if d["id"] == "cenario-midia-altofalante":
                d["estado"] = "desenho"
        self.assertTrue(any(x.startswith("estado_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][0]["gate"] = "G2_CRITERIO_DECLARADO"
        self.assertTrue(any(x.startswith("gate_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["proibidos"].append("tudo-liberado")
        self.assertTrue(any(x.startswith("proibidos_nao_exatos")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][0]["lacuna"] = ""
        self.assertTrue(any(x.startswith("sem_lacuna")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][8]["evidencia"] += " conferir com TÍNYMIX depois"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))
        # Separador intra-palavra nao escapa; palavras vizinhas nao
        # geram falso positivo ("a playback" segue limpo no pass).
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][3]["evidencia"] += " via a.play disfarcado"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][15]["evidencia"] += " via snd_pcm_open"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-cenarios-offline.json")
        p["dimensoes"][12]["limite_db"] = 85
        self.assertTrue(any(x.startswith("chaves_dimensao_invalidas")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "check_audio4.py"),
             str(LANE / "fixtures/pass-cenarios-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_audio4.py"),
             str(LANE / "fixtures/fail-dl0-autorizado.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "check_audio4.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)


if __name__ == "__main__":
    unittest.main()
