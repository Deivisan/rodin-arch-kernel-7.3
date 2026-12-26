"""Testes da lane w3-73-disp3 (fusao/quorum, fail-closed, NAO-FLASHABLE)."""
import copy
import importlib.util
import json
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w3-73-disp3"
spec = importlib.util.spec_from_file_location("check_fusao", LAB / "check_fusao.py")
cf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cf)

FIXTURES = sorted((LAB / "fixtures").glob("*.json"))
PASS = [p for p in FIXTURES if p.name.startswith("pass_")]
FAIL = [p for p in FIXTURES if p.name.startswith("fail_")]


def carregar(p):
    return cf.carregar(p.read_text(encoding="utf-8"))


def fixture(nome):
    return carregar(LAB / "fixtures" / f"{nome}.json")


class Disp3(unittest.TestCase):
    def test_matriz_canonica_sem_fontes(self):
        d = carregar(LAB / "matriz.json")
        cf.validar(d)
        self.assertEqual(d["fontes"], [])
        self.assertEqual(d["resultado"]["estado"], "SEM_FONTES")
        self.assertTrue(all(d["resultado"][c] is None for c in
                            ("te_habilitado", "init_presente", "rails",
                             "ordem_on", "ordem_off")))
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
        self.assertIsNone(r["te_habilitado"])
        self.assertIsNone(r["ordem_on"])

    def test_quorum_completo_mas_blocked(self):
        d = fixture("pass_quorum_completo_sintetico")
        self.assertEqual(d["resultado"]["estado"], "QUORUM")
        self.assertEqual(d["verdict"], "BLOCKED")  # quorum nao desbloqueia
        self.assertIs(d["authorizes"], False)
        self.assertIs(d["flashable"], False)

    def test_ordens_complementares_fundem(self):
        r = fixture("pass_quorum_ordens_complementares_sintetico")["resultado"]
        self.assertEqual(r["estado"], "QUORUM")
        self.assertEqual(r["ordem_on"][-1], "backlight_on")
        self.assertEqual(r["ordem_off"][0], "backlight_off")

    def test_maioria_nao_vence_conflito(self):
        r = fixture("pass_conflito_maioria_2x1_declarado")["resultado"]
        self.assertEqual(r["estado"], "CONFLITO")
        self.assertEqual(r["conflitos"], ["te_habilitado"])
        self.assertIsNone(r["te_habilitado"])

    def test_conflito_zera_resultado(self):
        for nome in ("pass_conflito_te_declarado",
                     "pass_conflito_ciclo_ordem_declarado",
                     "pass_conflito_rails_cruzado_declarado"):
            r = fixture(nome)["resultado"]
            self.assertEqual(r["estado"], "CONFLITO", nome)
            self.assertTrue(all(r[c] is None for c in
                                ("te_habilitado", "init_presente", "rails",
                                 "ordem_on", "ordem_off")), nome)

    def test_ordem_incomparavel_nao_funde(self):
        # Uniao completa mas dcs_te_on isolada na 2a fonte, incomparavel
        # com as demais etapas: ordem total nao determinada -> null.
        d = fixture("pass_parcial_escalares_quorum_ordem_1fonte")
        d["fontes"][0]["parcial"]["ordem_on"].remove("dcs_te_on")
        d["fontes"][1]["parcial"]["ordem_on"] = ["dcs_te_on"]
        d["resultado"] = cf.fundir(d["fontes"])
        cf.validar(d)
        self.assertIsNone(d["resultado"]["ordem_on"])
        self.assertEqual(d["resultado"]["estado"], "PARCIAL")

    def test_mutacoes_travas_do_topo(self):
        base = fixture("pass_quorum_completo_sintetico")
        for mut in (lambda d: d.update(verdict="READY"),
                    lambda d: d.update(authorizes=0),  # 0 nao e false
                    lambda d: d.update(flashable=True),
                    lambda d: d.update(hw_executado=True),
                    lambda d: d["gates"].update(hw="PASS"),
                    lambda d: d.update(kernel="6.6"),
                    lambda d: d["painel"].update(altura=2400)):
            d = copy.deepcopy(base)
            mut(d)
            with self.assertRaises(cf.Falha):
                cf.validar(d)

    def test_mutacoes_quorum_falso(self):
        base = fixture("pass_quorum_completo_sintetico")
        # Mesmo sha nas duas fontes: quorum falso.
        d = copy.deepcopy(base)
        d["fontes"][1]["sha256"] = d["fontes"][0]["sha256"]
        with self.assertRaises(cf.Falha):
            cf.validar(d)
        # Remover uma fonte mantendo resultado QUORUM: inventado.
        d = copy.deepcopy(base)
        d["fontes"] = d["fontes"][:1]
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
        script = str(LAB / "check_fusao.py")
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
        doc = (ROOT / "docs/swarm/w3-73-disp3.md").read_text(encoding="utf-8")
        for s in ("NAO-FLASHABLE", "HW=0", "BLOCKED", "SEM_FONTES", "PARCIAL",
                  "QUORUM", "CONFLITO", "NAO-RODADO", "sem push",
                  "maioria", "1220"):
            self.assertIn(s, doc)


if __name__ == "__main__":
    unittest.main()
