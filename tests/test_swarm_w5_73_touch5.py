#!/usr/bin/env python3
"""Testes offline w5-73-touch5: ameacas/privacidade/ciclo de vida."""
import copy, importlib.util, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-touch5"
spec = importlib.util.spec_from_file_location("touch5_check", LANE / "touch5_check.py")
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731

class Touch5_73(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in ("executar", "authorizes", "declares_fix") + tuple(ck.AUTORIZACOES):
            self.assertIs(r[f], False, f)
        self.assertIs(r["hypothesis_only"], True)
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
            self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH5", f.name)
    def test_matriz_flags_hw_proibidos(self):
        m = matriz()
        self.assertIs(m["executar"], False); self.assertIs(m["authorizes"], False)
        self.assertIs(m["declares_fix"], False); self.assertIs(m["hypothesis_only"], True)
        self.assertEqual(m["estado_geral"], "NAO-FLASHABLE"); self.assertEqual(m["hw"], 0)
        self.assertTrue({"flash_reboot_ufs","escrita_spi_real","raw_forcado","habilitar_irq_hw",
            "coletar_coordenadas_reais","exportar_telemetria","atualizar_firmware_hw",
            "rollback_hw","calibrar_hw","habilitar_debugfs_hw","push"} <= set(m["proibidos_sempre"]))
    def test_eixo_novo_vs_w1_w4(self):
        self.assertEqual(matriz()["eixo"], "ameacas_privacidade_ciclo_de_vida")
        ids = {i["id"] for i in matriz()["itens"]}
        self.assertTrue({"modelo-ameacas-pipeline","privacidade-coordenadas",
            "atualizacao-rollback","degradacao-segura","resposta-incidente"} <= ids)
    def test_itens_completos_dag(self):
        m = matriz(); ids = [i["id"] for i in m["itens"]]
        self.assertEqual(len(ids), len(set(ids))); self.assertGreaterEqual(len(ids), 20)
        for i in m["itens"]:
            self.assertTrue(i["gate"].strip() and i["evidencia"].strip(), i["id"])
            self.assertIn(i["estado"], ("quarentena", "desenho"), i["id"])
            self.assertEqual(i["acoes_permitidas"], [], i["id"])
            self.assertTrue(set(i["depende_de"]) <= set(ids), i["id"])
    def test_quarentenas_herdadas(self):
        q = {i["id"] for i in matriz()["itens"] if i["estado"] == "quarentena"}
        self.assertTrue({"quarentena-chip-protocolo","quarentena-eletrica-dt",
                         "gesto-wake-quarentena","stylus-quarentena"} <= q)
    def test_obrigatorios_minimos(self):
        m = matriz()
        self.assertGreaterEqual(len(m["diagnosticos_obrigatorios"]), 12)
        self.assertGreaterEqual(len(m["cenarios_obrigatorios"]), 12)
        self.assertGreaterEqual(len(m["invariantes_obrigatorias"]), 12)
        self.assertGreaterEqual(len(m["ameacas_obrigatorias"]), 8)
    def test_sequencia_topologica(self):
        m = matriz(); pos = {k: n for n, k in enumerate(m["sequencia_topologica"])}
        self.assertEqual(sorted(pos), sorted(i["id"] for i in m["itens"]))
        for i in m["itens"]:
            for d in i["depende_de"]:
                self.assertLess(pos[d], pos[i["id"]], f"{d}->{i['id']}")
    def test_sequencia_fora_de_ordem_bloqueia(self):
        p = load("pass-desenho.json")
        p["sequencia"].remove("gate-revisao-seguranca"); p["sequencia"].insert(0, "gate-revisao-seguranca")
        self.assertTrue(any(b.startswith("sequencia_fora_de_ordem") for b in self.avaliar(p)["bloqueadores"]))
    def test_dependencia_divergente_bloqueia(self):
        p = load("pass-desenho.json")
        next(i for i in p["itens"] if i["id"] == "degradacao-segura").update(depende_de=[])
        self.assertIn("depende_de_diverge_matriz:degradacao-segura", self.avaliar(p)["bloqueadores"])
    def test_parametros_assertados_bloqueiam(self):
        for campo in ("chip_assertado","compatible_assertado","firmware_versao",
                      "firmware_assinatura_esquema","limiar_storm_por_s","retencao_telemetria_dias","data_eol"):
            p = load("pass-desenho.json"); p[campo] = "inventado"
            self.assertIn("parametro_assertado_sem_fonte:"+campo, self.avaliar(p)["bloqueadores"], campo)
    def test_autorizacoes_hw_bloqueiam(self):
        for campo in ck.AUTORIZACOES:
            p = load("pass-desenho.json"); p[campo] = True
            self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
    def test_privacidade_obrigatoria(self):
        for campo in ("privacidade_minimizacao","sem_log_coordenadas","fail_closed"):
            p = load("pass-desenho.json"); p[campo] = False
            self.assertIn(campo+"_nao_true", self.avaliar(p)["bloqueadores"], campo)
    def test_campo_desconhecido_bloqueia(self):
        p = load("pass-desenho.json"); p["gpio"] = 9
        self.assertIn("campo_desconhecido:gpio", self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["itens"][0]["pino"] = 9
        self.assertIn("campo_item_desconhecido:pino", self.avaliar(p)["bloqueadores"])
    def test_ameaca_ausente_bloqueia(self):
        p = load("pass-desenho.json"); p["ameacas"] = p["ameacas"][:-1]
        self.assertIn("ameacas_diverge_obrigatorios", self.avaliar(p)["bloqueadores"])
    def test_plano_nao_objeto_fail_closed(self):
        r = self.avaliar(["flash"])
        self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH5")
if __name__ == "__main__":
    unittest.main()
