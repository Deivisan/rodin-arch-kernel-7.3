#!/usr/bin/env python3
"""Testes offline w1-73-audio: audio sem DL0, checker fail-closed (HW0)."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w1-73-audio"
spec = importlib.util.spec_from_file_location("check_audio", LANE / "check_audio.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
FLAGS = ("flashable", "executar", "authorizes", "dl0_autorizado",
         "fs19xx_autorizado", "playback_autorizado", "captura_autorizada",
         "mixer_write_autorizado", "flash_reboot_ufs_autorizado")


class W173Audio(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-auditoria-offline.json"))
        self.assertEqual(
            r["veredito"],
            "AUDITORIA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_AUDIO_SEM_DL0", f.name)

    def test_matriz_integra_sem_dl0(self):
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertIs(m["flashable"], False)
        self.assertIs(m["executar"], False)
        self.assertIs(m["authorizes"], False)
        self.assertTrue({"DL0", "FS19xx", "playback", "captura",
                         "mixer-write"} <= set(m["proibidos_sempre"]))
        ids = [s["id"] for s in m["superficies"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 10)
        for s in m["superficies"]:
            self.assertIn(s["estado"], ("quarentena", "desenho"), s["id"])
            self.assertEqual(s["acoes_permitidas"], [], s["id"])
            for campo in ("metodo_offline", "gate", "evidencia", "risco"):
                self.assertTrue(s[campo].strip(), (s["id"], campo))

    def test_quarentena_critica(self):
        m = json.loads((LANE / "matriz.json").read_text())
        q = {s["id"]: s for s in m["superficies"] if s["estado"] == "quarentena"}
        for i in ("fe-playback-dl0", "be-i2sout0-fs19xx",
                  "fe-playback-dl1", "mt6375-hipotese-codec"):
            self.assertIn(i, q)
        self.assertEqual(q["fe-playback-dl0"]["risco"], "critico")
        self.assertEqual(q["be-i2sout0-fs19xx"]["risco"], "critico")

    def test_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-auditoria-offline.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "DL0", 0,
                  {"superficies": "DL0"}, {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_promocao_e_contrabando_bloqueiam(self):
        p = load("pass-auditoria-offline.json")
        p["superficies"][0]["estado"] = "desenho"
        self.assertTrue(any(x.startswith("estado_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-auditoria-offline.json")
        p["superficies"][8]["evidencia"] += " conferir com tinymix depois"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "check_audio.py"),
             str(LANE / "fixtures/pass-auditoria-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_audio.py"),
             str(LANE / "fixtures/fail-dl0-autorizado.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "check_audio.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)


if __name__ == "__main__":
    unittest.main()
