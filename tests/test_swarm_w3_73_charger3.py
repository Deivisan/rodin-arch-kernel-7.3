#!/usr/bin/env python3
"""Testes offline w3-73-charger3: transicoes de carga, checker fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w3-73-charger3"
spec = importlib.util.spec_from_file_location("check_charger3",
                                               LANE / "check_charger3.py")
ck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
FLAGS = ("flashable", "executar", "authorizes", "carga_autorizada",
         "pd_request_autorizado", "pps_autorizado",
         "ilim_write_autorizado", "ichg_write_autorizado",
         "jeita_bypass_autorizado", "fault_clear_autorizado",
         "offmode_autorizado", "flash_reboot_ufs_autorizado")


class W373Charger3(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in FLAGS:
            self.assertIs(r[f], False, f)
        return r

    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-transicoes-offline.json"))
        self.assertEqual(
            r["veredito"],
            "TRANSICOES_OFFLINE_COMPLETAS_PEDIR_REVISAO_CARGA_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])

    def test_fixtures_fail_bloqueiam_minimo_12(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_CHARGER3_SEM_CARGA",
                             f.name)

    def test_matriz_integra_sem_carga(self):
        m = json.loads((LANE / "matriz.json").read_text())
        self.assertEqual(m["rotulo"], "NAO-FLASHABLE")
        self.assertEqual(m["veredito"], "NO_GO_LOAD")
        self.assertEqual(m["prova_hw"], 0)
        for f in FLAGS:
            self.assertIs(m[f], False, f)
        self.assertTrue({"carga", "pd-request", "pps", "ilim-write",
                         "ichg-write", "jeita-bypass", "fault-clear",
                         "offmode"} <= set(m["proibidos_sempre"]))
        ids = [d["id"] for d in m["transicoes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreaterEqual(len(ids), 12)
        for d in m["transicoes"]:
            self.assertIn(d["estado"], ("quarentena", "desenho"), d["id"])
            self.assertEqual(d["acoes_permitidas"], [], d["id"])
            for campo in ("de", "para", "precondicao", "criterio_offline",
                          "gate", "evidencia", "lacuna", "risco"):
                self.assertTrue(d[campo].strip(), (d["id"], campo))

    def test_criticas_em_quarentena_e_sem_atalho_fault(self):
        m = json.loads((LANE / "matriz.json").read_text())
        q = {d["id"]: d for d in m["transicoes"]
             if d["estado"] == "quarentena"}
        for i in ("pd-contrato-fixo", "pps-apdo-ajuste",
                  "jeita-derate-suspend", "vbus-ovp-trip-latch",
                  "ibus-ocp-trip-latch", "fault-recovery-retry"):
            self.assertIn(i, q)
            self.assertEqual(q[i]["risco"], "critico", i)
        # Nenhuma transicao sai de fault_latch direto p/ carga: recovery
        # volta a sink_default, nunca a cc_cv/pd_*.
        for d in m["transicoes"]:
            if d["de"] == "fault_latch":
                self.assertEqual(d["para"], "sink_default", d["id"])

    def test_tipos_estritos_bool(self):
        for valor in (0, 1, "false", "true", None, []):
            p = load("pass-transicoes-offline.json")
            p["executar"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))

    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], "carga", 0,
                  {"transicoes": "carga"},
                  {"executar": 0, "authorizes": 0}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"],
                            repr(p))

    def test_promocao_atalho_lacuna_e_contrabando_bloqueiam(self):
        def tr(p, i):
            return next(x for x in p["transicoes"] if x["id"] == i)
        p = load("pass-transicoes-offline.json")
        tr(p, "pd-contrato-fixo")["estado"] = "desenho"
        self.assertTrue(any(x.startswith("estado_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-transicoes-offline.json")
        tr(p, "fault-recovery-retry")["para"] = "cc_cv"
        self.assertTrue(any(x.startswith("para_diverge_matriz")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-transicoes-offline.json")
        p["transicoes"][0]["lacuna"] = ""
        self.assertTrue(any(x.startswith("sem_lacuna")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-transicoes-offline.json")
        p["transicoes"][5]["precondicao"] = "  "
        self.assertTrue(any(x.startswith("sem_precondicao")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-transicoes-offline.json")
        p["transicoes"][13]["evidencia"] += " conferir com Í2CSET depois"
        self.assertTrue(any(x.startswith("token_execucao")
                            for x in self.avaliar(p)["bloqueadores"]))
        p = load("pass-transicoes-offline.json")
        p["transicoes"][5]["ichg_ma"] = 3000
        self.assertTrue(any(x.startswith("chaves_transicao_invalidas")
                            for x in self.avaliar(p)["bloqueadores"]))

    def test_cli_exit_codes(self):
        ok = subprocess.run(
            [sys.executable, str(LANE / "check_charger3.py"),
             str(LANE / "fixtures/pass-transicoes-offline.json")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        bad = subprocess.run(
            [sys.executable, str(LANE / "check_charger3.py"),
             str(LANE / "fixtures/fail-carga-autorizada.json")],
            capture_output=True, text=True)
        self.assertEqual(bad.returncode, 1, bad.stdout + bad.stderr)
        missing = subprocess.run(
            [sys.executable, str(LANE / "check_charger3.py"),
             str(LANE / "fixtures/nao-existe.json")],
            capture_output=True, text=True)
        self.assertEqual(missing.returncode, 2, missing.stdout + missing.stderr)


if __name__ == "__main__":
    unittest.main()
