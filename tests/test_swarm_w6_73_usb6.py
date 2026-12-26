"""Testes w6-73-usb6: requisicoes EP0/CDC USB 7.3, authorizes=false."""
import copy
import importlib.util
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab/swarm/w6-73-usb6"
spec_mod = importlib.util.spec_from_file_location(
    "usb6_checker", LANE / "usb6_checker.py")
checker = importlib.util.module_from_spec(spec_mod)
spec_mod.loader.exec_module(checker)
SPEC = json.loads((LANE / "spec.json").read_text(encoding="utf-8"))
REQ = {r["id"]: r for r in SPEC["requisicoes"]}


class TestFixtures(unittest.TestCase):
    def test_fixtures(self):
        arquivos = sorted((LANE / "fixtures").glob("*.json"))
        self.assertGreaterEqual(len(arquivos), 13)
        self.assertEqual(len(arquivos), 40)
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
        for ruim in ({}, None, "false", []):
            self.assertTrue(checker.validar(ruim))

    def test_cli_rc(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(LANE / "usb6_checker.py")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("authorizes=false", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, "-B", str(LANE / "usb6_checker.py"),
             str(LANE / "fixtures/fail-baud-inventado.json")],
            capture_output=True, text=True)
        self.assertNotEqual(ruim.returncode, 0)


class TestRegrasEp0(unittest.TestCase):
    def test_setup_e_ep0(self):
        r = SPEC["regras_ep0"]
        self.assertEqual(r["setup_packet_bytes"], 8)
        self.assertEqual(r["ep0_max_packet_hs"], 64)
        self.assertEqual(r["estagios"], ["setup", "data-opcional", "status"])
        self.assertIsNone(r["timeout_ms"])
        self.assertFalse(r["retry_automatico_dispositivo"])

    def test_fail_closed_stall(self):
        r = SPEC["regras_ep0"]
        self.assertEqual(r["desconhecida_ou_nao_suportada"], "stall-ep0")
        for campo in ("bos_descriptor", "ms_os_descriptor",
                      "device_qualifier", "set_descriptor", "synch_frame",
                      "remote_wakeup_feature", "test_mode_feature"):
            self.assertTrue(r[campo].startswith("stall"), campo)

    def test_wlength_sem_padding(self):
        r = SPEC["regras_ep0"]
        self.assertFalse(r["wlength_sem_teto"])
        self.assertFalse(r["padding_inventado"])
        self.assertIn("truncar", r["wlength_maior_que_descritor"])


class TestRequisicoes(unittest.TestCase):
    def test_codigos_standard(self):
        self.assertEqual(
            {k: REQ[k]["b_request"] for k in
             ("get-descriptor", "set-address", "set-configuration",
              "set-interface")},
            {"get-descriptor": 6, "set-address": 5,
             "set-configuration": 9, "set-interface": 11})
        self.assertEqual(REQ["get-descriptor"]["bm_request_type"], "0x80")
        self.assertEqual(REQ["set-interface"]["bm_request_type"], "0x01")

    def test_codigos_cdc(self):
        self.assertEqual(REQ["acm-send-break"]["b_request"], 35)
        self.assertEqual(REQ["ecm-packet-filter"]["b_request"], 67)
        self.assertEqual(REQ["acm-line-coding"]["b_request"], "32/33")
        self.assertEqual(REQ["cdc-encapsulated"]["b_request"], "0/1")

    def test_todas_inertes_com_stall(self):
        self.assertEqual([r["id"] for r in SPEC["requisicoes"]],
                         checker.ELEMENTOS)
        for r in SPEC["requisicoes"]:
            self.assertIs(r["executado"], False)
            self.assertEqual(r["estado"], "somente-desenho")
            self.assertTrue(r["stall_quando"])
        self.assertEqual(
            checker.usb6_validar_requisicoes(SPEC["requisicoes"]), [])

    def test_endereco_config_altsetting(self):
        self.assertIsNone(REQ["set-address"]["valores_desenho"]
                          ["endereco_atribuido_pelo_host"])
        self.assertEqual(REQ["set-configuration"]["valores_desenho"]
                         ["valores_permitidos"], [0, 1])
        v = REQ["set-interface"]["valores_desenho"]
        self.assertEqual(v["ecm_data_altsettings"], [0, 1])
        self.assertEqual(v["acm_data_altsettings"], [0])

    def test_acm_sem_uart_inventada(self):
        v = REQ["acm-line-coding"]["valores_desenho"]
        for campo in ("baud_rate", "stop_bits", "parity", "data_bits"):
            self.assertIsNone(v[campo], campo)
        self.assertFalse(REQ["acm-control-line-state"]["valores_desenho"]
                         ["dtr_asserted"])
        self.assertIsNone(REQ["acm-send-break"]["valores_desenho"]
                          ["break_ms"])

    def test_ecm_sem_mac_nem_filtro(self):
        v = REQ["ecm-packet-filter"]["valores_desenho"]
        self.assertIsNone(v["mac_address"])
        self.assertIsNone(v["packet_filter_bits"])
        self.assertIsNone(REQ["ecm-multicast-estatistica"]
                          ["valores_desenho"]["estatistica_contadores"])

    def test_mutacoes_falham(self):
        base = copy.deepcopy(SPEC["requisicoes"])
        for rid, campo, valor in (
                ("acm-line-coding", "baud_rate", 9600),
                ("set-address", "endereco_atribuido_pelo_host", 3),
                ("ecm-packet-filter", "mac_address", "inventado")):
            mut = copy.deepcopy(base)
            next(r for r in mut if r["id"] == rid)[
                "valores_desenho"][campo] = valor
            self.assertTrue(checker.usb6_validar_requisicoes(mut))
        self.assertTrue(checker.usb6_validar_requisicoes([]))
        self.assertTrue(checker.usb6_validar_requisicoes(base[:-1]))


