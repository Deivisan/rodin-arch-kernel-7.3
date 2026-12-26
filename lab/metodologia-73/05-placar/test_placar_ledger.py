#!/usr/bin/env python3
import copy
import hashlib
import json
import pathlib
import tempfile
import unittest

import check_placar_ledger as chk

HERE = pathlib.Path(__file__).parent
BASE = json.loads((HERE / "ledger.json").read_text())


def mut(fn):
    led = copy.deepcopy(BASE)
    fn(led)
    return chk.validate(led)


def first_attributed(led):
    return next(c for c in led["cells"]
                if c["status"] == "attributed-legacy")


class TestLedger(unittest.TestCase):
    def test_base_pass(self):
        self.assertEqual(chk.validate(copy.deepcopy(BASE)), [])

    def test_invariante(self):
        self.assertEqual(BASE["decomposed"] + BASE["unattributed"], 54)
        self.assertEqual(len(BASE["cells"]), 190)
        self.assertEqual(len({c["cell_id"] for c in BASE["cells"]}), 190)

    def test_pct_inflado(self):
        self.assertTrue(mut(lambda l: l["score"].update(pct_x100=2843)))

    def test_numerador_inflado(self):
        self.assertTrue(mut(lambda l: l["score"].update(offline_numerator=55)))

    def test_hw_inventado(self):
        self.assertTrue(mut(lambda l: l["score"].update(hw_numerator=1)))

    def test_bool_e_string(self):
        self.assertTrue(mut(lambda l: l["score"].update(offline_numerator=True)))
        self.assertTrue(mut(lambda l: l.update(decomposed="22")))

    def test_unattributed_quebrado(self):
        self.assertTrue(mut(lambda l: l.update(unattributed=l["unattributed"] - 1)))

    def test_double_count_ref(self):
        def f(l):
            a = [c for c in l["cells"] if c["status"] == "attributed-legacy"]
            a[1]["evidence"]["ref"] = a[0]["evidence"]["ref"]
        self.assertTrue(mut(f))

    def test_cell_duplicada(self):
        def f(l):
            l["cells"][1] = copy.deepcopy(l["cells"][0])
        self.assertTrue(mut(f))

    def test_celula_removida_e_extra(self):
        self.assertTrue(mut(lambda l: l["cells"].pop()))
        def f(l):
            extra = copy.deepcopy(l["cells"][0])
            extra.update(cell_id="boot-dt/extra", dim="extra")
            l["cells"].append(extra)
        self.assertTrue(mut(f))

    def test_atribuida_sem_prova(self):
        def f(l):
            first_attributed(l)["evidence"] = None
        self.assertTrue(mut(f))

    def test_rc_nao_zero_e_sha_curto(self):
        self.assertTrue(mut(lambda l: first_attributed(l)["evidence"].update(rc=1)))
        self.assertTrue(mut(lambda l: first_attributed(l)["evidence"].update(sha256="abc")))

    def test_ref_absoluta_e_dotdot(self):
        self.assertTrue(mut(lambda l: first_attributed(l)["evidence"].update(ref="/etc/passwd")))
        self.assertTrue(mut(lambda l: first_attributed(l)["evidence"].update(ref="../x.py")))

    def test_kind_nao_casa_dim(self):
        # presenca de DTS nao prova celula: kind fora do mapa da dim
        self.assertTrue(mut(lambda l: first_attributed(l)["evidence"].update(kind="dt-presence")))

    def test_not_credited_com_evidencia(self):
        def f(l):
            c = next(c for c in l["cells"] if c["status"] == "not-credited")
            c["evidence"] = {"kind": "test", "ref": "tests/x.py", "rc": 0,
                             "command": "x", "sha256": "0" * 64}
        self.assertTrue(mut(f))

    def test_g5_pass_e_flashable(self):
        self.assertTrue(mut(lambda l: l["gates"].update(G5="pass")))
        self.assertTrue(mut(lambda l: l.update(flashable=True)))

    def test_chave_desconhecida_e_subsistema_removido(self):
        self.assertTrue(mut(lambda l: l.update(extra=1)))
        self.assertTrue(mut(lambda l: l["subsystems"].pop()))

    def test_fixtures_negativas(self):
        # fixtures/*.json: mutacao declarada tem que reprovar (BLOCKED)
        files = sorted((HERE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(files), 8)
        for p in files:
            fx = json.loads(p.read_text())
            self.assertEqual(fx["expect"], "BLOCKED", p.name)
            def apply(led, fx=fx):
                if fx["op"] == "set":
                    node = led
                    for k in fx["path"][:-1]:
                        node = node[k]
                    node[fx["path"][-1]] = fx["value"]
                elif fx["op"] == "set_first_evidence":
                    first_attributed(led)["evidence"][fx["field"]] = fx["value"]
                else:
                    raise AssertionError(f"op desconhecida {fx['op']}")
            self.assertTrue(mut(apply), f"fixture {p.name} passou (devia BLOCKED)")

    def test_clocks_test_revogado_sem_rc0(self):
        # lane09: test_clk_mt6899 rc=1 no HEAD -> celula nao creditada
        cell = next(c for c in BASE["cells"] if c["cell_id"] == "clocks/test")
        self.assertEqual(cell["status"], "not-credited")
        self.assertIsNone(cell["evidence"])
        self.assertTrue(any("clocks/test" in r and "REVOGADO" in r
                            for r in BASE["rejected_attempts"]))

    def test_repo_sha_confere_e_diverge(self):
        with tempfile.TemporaryDirectory() as td:
            repo = pathlib.Path(td)
            led = copy.deepcopy(BASE)
            for c in led["cells"]:
                if c["status"] == "attributed-legacy":
                    p = repo / c["evidence"]["ref"]
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(b"prova")
                    c["evidence"]["sha256"] = hashlib.sha256(b"prova").hexdigest()
            self.assertEqual(chk.validate(led, repo=repo), [])
            p = repo / first_attributed(led)["evidence"]["ref"]
            p.write_bytes(b"adulterado")
            self.assertTrue(chk.validate(led, repo=repo))


if __name__ == "__main__":
    unittest.main()
