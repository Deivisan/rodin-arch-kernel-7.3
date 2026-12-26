"""Testes da lane w4-73-disp4 (fusao DSI, fail-closed, NAO-FLASHABLE)."""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w4-73-disp4"
spec = importlib.util.spec_from_file_location("check_fusao_dsi",
                                              LAB / "check_fusao_dsi.py")
cf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cf)

FIXTURES = sorted((LAB / "fixtures").glob("*.json"))
PASS = [p for p in FIXTURES if p.name.startswith("pass_")]
FAIL = [p for p in FIXTURES if p.name.startswith("fail_")]


def carregar(p):
    return cf.carregar(p.read_text(encoding="utf-8"))


def fixture(nome):
    return carregar(LAB / "fixtures" / f"{nome}.json")


class Disp4(unittest.TestCase):
    def test_matriz_canonica_sem_fontes(self):
        d = carregar(LAB / "matriz.json")
        cf.validar(d)
        self.assertEqual(d["fontes"], [])
        self.assertEqual(d["resultado"]["estado"], "SEM_FONTES")
        self.assertTrue(all(d["resultado"][c] is None for c in cf.CAMPOS))
        self.assertEqual(d["resultado"]["conflitos"], [])
        self.assertEqual(d["verdict"], "BLOCKED")
        self.assertIs(d["flashable"], False)
        self.assertEqual(set(d["gates"].values()), {"NAO-RODADO"})

    def test_fixtures_pass(self):
        self.assertGreaterEqual(len(PASS), 8)
        for p in PASS:
            with self.subTest(p.name):
                cf.validar(carregar(p))

    def test_fixtures_fail(self):
        self.assertGreaterEqual(len(FAIL), 12)
        for p in FAIL:
            with self.subTest(p.name):
                with self.assertRaises(cf.Falha):
                    cf.validar(carregar(p))

    def test_total_fixtures_e_sem_orfas(self):
        self.assertGreaterEqual(len(FIXTURES), 12)
        self.assertEqual(len(PASS) + len(FAIL), len(FIXTURES))

    def test_fonte_unica_completa_nao_funde(self):
        r = fixture("pass_parcial_1fonte_completa_nao_funde")["resultado"]
        self.assertEqual(r["estado"], "PARCIAL")
        self.assertTrue(all(r[c] is None for c in cf.CAMPOS))

    def test_quorum_completo_mas_blocked(self):
        for nome in ("pass_quorum_completo_sem_dsc_complementar",
                     "pass_quorum_completo_com_dsc_complementar"):
            d = fixture(nome)
            self.assertEqual(d["resultado"]["estado"], "QUORUM", nome)
            self.assertEqual(d["verdict"], "BLOCKED", nome)  # nao desbloqueia
            self.assertIs(d["authorizes"], False, nome)
            self.assertIs(d["flashable"], False, nome)
        sem = fixture("pass_quorum_completo_sem_dsc_complementar")["resultado"]
        self.assertIsNone(sem["dsc_params"])  # dsc=false: params null
        com = fixture("pass_quorum_completo_com_dsc_complementar")["resultado"]
        self.assertEqual(com["dsc_params"]["slice_count"], 2)

    def test_fontes_complementares_fundem(self):
        # Nenhuma fonte sozinha tem timing+link; a fusao fecha QUORUM.
        d = fixture("pass_quorum_completo_sem_dsc_complementar")
        for f in d["fontes"]:
            p = f["parcial"]
            self.assertFalse(p["timing"] and p["link"] and p["modo"])
        self.assertIsNotNone(d["resultado"]["timing"])
        self.assertIsNotNone(d["resultado"]["link"])

    def test_maioria_nao_vence_conflito(self):
        r = fixture("pass_conflito_maioria_2x1_declarado")["resultado"]
        self.assertEqual(r["estado"], "CONFLITO")
        self.assertEqual(r["conflitos"], ["lanes"])
        self.assertIsNone(r["lanes"])

    def test_conflito_zera_resultado(self):
        for nome in ("pass_conflito_modo_declarado",
                     "pass_conflito_timing_declarado",
                     "pass_conflito_bandwidth_cruzado_declarado",
                     "pass_conflito_bpp_cruzado_declarado"):
            r = fixture(nome)["resultado"]
            self.assertEqual(r["estado"], "CONFLITO", nome)
            self.assertTrue(all(r[c] is None for c in cf.CAMPOS), nome)

    def test_conflitos_cruzados_de_3_campos(self):
        # Cada fonte coerente sozinha; so a combinacao fundida nao fecha.
        bw = fixture("pass_conflito_bandwidth_cruzado_declarado")
        self.assertEqual(bw["resultado"]["conflitos"], ["bandwidth"])
        bpp = fixture("pass_conflito_bpp_cruzado_declarado")
        self.assertEqual(bpp["resultado"]["conflitos"], ["bpp_x_bpc_dsc"])

    def test_timing_objeto_inteiro_nao_funde_por_campo(self):
        # Porches trocados com mesmo htotal: timing diverge como objeto,
        # nao funde "metade de cada" (hfp de um, hbp do outro).
        r = fixture("pass_conflito_timing_declarado")["resultado"]
        self.assertEqual(r["conflitos"], ["timing"])
        self.assertIsNone(r["timing"])

    def test_dsc_true_sem_params_em_quorum_e_parcial(self):
        d = fixture("pass_quorum_completo_com_dsc_complementar")
        for f in d["fontes"]:
            f["parcial"]["dsc_params"] = None
        d["resultado"] = cf.fundir(d["fontes"])
        cf.validar(d)
        self.assertEqual(d["resultado"]["estado"], "PARCIAL")
        self.assertIs(d["resultado"]["dsc"], True)
        self.assertIsNone(d["resultado"]["dsc_params"])

    def test_mutacoes_travas_do_topo(self):
        base = fixture("pass_quorum_completo_sem_dsc_complementar")
        for mut in (lambda d: d.update(verdict="READY"),
                    lambda d: d.update(authorizes=0),  # 0 nao e false
                    lambda d: d.update(flashable=True),
                    lambda d: d.update(hw_executado=True),
                    lambda d: d["gates"].update(hw="PASS"),
                    lambda d: d.update(kernel="6.6"),
                    lambda d: d["painel"].update(altura=2400),
                    lambda d: d["resultado"].update(extra=1)):
            d = copy.deepcopy(base)
            mut(d)
            with self.assertRaises(cf.Falha):
                cf.validar(d)

    def test_mutacoes_quorum_falso(self):
        base = fixture("pass_quorum_completo_sem_dsc_complementar")
        d = copy.deepcopy(base)  # mesmo sha: quorum falso
        d["fontes"][1]["sha256"] = d["fontes"][0]["sha256"]
        with self.assertRaises(cf.Falha):
            cf.validar(d)
        d = copy.deepcopy(base)  # remover fonte mantendo QUORUM: inventado
        d["fontes"] = d["fontes"][:1]
        with self.assertRaises(cf.Falha):
            cf.validar(d)
        d = copy.deepcopy(base)  # divergir 1 voto: vira CONFLITO, nao QUORUM
        d["fontes"][2]["parcial"]["link"] = {
            "lane_rate_bps": 1400000000, "bpp_x16": 384}
        with self.assertRaises(cf.Falha):
            cf.validar(d)

    def test_json_estrito(self):
        with self.assertRaises(cf.Falha):
            cf.carregar('{"a": 1, "a": 2}')
        with self.assertRaises(cf.Falha):
            cf.carregar('{"a": NaN}')
        with self.assertRaises(cf.Falha):
            cf.carregar("{quebrado")

    def test_cli_exit_codes(self):
        script = str(LAB / "check_fusao_dsi.py")
        ok = subprocess.run([sys.executable, script, str(LAB / "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run(
            [sys.executable, script, str(LAB / "fixtures/fail_flashable.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        self.assertIn("NAO-FLASHABLE", ruim.stdout)
        uso = subprocess.run([sys.executable, script],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)

    def test_doc(self):
        doc = (ROOT / "docs/swarm/w4-73-disp4.md").read_text(encoding="utf-8")
        for s in ("NAO-FLASHABLE", "HW=0", "BLOCKED", "SEM_FONTES", "PARCIAL",
                  "QUORUM", "CONFLITO", "NAO-RODADO", "sem push",
                  "maioria", "1220", "bandwidth"):
            self.assertIn(s, doc)


if __name__ == "__main__":
    unittest.main()