class TestMatrizEAvaliacao(unittest.TestCase):
    def test_matriz_11x6_so_bp(self):
        m = SPEC["matriz_requisicao_gate"]
        celulas = [m[el][g]["estado"] for el in checker.ELEMENTOS
                   for g in checker.GATES]
        self.assertEqual(len(celulas), 66)
        self.assertLessEqual(set(celulas), {"B", "P"})
        for el in checker.ELEMENTOS:
            self.assertEqual(m[el]["ok-explicito-hw"]["estado"], "B")
            self.assertEqual(m[el]["udc-ep0-binding"]["estado"], "B")
            if el != "feature-endpoint-halt":
                self.assertEqual(
                    m[el]["enumeracao-host-prova"]["estado"], "B")

    def test_gates_pendente_ou_bloqueado(self):
        self.assertEqual([g["id"] for g in SPEC["gates"]], checker.GATES)
        for g in SPEC["gates"]:
            self.assertIn(g["estado"], ("pendente", "bloqueado"))

    def test_avaliar_nunca_autoriza(self):
        for el in checker.ELEMENTOS:
            for n in range(len(checker.GATES) + 1):
                for combo in itertools.combinations(checker.GATES, n):
                    r = checker.usb6_avaliar_requisicao(el, list(combo))
                    self.assertIs(r["authorizes"], False)
                    self.assertIs(r["bind_authorized"], False)
        self.assertIs(checker.usb6_avaliar_requisicao(
            "desconhecida", [])["authorizes"], False)
        self.assertIs(checker.usb6_requisicao("set-address")
                      ["authorizes"], False)
        self.assertIs(checker.usb6_requisicao("xyz")["authorizes"], False)

    def test_heranca_e_evidencia_nao_sao_prova(self):
        self.assertFalse(SPEC["realidade_herdada"]["heranca_como_prova_73"])
        self.assertEqual(SPEC["realidade_herdada"]["mt6375_tcpc"], "UNBOUND")
        for chave, valor in SPEC["evidencia"].items():
            self.assertTrue(valor is False or valor is None, chave)


class TestDoc(unittest.TestCase):
    def test_doc_e_readme(self):
        doc = (ROOT / "docs/swarm/w6-73-usb6.md").read_text(encoding="utf-8")
        for termo in ("NAO-FLASHABLE", "HW0", "authorizes=false",
                      "stall", "66 celulas", "usb6_checker.py",
                      "w1", "w3", "w4", "w5"):
            self.assertIn(termo, doc)
        readme = (LANE / "README.md").read_text(encoding="utf-8")
        self.assertIn("authorizes=false", readme)


if __name__ == "__main__":
    unittest.main()
