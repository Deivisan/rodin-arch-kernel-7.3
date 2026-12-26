#!/usr/bin/env python3
"""Testes offline w2-73-touch2: protocolo/estados, DAG, quarentenas."""
import copy, importlib.util, json, unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w2-73-touch2"
spec = importlib.util.spec_from_file_location("check_touch2", LANE / "check_touch2.py")
ck = importlib.util.module_from_spec(spec); spec.loader.exec_module(ck)
load = lambda n: json.loads((LANE / "fixtures" / n).read_text())  # noqa: E731
matriz = lambda: json.loads((LANE / "matriz.json").read_text())  # noqa: E731

class Touch2_73(unittest.TestCase):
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
            self.assertEqual(r["veredito"], "BLOQUEADO_NAO_FLASHABLE_TOUCH2", f.name)
    def test_matriz_flags_e_proibidos(self):
        m = matriz()
        self.assertIs(m["executar"], False); self.assertIs(m["authorizes"], False)
        self.assertIs(m["declares_fix"], False); self.assertIs(m["hypothesis_only"], True)
        self.assertEqual(m["estado_geral"], "NAO-FLASHABLE")
        self.assertTrue({"flash_reboot_ufs", "escrita_spi_real", "raw_forcado",
                         "declarar_fix", "habilitar_irq_hw",
                         "carregar_firmware_hw", "reset_real_hw"}
                        <= set(m["proibidos_sempre"]))
    def test_matriz_itens_completos(self):
        m = matriz(); ids = [i["id"] for i in m["itens"]]
        self.assertEqual(len(ids), len(set(ids))); self.assertGreaterEqual(len(ids), 12)
        for i in m["itens"]:
            self.assertTrue(i["gate"].strip() and i["evidencia"].strip(), i["id"])
            self.assertIn(i["estado"], ("quarentena", "desenho"), i["id"])
            self.assertEqual(i["acoes_permitidas"], [], i["id"])
            self.assertTrue(set(i["depende_de"]) <= set(ids), i["id"])
    def test_quarentenas_protocolo(self):
        q = {i["id"] for i in matriz()["itens"] if i["estado"] == "quarentena"}
        self.assertTrue({"registradores-protocolo", "checksum-integridade-frame",
                         "gesto-wake-tela-apagada", "suporte-stylus"} <= q)
    def test_sequencia_topologica_matriz(self):
        m = matriz(); pos = {k: n for n, k in enumerate(m["sequencia_topologica"])}
        self.assertEqual(sorted(pos), sorted(i["id"] for i in m["itens"]))
        for i in m["itens"]:
            for d in i["depende_de"]:
                self.assertLess(pos[d], pos[i["id"]], f"{d}->{i['id']}")
    def test_sequencia_fora_de_ordem_bloqueia(self):
        p = load("pass-desenho.json")
        p["sequencia"].remove("parser-frame-sintetico")
        p["sequencia"].insert(0, "parser-frame-sintetico")
        self.assertTrue(any(b.startswith("sequencia_fora_de_ordem")
                            for b in self.avaliar(p)["bloqueadores"]))
    def test_dependencia_removida_bloqueia(self):
        p = load("pass-desenho.json")
        for i in p["itens"]:
            if i["id"] == "ack-irq-e-coalescing": i["depende_de"] = []
        self.assertIn("depende_de_diverge_matriz:ack-irq-e-coalescing",
                      self.avaliar(p)["bloqueadores"])
    def test_assertados_sem_fonte_bloqueiam(self):
        for campo, valor in (("chip_assertado", "GT0000"),
                             ("compatible_assertado", "goodix,x"),
                             ("registradores_assertados", {"cmd": 0}),
                             ("timings_assertados", {"reset_ms": 10}),
                             ("resolucao_assertada", [1080, 2400]),
                             ("storm_limite_por_segundo", 200)):
            p = load("pass-desenho.json"); p[campo] = valor
            self.assertTrue(self.avaliar(p)["bloqueadores"], campo)
    def test_frame_real_bloqueia(self):
        p = load("pass-desenho.json"); p["frame_real_usado"] = True
        self.assertIn("frame_real_nao_false", self.avaliar(p)["bloqueadores"])
        p = load("pass-desenho.json"); p["apenas_frame_sintetico"] = False
        self.assertIn("apenas_frame_sintetico_nao_true", self.avaliar(p)["bloqueadores"])
    def test_autorizacoes_hw_bloqueiam(self):
        for f in ck.AUTORIZACOES:
            p = load("pass-desenho.json"); p[f] = True
            self.assertIn(f"{f}_nao_false", self.avaliar(p)["bloqueadores"], f)
    def test_diagnostico_ausente_bloqueia(self):
        p = load("pass-desenho.json"); p["diagnosticos"] = p["diagnosticos"][:-1]
        self.assertIn("diagnosticos_obrigatorios_ausentes",
                      self.avaliar(p)["bloqueadores"])
    def test_acoes_por_item_bloqueiam(self):
        p = load("pass-desenho.json"); p["itens"][0]["acoes_permitidas"] = ["reset_real"]
        self.assertTrue(any(b.startswith("acoes_permitidas_nao_vazias")
                            for b in self.avaliar(p)["bloqueadores"]))
    def test_vazio_e_tipos_errados_fail_closed(self):
        for p in ({}, None, [], {"itens": "goodix"}, {"executar": 0, "authorizes": 0},
                  {"sequencia": "x", "diagnosticos": 1}):
            self.assertTrue(self.avaliar(copy.deepcopy(p))["bloqueadores"], repr(p))
if __name__ == "__main__":
    unittest.main()
