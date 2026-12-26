import copy
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
LANE = RAIZ / "lab" / "swarm" / "w12-73-usb12"
sys.path.insert(0, str(LANE))
from usb12_checker import usb12_avaliar, usb12_mutar, usb12_validar  # noqa: E402
from usb12_model import USB12_ELEMENTOS, USB12_GATES  # noqa: E402

SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestUsb12(unittest.TestCase):
    def test_spec_pass(self):
        self.assertEqual(usb12_validar(SPEC), [])
        self.assertFalse(SPEC["authorizes"])
        self.assertEqual(SPEC["hw_proof"], 0)
        self.assertEqual(SPEC["status"], "NAO-FLASHABLE")

    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)
        for arq in arquivos:
            spec = json.loads(arq.read_text(encoding="utf-8"))
            erros = usb12_validar(spec)
            if arq.name == "pass.json":
                self.assertEqual(erros, [], arq.name)
            else:
                self.assertTrue(erros, arq.name)

    def test_negativos_mutacao(self):
        casos = [
            (["authorizes"], True), (["authorizes"], "false"),
            (["flash_authorized"], True), (["hw_proof"], True),
            (["hw_proof"], -1), (["referencia_66", "drops_73"], 0),
            (["referencia_66", "como_prova_73"], True),
            (["device", "id_product"], 1), (["device", "serial"], "x"),
            (["composicao", "simultaneo_executado"], True),
            (["composicao", "udc"], "u"), (["config", "b_max_power"], 100),
            (["herdado", "maximum_speed"], "SuperSpeed"),
            (["herdado", "phy"], "TPHY"), (["configfs_desenho", "aplicado"], True),
            (["provas", "sha256_evidencia"], "0" * 64),
        ]
        self.assertGreaterEqual(len(casos), 12)
        for caminho, valor in casos:
            self.assertTrue(usb12_validar(usb12_mutar(SPEC, caminho, valor)), caminho)

    def test_vazio_e_tipos(self):
        for ruim in ({}, [], None, "false", 0, True):
            self.assertTrue(usb12_validar(ruim))

    def test_composto_quatro_interfaces(self):
        self.assertEqual(SPEC["config"]["b_num_interfaces"], 4)
        self.assertEqual([i["numero"] for i in SPEC["interfaces"]], [0, 1, 2, 3])
        self.assertEqual(SPEC["composicao"]["funcoes"], ["ecm", "acm"])
        self.assertTrue(SPEC["composicao"]["simultaneo_no_desenho"])
        self.assertFalse(SPEC["composicao"]["simultaneo_executado"])

    def test_iads_sem_sobreposicao(self):
        cobertas = []
        for iad in SPEC["iads"]:
            cobertas += list(range(iad["b_first_interface"],
                                   iad["b_first_interface"] + iad["b_interface_count"]))
        self.assertEqual(cobertas, [0, 1, 2, 3])

    def test_altsettings_ecm_acm(self):
        ecm_data, acm_data = SPEC["interfaces"][1], SPEC["interfaces"][3]
        self.assertEqual(ecm_data["altsettings"][0]["endpoints"], [])
        self.assertEqual(len(ecm_data["altsettings"][1]["endpoints"]), 2)
        self.assertEqual(len(acm_data["altsettings"]), 1)
        self.assertEqual(len(acm_data["altsettings"][0]["endpoints"]), 2)

    def test_endpoints_unicos_e_tetos(self):
        eps = SPEC["endpoints"]
        self.assertEqual(len({e["nome"] for e in eps}), 6)
        for e in eps:
            self.assertIsNone(e["endereco"])
            self.assertLessEqual(e["teto_bytes"], 512 if e["tipo"] == "bulk" else 64)
        for funcao in ("ecm", "acm"):
            papeis = {(e["tipo"], e["direcao"]) for e in eps if e["funcao"] == funcao}
            self.assertEqual(papeis, {("interrupt", "in"), ("bulk", "in"), ("bulk", "out")})

    def test_referencia_66_so_referencia(self):
        ref = SPEC["referencia_66"]
        self.assertEqual(ref["ecm_drops"], 0)
        self.assertTrue(ref["somente_referencia"])
        self.assertIsNone(ref["drops_73"])
        self.assertIsNone(ref["throughput_73"])

    def test_ordem_e_teardown_inverso(self):
        cf = SPEC["configfs_desenho"]
        self.assertEqual(cf["teardown"], list(reversed(cf["ordem"])))
        self.assertEqual(cf["ordem"][-1], "vincular-udc-desenho")
        ruim = copy.deepcopy(SPEC)
        ruim["configfs_desenho"]["ordem"] = list(reversed(cf["ordem"]))
        self.assertTrue(usb12_validar(ruim))

    def test_matriz_60_celulas(self):
        m = SPEC["matriz_elemento_gate"]
        self.assertEqual(list(m), USB12_ELEMENTOS)
        celulas = [v for linha in m.values() for v in linha]
        self.assertEqual(len(celulas), 60)
        self.assertTrue(set(celulas) <= {"B", "P"})

    def test_gates_combinacoes_nunca_autoriza(self):
        for elemento in USB12_ELEMENTOS:
            for n in range(len(USB12_GATES) + 1):
                for combo in itertools.combinations(USB12_GATES, n):
                    r = usb12_avaliar(SPEC, elemento, combo)
                    self.assertFalse(r["authorizes"])
                    self.assertEqual(r["hw_proof"], 0)

    def test_avaliar_desconhecido_fail_closed(self):
        self.assertTrue(usb12_avaliar(SPEC, "host-otg")["erros"])
        self.assertTrue(usb12_avaliar(SPEC, "enumeracao", ["gate-x"])["erros"])
        self.assertFalse(usb12_avaliar(SPEC, "host-otg")["authorizes"])

    def test_cli_rc(self):
        ok = subprocess.run([sys.executable, str(LANE / "usb12_checker.py"),
                             str(LANE / "spec.json")], capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run([sys.executable, str(LANE / "usb12_checker.py"),
                               str(LANE / "fixtures" / "fail-vazio.json")],
                              capture_output=True, text=True)
        self.assertNotEqual(ruim.returncode, 0)
        sem = subprocess.run([sys.executable, str(LANE / "usb12_checker.py")],
                             capture_output=True, text=True)
        self.assertNotEqual(sem.returncode, 0)
        falta = subprocess.run([sys.executable, str(LANE / "usb12_checker.py"),
                                str(LANE / "nao-existe.json")],
                               capture_output=True, text=True)
        self.assertNotEqual(falta.returncode, 0)

    def test_doc(self):
        doc = (RAIZ / "docs" / "swarm" / "w12-73-usb12.md").read_text(encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false", "ECM+ACM",
                       "0 drops", "só referência", "60 células"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
