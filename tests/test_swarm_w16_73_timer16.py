"""Testes timer16: presenca timer/hrtimer null, sem latencia, NO_GO."""
import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w16-73-timer16"
sys.path.insert(0, str(LANE))
import timer16_check as chk  # noqa: E402
import timer16_model as m  # noqa: E402


def spec_ok():
    return json.loads((LANE / "timer16_spec.json").read_text(encoding="utf-8"))


class Timer16Positivo(unittest.TestCase):
    def test_spec_valida_no_go(self):
        s = spec_ok()
        self.assertEqual(chk.validar(s), [])
        self.assertEqual(s["verdict"], "NO_GO_PRESENCA_TIMER_HRTIMER")
        self.assertIs(s["nao_flashable"], True)
        self.assertIs(s["authorizes"], False)
        self.assertEqual((s["hw"], s["prova_hw"]), (0, 0))

    def test_presenca_null_em_todas_as_linhas(self):
        matriz = spec_ok()["matriz"]
        self.assertEqual(len(matriz), len(m.LINHAS))
        self.assertGreaterEqual(len(matriz), 20)
        for linha in matriz:
            self.assertIsNone(linha["presenca"], linha["id"])
            self.assertIs(linha["provado"], False, linha["id"])

    def test_sem_latencia_alegada(self):
        lat = spec_ok()["latencia"]
        self.assertIs(lat["alegada"], False)
        self.assertIsNone(lat["valor"])
        self.assertIsNone(lat["fonte"])

    def test_cobertura_categorias_e_fontes(self):
        s = spec_ok()
        self.assertEqual(sum(s["cobertura_categorias"].values()),
                         len(m.LINHAS))
        self.assertEqual(set(s["cobertura_categorias"]), set(m.CATEGORIAS))
        self.assertTrue(all(v > 0 for v in
                            s["cobertura_categorias"].values()))
        self.assertEqual(sum(s["cobertura_fontes"].values()), len(m.LINHAS))

    def test_ordem_topologica_respeita_dependencias(self):
        ordem = spec_ok()["ordem_topologica"]
        pos = {i: n for n, i in enumerate(ordem)}
        self.assertEqual(set(ordem), {l[0] for l in m.LINHAS})
        for linha in m.LINHAS:
            for dep in linha[5]:
                self.assertLess(pos[dep], pos[linha[0]])

    def test_prontidao_fail_closed(self):
        p = spec_ok()["prontidao"]
        self.assertEqual(p["prontos_para_uso"], 0)
        self.assertEqual(p["presenca_null"], p["total"])
        self.assertEqual(p["bloqueados"], p["total"])
        self.assertEqual(p["presenca_conhecida"], 0)

    def test_nao_duplica_timer12(self):
        s = spec_ok()
        for linha in s["matriz"]:
            for tok in m.TOKENS_TIMER12:
                self.assertNotIn(tok, linha["id"])
        self.assertTrue(all("timer12" in x for x in s["fora_de_escopo"]))
        for chave in ("cntfrq", "clocksource", "clockevent"):
            self.assertNotIn(chave, s)

    def test_gates_todos_pendentes(self):
        gates = spec_ok()["gates"]
        self.assertEqual([g["id"] for g in gates], list(m.GATES))
        self.assertTrue(all(g["status"] == "pendente"
                            and g["fecha_offline"] is False for g in gates))
        gates_linha = {l["gate"] for l in spec_ok()["matriz"]}
        self.assertTrue(gates_linha.issubset(set(m.GATES)))

    def test_cli_pass_e_fixtures_rc1(self):
        ok = subprocess.run([sys.executable, str(LANE / "timer16_check.py")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NO_GO", ok.stdout)
        fixtures = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fixtures), 12)
        for fx in fixtures:
            r = subprocess.run([sys.executable, str(LANE / "timer16_check.py"),
                                "--fixture", str(fx)],
                               capture_output=True, text=True)
            self.assertEqual(r.returncode, 1, fx.name)

    def test_scan_so_lane_sem_vazamento(self):
        proibidos = ("/" + "home/", "10" + "0.", "BEGIN " + "PRIVATE")
        alvos = list(LANE.rglob("*")) + [
            ROOT / "docs/swarm/w16-73-timer16.md", Path(__file__)]
        for p in alvos:
            if p.is_file() and p.suffix in (".py", ".json", ".md"):
                texto = p.read_text(encoding="utf-8")
                for termo in proibidos:
                    self.assertNotIn(termo, texto, f"{termo} em {p.name}")


