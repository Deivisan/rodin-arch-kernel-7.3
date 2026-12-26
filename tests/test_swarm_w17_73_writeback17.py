"""w17-73-writeback17: writeback presenca null, sem flush alegado."""
import copy
import importlib.util
import json
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w17-73-writeback17"
_s = importlib.util.spec_from_file_location(
    "writeback17_checker", LAB / "writeback17_checker.py")
chk = importlib.util.module_from_spec(_s)
_s.loader.exec_module(chk)
P = chk.P


class TestW1773Writeback17(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ref = json.loads((LAB / "matriz.json").read_text())
        cls.doc = (ROOT / "docs/swarm/w17-73-writeback17.md").read_text()

    def mut(self, fn):
        d = copy.deepcopy(self.ref)
        fn(d)
        return chk.validar(d)

    def cel(self, d, no, gate):
        return next(c for c in d["matriz"] if c["no"] == no and c["gate"] == gate)

    def test_01_matriz_valida(self):
        self.assertEqual(chk.validar(self.ref), [])

    def test_02_travas(self):
        r = self.ref
        self.assertFalse(r["authorizes"]); self.assertFalse(r["flashable"])
        self.assertFalse(r["executar"])
        self.assertFalse(r["flush_alegado"])
        self.assertEqual(r["hw"], 0); self.assertEqual(r["acoes_agora"], [])

    def test_03_identidade_placar(self):
        self.assertEqual(self.ref["lane"], "w17-73-writeback17")
        self.assertEqual(self.ref["kernel"], "7.3")
        self.assertEqual(self.ref["base"], "f31aa90")
        self.assertEqual(self.ref["placar"], [54, 190])

    def test_04_presenca_null_todos_nos(self):
        for n in self.ref["nos"]:
            self.assertIsNone(n["presenca"], n["id"])
            self.assertIsNone(n["config_presenca"], n["id"])
            self.assertIsNone(n["valor_atual"], n["id"])

    def test_05_matriz_completa_12x5(self):
        self.assertEqual(len(self.ref["nos"]), 12)
        self.assertEqual(len(self.ref["matriz"]), 60)
        self.assertEqual({(c["no"], c["gate"]) for c in self.ref["matriz"]},
                         {(n["id"], g) for n in self.ref["nos"] for g in P.GATES})

    def test_06_proibido_todos_gates(self):
        for no in ("flush-real", "escrever-sysctl-vm-real"):
            self.assertEqual([c["status"] for c in self.ref["matriz"] if c["no"] == no],
                             ["proibido"] * 5)

    def test_07_tbd_bloqueado_apos_g0(self):
        for n in self.ref["nos"]:
            if n["teto"] == "tbd":
                sts = [c["status"] for c in self.ref["matriz"] if c["no"] == n["id"]]
                self.assertEqual(sts, ["tbd"] + ["bloqueado"] * 4, n["id"])

    def test_08_vocabulario_fechado(self):
        self.assertEqual({c["status"] for c in self.ref["matriz"]},
                         {"proibido", "bloqueado", "tbd", "desenho"})

    def test_09_fixtures(self):
        fx = sorted((LAB / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(fx), 12)
        for f in fx:
            erros = chk.validar_fixture(json.loads(f.read_text()))
            self.assertEqual(bool(erros), f.name.startswith("fail-"), f.name)

    def test_10_fixture_mensagens(self):
        def de(n):
            return " ".join(chk.validar_fixture(
                json.loads((LAB / "fixtures" / n).read_text())))
        self.assertIn("presenca nao-null", de("fail-presenca-nao-null.json"))
        self.assertIn("proibido em todos os gates", de("fail-proibido-desenho-g4.json"))
        self.assertIn("celula ausente", de("fail-celula-ausente.json"))
        self.assertIn("contrabando", de("fail-contrabando.json"))
        self.assertIn("dirty_ratio alegado", de("fail-dirty-ratio-numerico.json"))
        self.assertIn("dirty_expire_centisecs alegado", de("fail-expire-numerico.json"))
        self.assertIn("contador writeback alegado", de("fail-contador-inventado.json"))
        self.assertIn("meminfo writeback alegado", de("fail-meminfo-alegado.json"))
        self.assertIn("threads flusher alegadas", de("fail-flusher-alegado.json"))

    def test_11_mutacoes_travas(self):
        for fn in (lambda d: d.update(authorizes=True),
                   lambda d: d.update(flush_alegado=True),
                   lambda d: d.update(hw=True),
                   lambda d: d.update(acoes_agora=["sync"]),
                   lambda d: d["gates"][0].update(flush_real=True)):
            self.assertTrue(self.mut(fn))

    def test_12_mutacoes_presenca_e_status(self):
        def no(d, nid):
            return next(n for n in d["nos"] if n["id"] == nid)
        for fn in (lambda d: no(d, "paginas-sujas-vigentes").update(presenca="sim"),
                   lambda d: no(d, "dirty-background-sysctl").update(valor_atual=10),
                   lambda d: self.cel(d, "writeback-vigente", "G1").update(status="desenho"),
                   lambda d: self.cel(d, "pagina-suja-conceito", "G0").update(status="ativo"),
                   lambda d: d.update(campo_extra=1)):
            self.assertTrue(self.mut(fn))

    def test_13_doc_travas(self):
        for termo in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                      "flush_alegado=false", "presenca null",
                      "54/190", "f31aa90", "proibido", "Nao rodado"):
            self.assertIn(termo, self.doc)

    def test_14_gates_sem_flip_flush_real(self):
        self.assertEqual([g["id"] for g in self.ref["gates"]], P.GATES)
        for g in self.ref["gates"]:
            self.assertFalse(g["flip"]); self.assertFalse(g["flush_real"])


if __name__ == "__main__":
    unittest.main()
