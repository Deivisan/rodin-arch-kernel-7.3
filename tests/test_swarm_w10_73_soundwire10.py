#!/usr/bin/env python3
"""Testes w10-73-soundwire10: SoundWire desenho, presenca null, DL0 quarentena.

Fail-closed, NAO-FLASHABLE, prova_hw=0, authorizes=false.
"""
import copy
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w10-73-soundwire10"
sys.path.insert(0, str(LANE))
from soundwire10_check import soundwire10_check  # noqa: E402
from soundwire10_modelo import (DIMENSOES, QUARENTENA,  # noqa: E402
                                soundwire10_acoes_permitidas,
                                soundwire10_em_quarentena,
                                soundwire10_load_contrato,
                                soundwire10_resolver_presenca,
                                soundwire10_resolver_slave,
                                soundwire10_resolver_stream)


def run(*args):
    return subprocess.run([sys.executable, "-B",
                           str(LANE / "soundwire10_check.py"), *args],
                          capture_output=True, text=True)


class TestSoundwire10(unittest.TestCase):
    def test_contrato_pass_teto(self):
        self.assertEqual(soundwire10_check(soundwire10_load_contrato()), [])
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DESENHO_SOUNDWIRE_OFFLINE_COMPLETO_PEDIR_REVISAO",
                      r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("prova_hw=0", r.stdout)
        self.assertIn("authorizes=false", r.stdout)

    def test_invariantes_topo(self):
        c = soundwire10_load_contrato()
        self.assertEqual(c["lane"], "w10-73-soundwire10")
        self.assertEqual(c["kernel"], "7.3")
        self.assertEqual(c["rotulo"], "NAO-FLASHABLE")
        self.assertEqual(c["prova_hw"], 0)
        self.assertIs(c["flashable"], False)
        self.assertIs(c["authorizes"], False)
        self.assertIs(c["executar"], False)
        self.assertEqual(c["acoes_agora"], [])

    def test_presenca_null_honesta(self):
        p = soundwire10_load_contrato()["presenca"]
        for k in ("master_73", "slave_73", "barramento_73", "dt_node_73"):
            self.assertIsNone(p[k], k)
        self.assertEqual(p["status"], "desconhecido_null_honesto")

    def test_todas_dimensoes_null_sem_acoes(self):
        c = soundwire10_load_contrato()
        self.assertEqual([d["id"] for d in c["dimensoes"]], list(DIMENSOES))
        for d in c["dimensoes"]:
            self.assertIsNone(d["presenca"], d["id"])
            self.assertIsNone(d["endereco"], d["id"])
            self.assertIsNone(d["stream"], d["id"])
            self.assertEqual(d["acoes_permitidas"], [], d["id"])

    def test_quarentena_dl0_dl1_stream(self):
        c = {d["id"]: d for d in soundwire10_load_contrato()["dimensoes"]}
        for i in QUARENTENA:
            self.assertEqual(c[i]["estado"], "quarentena", i)
        self.assertEqual(c["dl0-fs19xx"]["risco"], "critico")
        self.assertEqual(c["dl1"]["risco"], "critico")
        self.assertEqual(c["stream-transporte"]["risco"], "critico")

    def test_proibidos_exatos_com_dl0_dl1(self):
        p = soundwire10_load_contrato()["proibidos"]
        for t in ("DL0", "DL1", "FS19xx", "playback", "soundwire-enable",
                  "soundwire-enumerar", "stream-start", "flash", "UFS"):
            self.assertIn(t, p)
        self.assertEqual(len(p), len(set(p)))

    def test_resolver_presenca_sempre_none(self):
        for d in DIMENSOES:
            self.assertIsNone(soundwire10_resolver_presenca(d), d)
        self.assertIsNone(soundwire10_resolver_presenca("inventada"))
        self.assertIsNone(soundwire10_resolver_presenca(None))
        self.assertIsNone(soundwire10_resolver_presenca(0))

    def test_resolver_presenca_contrato_adulterado(self):
        c = copy.deepcopy(soundwire10_load_contrato())
        c["dimensoes"][0]["presenca"] = "presente"
        self.assertIsNone(
            soundwire10_resolver_presenca("master-controller", c))
        c["dimensoes"][0]["presenca"] = "dl-0"
        self.assertIsNone(
            soundwire10_resolver_presenca("master-controller", c))
        self.assertTrue(soundwire10_check(c))

    def test_resolver_slave_sempre_none(self):
        for e in (0, 1, 15, -1, True, "1", None):
            self.assertIsNone(soundwire10_resolver_slave(e), e)
        c = copy.deepcopy(soundwire10_load_contrato())
        c["presenca"]["slave_73"] = "fs19xx"
        self.assertIsNone(soundwire10_resolver_slave(1, c))
        self.assertTrue(soundwire10_check(c))

    def test_resolver_stream_e_acoes(self):
        for d in DIMENSOES:
            self.assertIsNone(soundwire10_resolver_stream(d), d)
            self.assertEqual(soundwire10_acoes_permitidas(d), [], d)
        self.assertIsNone(soundwire10_resolver_stream("inventada"))
        self.assertIsNone(soundwire10_acoes_permitidas("inventada"))
        c = copy.deepcopy(soundwire10_load_contrato())
        c["dimensoes"][3]["stream"] = "DL1"
        self.assertIsNone(soundwire10_resolver_stream("stream-transporte", c))

    def test_em_quarentena_separador_acento(self):
        for nome in ("DL0", "dl-0", "d.l.1", "FS19xx", "fs-19xx", "rota DL1"):
            self.assertTrue(soundwire10_em_quarentena(nome), nome)
        for nome in ("spk-i2s", "mt6368", "", None, 0):
            self.assertFalse(soundwire10_em_quarentena(nome), nome)

    def test_flags_nao_estritas_bloqueiam(self):
        base = soundwire10_load_contrato()
        for flag, valor in (("authorizes", True), ("authorizes", "false"),
                            ("executar", 0), ("executar", 1),
                            ("flashable", True), ("prova_hw", 1),
                            ("prova_hw", False), ("kernel", "6.6"),
                            ("rotulo", "FLASHABLE")):
            c = copy.deepcopy(base)
            c[flag] = valor
            self.assertTrue(soundwire10_check(c), (flag, valor))

    def test_promocao_e_rebaixamento_bloqueiam(self):
        base = soundwire10_load_contrato()
        c = copy.deepcopy(base)
        next(d for d in c["dimensoes"] if d["id"] == "dl0-fs19xx")[
            "estado"] = "desenho"
        self.assertTrue(soundwire10_check(c))
        c = copy.deepcopy(base)
        next(d for d in c["dimensoes"] if d["id"] == "dl1")[
            "risco"] = "medio"
        self.assertTrue(soundwire10_check(c))

    def test_fixtures_negativas_exit1(self):
        fixtures = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for f in fixtures:
            r = run("--fixture", f"fixtures/{f.name}")
            self.assertEqual(r.returncode, 1, (f.name, r.stdout))
            self.assertIn("BLOQUEADO_SOUNDWIRE10", r.stdout, f.name)

    def test_fixture_inexistente_exit2(self):
        r = run("--fixture", "fixtures/nao-existe.json")
        self.assertEqual(r.returncode, 2, r.stdout)

    def test_textos_distintos_e_lacuna(self):
        for d in soundwire10_load_contrato()["dimensoes"]:
            textos = [d[k] for k in ("criterio", "evidencia", "lacuna")]
            self.assertTrue(all(len(t.strip()) >= 20 for t in textos), d["id"])
            self.assertEqual(len(set(textos)), 3, d["id"])


if __name__ == "__main__":
    unittest.main()
