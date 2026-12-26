#!/usr/bin/env python3
"""Testes w9-73-alsaucm9: UCM verb/use-case, rotas null, DL0/DL1 quarentena.

Fail-closed, NAO-FLASHABLE, prova_hw=0, authorizes=false.
"""
import copy
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w9-73-alsaucm9"
sys.path.insert(0, str(LANE))
from alsaucm9_check import alsaucm9_check  # noqa: E402
from alsaucm9_modelo import (DISPOSITIVOS, MODIFICADORES, VERBOS,  # noqa: E402
                             alsaucm9_load_contrato,
                             alsaucm9_resolver_rota,
                             alsaucm9_rota_em_quarentena,
                             alsaucm9_sequencia)


def run(*args):
    return subprocess.run([sys.executable, "-B",
                           str(LANE / "alsaucm9_check.py"), *args],
                          capture_output=True, text=True)


class TestAlsaUcm9(unittest.TestCase):
    def test_contrato_pass_teto(self):
        self.assertEqual(alsaucm9_check(alsaucm9_load_contrato()), [])
        r = run()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("DESENHO_UCM_OFFLINE_COMPLETO_PEDIR_REVISAO", r.stdout)
        self.assertIn("NAO-FLASHABLE", r.stdout)
        self.assertIn("prova_hw=0", r.stdout)
        self.assertIn("authorizes=false", r.stdout)

    def test_invariantes_topo(self):
        c = alsaucm9_load_contrato()
        self.assertEqual(c["kernel"], "7.3")
        self.assertEqual(c["rotulo"], "NAO-FLASHABLE")
        self.assertEqual(c["prova_hw"], 0)
        self.assertIs(c["flashable"], False)
        self.assertIs(c["authorizes"], False)
        self.assertIs(c["executar"], False)
        self.assertEqual(c["acoes_agora"], [])

    def test_card_null_honesto(self):
        card = alsaucm9_load_contrato()["card"]
        for k in ("nome_73", "conf_dir_ucm", "arquivo_conf"):
            self.assertIsNone(card[k])
        self.assertEqual(card["status"], "desconhecido_null_honesto")

    def test_todas_rotas_null(self):
        c = alsaucm9_load_contrato()
        for secao in ("verbos", "dispositivos", "modificadores",
                      "rotas_quarentena"):
            for item in c[secao]:
                self.assertIsNone(item["rota"], (secao, item["id"]))
                if "pcm" in item:
                    self.assertIsNone(item["pcm"], (secao, item["id"]))

    def test_sequencias_e_controles_vazios(self):
        c = alsaucm9_load_contrato()
        for v in c["verbos"] + c["modificadores"]:
            self.assertEqual(v["enable_sequence"], [])
            self.assertEqual(v["disable_sequence"], [])
        for d in c["dispositivos"]:
            self.assertEqual(d["controles_mixer"], [])

    def test_dl0_dl1_quarentena_critica(self):
        c = alsaucm9_load_contrato()
        q = {r["id"]: r for r in c["rotas_quarentena"]}
        self.assertEqual(set(q), {"dl0-fs19xx", "dl1"})
        for r in q.values():
            self.assertEqual((r["estado"], r["risco"]),
                             ("quarentena", "critico"))
        for proibido in ("DL0", "DL1", "FS19xx", "playback",
                         "ucm-aplicar", "mixer-write"):
            self.assertIn(proibido, c["proibidos"])

    def test_resolver_rota_sempre_none(self):
        for verbo in VERBOS:
            for disp in DISPOSITIVOS:
                self.assertIsNone(alsaucm9_resolver_rota(verbo, disp),
                                  (verbo, disp))

    def test_resolver_desconhecido_fail_closed(self):
        for verbo, disp in [("HiFi", "UsbDac"), ("Cinema", "Speaker"),
                            (None, "Speaker"), ("HiFi", None),
                            (1, 2), ("", "")]:
            self.assertIsNone(alsaucm9_resolver_rota(verbo, disp))

    def test_resolver_contrato_adulterado_dl1_nao_resolve(self):
        c = copy.deepcopy(alsaucm9_load_contrato())
        c["verbos"][0]["rota"] = "DL1"
        self.assertIsNone(alsaucm9_resolver_rota("HiFi", "Speaker", c))
        c["verbos"][0]["rota"] = "dl-0"
        self.assertIsNone(alsaucm9_resolver_rota("HiFi", "Speaker", c))

    def test_quarentena_normalizacao(self):
        for nome in ("DL0", "dl1", "DL-0", "rota DL1_CH1", "FS19xx",
                     "fs19xx-amp"):
            self.assertTrue(alsaucm9_rota_em_quarentena(nome), nome)
        for nome in ("UL2", "ADDA", None, 0, ""):
            self.assertFalse(alsaucm9_rota_em_quarentena(nome), nome)

    def test_sequencia_sempre_vazia_ou_none(self):
        for verbo in VERBOS:
            self.assertEqual(alsaucm9_sequencia(verbo, "enable_sequence"),
                             [])
            self.assertEqual(alsaucm9_sequencia(verbo, "disable_sequence"),
                             [])
        self.assertIsNone(alsaucm9_sequencia("Cinema", "enable_sequence"))
        self.assertIsNone(alsaucm9_sequencia("HiFi", "transition_sequence"))

    def test_verbos_dispositivos_modificadores_exatos(self):
        c = alsaucm9_load_contrato()
        self.assertEqual([v["id"] for v in c["verbos"]], list(VERBOS))
        self.assertEqual([d["id"] for d in c["dispositivos"]],
                         list(DISPOSITIVOS))
        self.assertEqual([m["id"] for m in c["modificadores"]],
                         list(MODIFICADORES))

    def test_fixtures_negativas_todas_falham(self):
        fx = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            with self.subTest(fixture=f.name):
                r = run("--fixture", f"fixtures/{f.name}")
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("FAIL", r.stdout)
                self.assertIn("authorizes=false", r.stdout)

    def test_fixture_inexistente_exit2(self):
        r = run("--fixture", "fixtures/nao-existe.json")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)

    def test_mutacoes_pontuais_bloqueiam(self):
        base = alsaucm9_load_contrato()
        mutacoes = [
            lambda c: c.update(authorizes=True),
            lambda c: c["verbos"][0].update(rota="DL0"),
            lambda c: c["verbos"][0].update(rota="UL2"),
            lambda c: c["dispositivos"][0].update(estado="desenho"),
            lambda c: c["rotas_quarentena"][1].update(risco="baixo"),
            lambda c: c.update(campo_extra=1),
            lambda c: c["card"].update(nome_73="inventado"),
        ]
        for fn in mutacoes:
            c = copy.deepcopy(base)
            fn(c)
            self.assertNotEqual(alsaucm9_check(c), [])


if __name__ == "__main__":
    unittest.main()
