"""Testes w5-73-usb5: descritores gadget USB 7.3, authorizes=false."""
import copy
import importlib.util
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w5-73-usb5"
spec_mod = importlib.util.spec_from_file_location(
    "usb5_checker", LANE / "usb5_checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)  # >=12 negativas + pass
        self.assertEqual(len(arquivos), 38)
        for arq in arquivos:
            with self.subTest(fixture=arq.name):
                erros = checker.validar(
                    json.loads(arq.read_text(encoding="utf-8")))
                if arq.name.startswith("pass-"):
                    self.assertEqual(erros, [])
                else:
                    self.assertTrue(erros, f"{arq.name} deveria falhar")

    def test_spec_passa_e_vazio_falha(self):
        self.assertEqual(checker.validar(SPEC), [])
        self.assertTrue(checker.validar({}))
        self.assertTrue(checker.validar(None))
        self.assertTrue(checker.validar("false"))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "usb5_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run(
            [sys.executable, "-B", str(LANE / "usb5_checker.py"),
             str(LANE / "fixtures/fail-vid-inventado.json")],
            capture_output=True, text=True)
        self.assertNotEqual(ruim.returncode, 0)


class TestDeviceConfig(unittest.TestCase):
    def test_vid_pid_serial_null(self):
        dev = SPEC["device_descriptor"]
        self.assertIsNone(dev["id_vendor"])
        self.assertIsNone(dev["id_product"])
        self.assertIsNone(dev["bcd_device"])
        self.assertIsNone(dev["iserial_number"])
        self.assertIsNone(SPEC["strings"]["serial_number"])
        self.assertFalse(SPEC["strings"]["serial_derivado_de_hw"])

    def test_hs_sem_superspeed(self):
        self.assertEqual(SPEC["device_descriptor"]["bcd_usb"],
                         "2.00-desenho")
        self.assertEqual(SPEC["device_descriptor"]["bmax_packet_size0"], 64)
        self.assertEqual(SPEC["identidade_desenho"]["maximum_speed"],
                         "high-speed")
        self.assertFalse(SPEC["identidade_desenho"]["superspeed"])

    def test_config_sem_energia_inventada(self):
        cfg = SPEC["config_descriptor"]
        self.assertIsNone(cfg["bmax_power_ma"])
        self.assertIsNone(cfg["self_powered"])
        self.assertFalse(cfg["remote_wakeup"])
        self.assertEqual(cfg["bnum_interfaces_por_composicao"], 2)

    def test_comprimentos_canonicos(self):
        self.assertEqual(SPEC["comprimentos_canonicos"],
                         {"device": 18, "config": 9, "iad": 8,
                          "interface": 9, "endpoint": 7,
                          "cdc_functional_header": 5})


