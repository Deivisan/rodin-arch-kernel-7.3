#!/usr/bin/env python3
"""Testes offline w4-73-touch4: integracao, DAG, quarentenas, allowlist."""
import copy, importlib.util, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w4-73-touch4"
spec = importlib.util.spec_from_file_location("check_touch4", LANE / "check_touch4.py")
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731

class Touch4_73(unittest.TestCase):
    def avaliar(self, p):
        r = ck.avaliar(p)
        for f in ("executar", "authorizes", "declares_fix") + ck.AUTORIZACOES:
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
            self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH4", f.name)
    def test_matriz_flags_e_proibidos(self):
        m = matriz()
        self.assertIs(m["executar"], False); self.assertIs(m["authorizes"], False)
        self.assertIs(m["declares_fix"], False); self.assertIs(m["hypothesis_only"], True)
        self.assertEqual(m["estado_geral"], "NAO-FLASHABLE")
        self.assertTrue({"flash_reboot_ufs", "escrita_spi_real", "raw_forcado",
                         "declarar_fix", "habilitar_irq_hw",
                         "carregar_firmware_hw", "reset_real_hw",
                         "injetar_falha_hw", "habilitar_wake_hw",
                         "usar_trace_real", "probe_hw", "abrir_evdev_hw",
                         "alterar_dt_hw"} <= set(m["proibidos_sempre"]))
    def test_matriz_itens_completos(self):
        m = matriz(); ids = [i["id"] for i in m["itens"]]
        self.assertEqual(len(ids), len(set(ids))); self.assertGreaterEqual(len(ids), 12)
        for i in m["itens"]:
            self.assertTrue(i["gate"].strip() and i["evidencia"].strip(), i["id"])
            self.assertIn(i["estado"], ("quarentena", "desenho"), i["id"])
            self.assertEqual(i["acoes_permitidas"], [], i["id"])
            self.assertTrue(set(i["depende_de"]) <= set(ids), i["id"])
    def test_quarentenas(self):
        q = {i["id"] for i in matriz()["itens"] if i["estado"] == "quarentena"}
        self.assertTrue({"quarentena-chip-protocolo", "quarentena-eletrica-dt",
                         "gesto-wake-quarentena", "stylus-quarentena"} <= q)
    def test_obrigatorios_minimos(self):
        m = matriz()
        self.assertGreaterEqual(len(m["diagnosticos_obrigatorios"]), 12)
        self.assertGreaterEqual(len(m["cenarios_obrigatorios"]), 12)
        self.assertGreaterEqual(len(m["invariantes_obrigatorias"]), 12 - 1)
    def test_sequencia_topologica_matriz(self):
        m = matriz(); pos = {k: n for n, k in enumerate(m["sequencia_topologica"])}
        self.assertEqual(sorted(pos), sorted(i["id"] for i in m["itens"]))
        for i in m["itens"]:
            for d in i["depende_de"]:
                self.assertLess(pos[d], pos[i["id"]], f"{d}->{i['id']}")
    def test_sequencia_fora_de_ordem_bloqueia(self):
        p = load("pass-desenho.json")
        p["sequencia"].remove("cleanup-erro-simetrico")
        p["sequencia"].insert(0, "cleanup-erro-simetrico")
        self.assertTrue(any(b.startswith("sequencia_fora_de_ordem")
                            for b in self.avaliar(p)["bloqueadores"]))
    def test_dependencia_divergente_bloqueia(self):
        for mut in (lambda i: i.update(depende_de=[]),
                    lambda i: i.update(depende_de=i["depende_de"] + ["stylus-quarentena"])):
            p = load("pass-desenho.json")
            mut(next(i for i in p["itens"] if i["id"] == "cleanup-erro-simetrico"))
            self.assertIn("depende_de_diverge_matriz:cleanup-erro-simetrico",
                          self.avaliar(p)["bloqueadores"])
    def test_assertados_sem_fonte_bloqueiam(self):
        for campo, valor in (("chip_assertado", "chip-inventado"),
                             ("compatible_assertado", "goodix,inventado"),
                             ("registradores_assertados", {"cmd": 0}),
                             ("checksum_assertado", "crc-inventado"),
                             ("timings_assertados", {"reset_ms": 10}),
                             ("resolucao_assertada", [1080, 2400]),
                             ("max_slots_assertado", 10),
                             ("storm_limite_por_segundo", 200),
                             ("palm_limiar_assertado", 42),
                             ("tentativas_reset_max", 3),
                             ("coalescing_janela_us", 1000),
                             ("spi_mode_assertado", 0),
                             ("spi_frequencia_max_assertada", 10000000),
                             ("irq_trigger_assertado", "falling"),
                             ("reset_polaridade_assertada", "active-low"),
                             ("alimentacao_assertada", ["vdd"]),
                             ("firmware_nome_assertado", "fw-inventado.bin"),
                             ("pinctrl_assertado", "default"),
                             ("clock_assertado", "clk-inventado")):
            p = load("pass-desenho.json"); p[campo] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
    def test_real_e_nao_modelado_bloqueiam(self):
        for campo, valor in (("frame_real_usado", True), ("trace_real_usado", True),
                             ("apenas_frame_sintetico", False),
                             ("apenas_corpus_sintetico", False),
                             ("fuzz_deterministico", False),
                             ("replay_deterministico", False),
                             ("modelo_exaustivo", False),
                             ("rastreabilidade_completa", False),
                             ("cleanup_simetrico_modelado", False),
                             ("lock_ordering_modelado", False)):
            p = load("pass-desenho.json"); p[campo] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
    def test_autorizacoes_hw_bloqueiam(self):
        for f in ck.AUTORIZACOES:
            p = load("pass-desenho.json"); p[f] = True
            self.assertIn(f"{f}_nao_false", self.avaliar(p)["bloqueadores"], f)
    def test_obrigatorios_divergentes_bloqueiam(self):
        for campo in ("diagnosticos", "cenarios_sinteticos", "invariantes",
                      "proibidos_quarentena"):
            for mut in (lambda v: v[:-1], lambda v: v + [v[0]],
                        lambda v: v + ["inventado"]):
                p = load("pass-desenho.json"); p[campo] = mut(p[campo])
                self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
    def test_allowlist_campos_desconhecidos(self):
        p = load("pass-desenho.json"); p["campo_inventado"] = True
        self.assertIn("campo_desconhecido:campo_inventado",
                      self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["itens"][0]["extra"] = True
        self.assertTrue(any(b.startswith("item_campo_desconhecido")
                            for b in self.avaliar(p)["bloqueadores"]))
    def test_acoes_por_item_bloqueiam(self):
        p = load("pass-desenho.json"); p["itens"][0]["acoes_permitidas"] = ["probe_hw"]
        self.assertTrue(any(b.startswith("acoes_permitidas_nao_vazias")
                            for b in self.avaliar(p)["bloqueadores"]))
    def test_quarentena_violada_bloqueia(self):
        for q in ("quarentena-chip-protocolo", "quarentena-eletrica-dt",
                  "gesto-wake-quarentena", "stylus-quarentena"):
            p = load("pass-desenho.json")
            next(i for i in p["itens"] if i["id"] == q)["estado"] = "desenho"
            self.assertIn(f"quarentena_violada:{q}", self.avaliar(p)["bloqueadores"])
    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], {"itens": "goodix"}, {"executar": 0, "authorizes": 0},
                  {"sequencia": "x", "diagnosticos": 1},
                  {"cenarios_sinteticos": [1], "invariantes": None}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"], repr(p))
if __name__ == "__main__":
    unittest.main()