class Timer16Negativo(unittest.TestCase):
    """Cada mutacao tem de reprovar (fail-closed)."""

    def _reprova(self, fn):
        s = copy.deepcopy(spec_ok())
        fn(s)
        self.assertNotEqual(chk.validar(s), [])

    def test_neg_01_presenca_true(self):
        self._reprova(lambda s: s["matriz"][0].update(presenca=True))

    def test_neg_02_presenca_false_tambem_afirma(self):
        # false afirmaria ausencia sem fonte: tao proibido quanto true.
        self._reprova(lambda s: s["matriz"][0].update(presenca=False))

    def test_neg_03_presenca_zero_e_string(self):
        self._reprova(lambda s: s["matriz"][0].update(presenca=0))
        self._reprova(lambda s: s["matriz"][0].update(presenca="presente"))

    def test_neg_04_provado_true(self):
        self._reprova(lambda s: s["matriz"][0].update(provado=True))

    def test_neg_05_latencia_qualquer_forma(self):
        self._reprova(lambda s: s["latencia"].update(alegada=True))
        self._reprova(lambda s: s["latencia"].update(valor=1))
        self._reprova(lambda s: s["latencia"].update(valor="baixa"))
        self._reprova(lambda s: s["latencia"].update(fonte="estimativa"))

    def test_neg_06_authorizes(self):
        self._reprova(lambda s: s.update(authorizes=True))
        self._reprova(lambda s: s.update(authorizes="false"))

    def test_neg_07_hw_e_bool(self):
        self._reprova(lambda s: s.update(hw=1))
        self._reprova(lambda s: s.update(prova_hw=False))
        self._reprova(lambda s: s.update(nao_flashable=False))

    def test_neg_08_verdict_go(self):
        self._reprova(lambda s: s.update(verdict="GO"))

    def test_neg_09_linha_timer12(self):
        self._reprova(lambda s: s["matriz"][0].update(id="cntfrq-x"))
        self._reprova(lambda s: s.update(fora_de_escopo=[]))

    def test_neg_10_cobertura_e_ordem(self):
        self._reprova(lambda s: s["cobertura_categorias"].update(hrtimer=99))
        self._reprova(lambda s: s.update(
            ordem_topologica=list(reversed(s["ordem_topologica"]))))

    def test_neg_11_prontidao_e_dependencia(self):
        self._reprova(lambda s: s["prontidao"].update(prontos_para_uso=1))
        self._reprova(lambda s: s["matriz"][1].update(
            depende_de=["nao-existe"]))

    def test_neg_12_categoria_fonte_gate(self):
        self._reprova(lambda s: s["matriz"][0].update(categoria="outra"))
        self._reprova(lambda s: s["matriz"][0].update(fonte_esperada="chute"))
        self._reprova(lambda s: s["gates"][0].update(status="fechado"))
        self._reprova(lambda s: s["gates"][0].update(fecha_offline=True))

    def test_neg_13_chaves_e_vazio(self):
        self._reprova(lambda s: s.update(extra=1))
        self._reprova(lambda s: s.pop("matriz"))
        self._reprova(lambda s: s.update(matriz=[]))
        self._reprova(lambda s: s.update(proibido=[]))
        self.assertNotEqual(chk.validar({}), [])
        self.assertNotEqual(chk.validar([]), [])
        self.assertNotEqual(chk.validar("false"), [])

    def test_neg_14_ciclo_no_modelo(self):
        ciclo = (("a", "hrtimer", "fonte-7.3", "g", "c", ("b",)),
                 ("b", "hrtimer", "fonte-7.3", "g", "c", ("a",)))
        with self.assertRaises(ValueError):
            m.ordem_topologica(ciclo)


if __name__ == "__main__":
    unittest.main()