class TestComposicoes(unittest.TestCase):
    def test_ecm_xor_acm(self):
        self.assertEqual([c["funcoes"] for c in SPEC["composicoes"]],
                         [["ecm"], ["acm"]])
        self.assertFalse(SPEC["restricoes_endpoints"]
                         ["funcoes_simultaneas"])

    def test_classes_cdc(self):
        ecm, acm = SPEC["composicoes"]
        self.assertEqual(
            [(i["classe"], i["subclasse"], i["protocolo"])
             for i in ecm["interfaces"]],
            [("02", "06", "00"), ("0a", "00", "00"), ("0a", "00", "00")])
        self.assertEqual(
            [(i["classe"], i["subclasse"], i["protocolo"])
             for i in acm["interfaces"]],
            [("02", "02", "01"), ("0a", "00", "00")])

    def test_ecm_altsettings(self):
        ecm = SPEC["composicoes"][0]
        data = [i for i in ecm["interfaces"] if i["papel"] == "data"]
        self.assertEqual([(i["altsetting"], i["endpoints"]) for i in data],
                         [(0, []), (1, ["ecm-bulk-out", "ecm-bulk-in"])])
        acm_data = [i for i in SPEC["composicoes"][1]["interfaces"]
                    if i["papel"] == "data"]
        self.assertEqual([i["altsetting"] for i in acm_data], [0])

    def test_iad_e_numeracao(self):
        for comp in SPEC["composicoes"]:
            self.assertEqual(comp["iad"]["bfirst_interface"], 0)
            self.assertEqual(comp["iad"]["binterface_count"], 2)
            self.assertEqual(
                sorted({i["numero"] for i in comp["interfaces"]}), [0, 1])

    def test_endpoints_logicos_sem_endereco(self):
        for comp in SPEC["composicoes"]:
            self.assertEqual(
                checker.usb5_validar_endpoints(comp["endpoints"]), [])
            for ep in comp["endpoints"]:
                self.assertIsNone(ep["endereco"])
                self.assertIsNone(ep["wmaxpacket_real"])
                self.assertIsNone(ep["binterval"])
                teto = 512 if ep["transferencia"] == "bulk" else 64
                self.assertEqual(ep["teto_wmaxpacket_hs"], teto)

    def test_endpoints_mutacoes_falham(self):
        base = copy.deepcopy(SPEC["composicoes"][0]["endpoints"])
        for campo, valor in (("teto_wmaxpacket_hs", 1024),
                             ("teto_wmaxpacket_hs", -1),
                             ("teto_wmaxpacket_hs", True),
                             ("transferencia", "isochronous"),
                             ("endereco", "0x81"), ("binterval", 4),
                             ("direcao", "sideways")):
            mut = copy.deepcopy(base)
            mut[1][campo] = valor
            self.assertTrue(checker.usb5_validar_endpoints(mut),
                            f"{campo}={valor}")
        self.assertTrue(checker.usb5_validar_endpoints([]))
        self.assertTrue(checker.usb5_validar_endpoints(base[:1]))


class TestMatrizEAvaliacao(unittest.TestCase):
    def test_matriz_9x6_so_bp(self):
        m = SPEC["matriz_descritor_gate"]
        self.assertEqual(sorted(m), sorted(checker.ELEMENTOS))
        celulas = [m[el][g]["estado"] for el in checker.ELEMENTOS
                   for g in checker.GATES]
        self.assertEqual(len(celulas), 54)
        self.assertLessEqual(set(celulas), {"B", "P"})
        for el in checker.ELEMENTOS:  # OK-HW bloqueia tudo
            self.assertEqual(m[el]["ok-explicito-hw"]["estado"], "B")

    def test_gates_pendente_ou_bloqueado(self):
        self.assertEqual([g["id"] for g in SPEC["gates"]], checker.GATES)
        for g in SPEC["gates"]:
            self.assertIn(g["estado"], ("pendente", "bloqueado"))

    def test_avaliar_nunca_autoriza(self):
        for el in checker.ELEMENTOS:
            for n in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, n):
                    r = checker.usb5_avaliar_descritor(el, list(combo))
                    self.assertIs(r["authorizes"], False)
                    self.assertIs(r["bind_authorized"], False)
        self.assertIs(checker.usb5_avaliar_descritor(
            "desconhecido", [])["authorizes"], False)
        self.assertIs(checker.usb5_composicao(
            "gadget-ecm")["authorizes"], False)
        self.assertIs(checker.usb5_composicao(
            "gadget-xyz")["authorizes"], False)

    def test_heranca_e_evidencia_nao_sao_prova(self):
        self.assertFalse(SPEC["realidade_herdada"]
                         ["heranca_como_prova_73"])
        self.assertEqual(SPEC["realidade_herdada"]["mt6375_tcpc"],
                         "UNBOUND")
        for chave, valor in SPEC["evidencia"].items():
            self.assertTrue(valor is False or valor is None, chave)


class TestDoc(unittest.TestCase):
    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w5-73-usb5.md").read_text(
            encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false",
                      "ecm-xor-acm", "VID/PID", "54 celulas",
                      "usb5_checker.py", "w1", "w3", "w4"):
            self.assertIn(termo, doc)
        readme = (LANE / "README.md").read_text(encoding="utf-8")
        self.assertIn("authorizes=false", readme)


if __name__ == "__main__":
    unittest.main()
