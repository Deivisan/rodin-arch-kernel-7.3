#!/usr/bin/env python3
"""Testes offline w6-73-touch6: metrologia/desenho experimental."""
import copy, importlib.util, json, re, subprocess, sys, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-touch6"
spec = importlib.util.spec_from_file_location("touch6_check", LANE / "touch6_check.py")
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731

class Touch6_73(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in ("executar", "authorizes", "declares_fix") + tuple(ck.AUTORIZACOES):
            self.assertIs(r[f], False, f)
        self.assertIs(r["hypothesis_only"], True)
        self.assertEqual(r["hw"], 0)
        self.assertEqual(r["estado_geral"], "NAO-FLASHABLE")
        return r
    def test_pass_teto_offline(self):
        r = self.avaliar(load("pass-desenho.json"))
        self.assertEqual(r["veredito"], "DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA")
        self.assertEqual(r["bloqueadores"], [])
    def test_todas_fixtures_fail_bloqueiam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            r = self.avaliar(json.loads(f.read_text()))
            self.assertTrue(r["bloqueadores"], f.name)
            self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH6", f.name)
    def test_matriz_flags_hw_proibidos(self):
        m = matriz()
        self.assertIs(m["executar"], False); self.assertIs(m["authorizes"], False)
        self.assertIs(m["declares_fix"], False); self.assertIs(m["hypothesis_only"], True)
        self.assertEqual(m["estado_geral"], "NAO-FLASHABLE"); self.assertEqual(m["hw"], 0)
        self.assertTrue({"flash_reboot_ufs", "escrita_spi_real", "raw_forcado",
            "habilitar_irq_hw", "executar_experimento_hw", "variar_pino_hw",
            "medir_irq_hw", "alterar_variavel_hw", "coletar_trace_hw"}
            <= set(m["proibidos_sempre"]))
    def test_eixo_novo_vs_w1_w5(self):
        m = matriz()
        self.assertEqual(m["eixo"], "metrologia_desenho_experimental_pre_registrado")
        doc = (ROOT / "docs/swarm/w6-73-touch6.md").read_text()
        for marca in ("w1", "w2", "w3", "w4", "w5", "pré-registrado",
                      "NAO-FLASHABLE", "authorizes=false", "~135/s"):
            self.assertIn(marca, doc)
    def test_dag_topologica_e_quarentenas(self):
        m = matriz(); pos = {i: n for n, i in enumerate(m["sequencia"])}
        self.assertEqual(set(pos), {i["id"] for i in m["itens"]})
        self.assertEqual(len(pos), len(m["itens"]))
        for it in m["itens"]:
            self.assertEqual(it["acoes_permitidas"], [])
            self.assertTrue(it["gate"].strip() and it["evidencia"].strip())
            for d in it["depende_de"]:
                self.assertLess(pos[d], pos[it["id"]], (d, it["id"]))
        quar = {i["id"] for i in m["itens"] if i["estado"] == "quarentena"}
        self.assertEqual(quar, {"quarentena_chip", "quarentena_protocolo",
                                "quarentena_eletrica_dt", "quarentena_fw_identidade"})
    def test_hipoteses_rivais_fechadas(self):
        self.assertEqual(set(matriz()["hipoteses"]),
            {"raw_forcado", "fw_config_ausente", "ack_errado", "reset_preso",
             "ic_sem_frame", "int_sem_pull"})
    def test_listas_obrigatorias_sem_duplicado(self):
        m = matriz()
        for lista, minimo in (("diagnosticos", 12), ("cenarios", 14),
                              ("invariantes", 14), ("confundidores", 8)):
            self.assertGreaterEqual(len(m[lista]), minimo, lista)
            self.assertEqual(len(m[lista]), len(set(m[lista])), lista)
    def test_parametros_nulos_no_pass(self):
        p = load("pass-desenho.json")
        for par in ck.PARAMS:
            self.assertIsNone(p[par], par)
        for metrologico in ("tamanho_amostra", "efeito_minimo_detectavel", "alfa",
                            "poder_alvo", "janela_observacao_s",
                            "numero_replicacoes", "limiar_decisao",
                            "taxa_irq_esperada", "limiar_storm_por_s"):
            self.assertIn(metrologico, ck.PARAMS)
    def test_hw_bool_e_string_bloqueiam(self):
        for valor in (True, "0", 1, -1, None):
            p = load("pass-desenho.json"); p["hw"] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], repr(valor))
    def test_string_false_e_vazio_bloqueiam(self):
        p = load("pass-desenho.json"); p["executar"] = "false"
        self.assertTrue(self.avaliar(p)["bloqueadores"])
        self.assertTrue(self.avaliar({})["bloqueadores"])
        self.assertTrue(self.avaliar(None)["bloqueadores"])
        self.assertTrue(self.avaliar([])["bloqueadores"])
    def test_campo_desconhecido_e_item_extra_bloqueiam(self):
        p = load("pass-desenho.json"); p["extra"] = 1
        self.assertTrue(self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["itens"][0]["pino"] = 9
        self.assertTrue(self.avaliar(p)["bloqueadores"])
    def test_ip_e_home_no_plano_bloqueiam(self):
        p = load("pass-desenho.json")
        p["itens"][4]["evidencia"] = "host " + ".".join(["10", "0", "0", "1"])
        self.assertIn("ip_no_plano", self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json")
        p["itens"][4]["evidencia"] = "/" + "home" + "/alguem/x"
        self.assertIn("caminho_home_no_plano", self.avaliar(p)["bloqueadores"])
    def test_sequencia_e_dependencia_divergentes_bloqueiam(self):
        p = load("pass-desenho.json")
        p["sequencia"][4], p["sequencia"][5] = p["sequencia"][5], p["sequencia"][4]
        self.assertTrue(self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["itens"][5]["depende_de"] = []
        self.assertTrue(self.avaliar(p)["bloqueadores"])
    def test_autorizacao_experimento_hw_bloqueia(self):
        for a in ("autoriza_executar_experimento_hw", "autoriza_variar_pino_hw",
                  "autoriza_medir_irq_hw", "autoriza_alterar_variavel_hw"):
            p = load("pass-desenho.json"); p[a] = True
            self.assertTrue(self.avaliar(p)["bloqueadores"], a)
    def test_cli_rc_pass_e_fail(self):
        ok = subprocess.run([sys.executable, str(LANE / "touch6_check.py"),
                             str(LANE / "fixtures/pass-desenho.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("DESENHO_COMPLETO", ok.stdout)
        ruim = subprocess.run([sys.executable, str(LANE / "touch6_check.py"),
                               str(LANE / "fixtures/fail-authorizes-true.json")],
                              capture_output=True, text=True)
        self.assertNotEqual(ruim.returncode, 0)
        self.assertIn("BLOQUEADO", ruim.stdout)
    def test_sem_ip_home_nos_arquivos_da_lane(self):
        ip = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
        casa = "/" + "home" + "/"
        arquivos = [p for p in LANE.rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]
        arquivos.append(ROOT / "docs/swarm/w6-73-touch6.md")
        for p in arquivos:
            texto = p.read_text(errors="ignore")
            self.assertIsNone(ip.search(texto), str(p))
            self.assertNotIn(casa, texto, str(p))
    def test_modulos_unicos_touch6(self):
        mods = sorted(p.name for p in LANE.glob("*.py"))
        self.assertEqual(mods, ["touch6_check.py", "touch6_modelo.py"])
    def test_copia_profunda_nao_muta_pass(self):
        p = load("pass-desenho.json"); q = copy.deepcopy(p)
        q["hipoteses"] = q["hipoteses"][:-1]
        self.assertTrue(self.avaliar(q)["bloqueadores"])
        self.assertEqual(self.avaliar(p)["bloqueadores"], [])

if __name__ == "__main__":
    unittest.main()
