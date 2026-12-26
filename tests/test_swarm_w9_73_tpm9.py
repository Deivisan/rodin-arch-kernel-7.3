import copy
import json
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w9-73-tpm9"
sys.path.insert(0, str(LANE))
from tpm9_checker import validar  # noqa: E402
from tpm9_policy import avaliar_pedido  # noqa: E402

MATRIZ = json.loads((LANE / "matriz.json").read_text(encoding="utf-8"))


def mut(fn):
    m = copy.deepcopy(MATRIZ)
    fn(m)
    return m


class TestTpm9(unittest.TestCase):
    def test_matriz_no_teto(self):
        self.assertEqual(validar(MATRIZ), [])
        self.assertIs(MATRIZ["authorizes"], False)
        self.assertIs(MATRIZ["flashable"], False)
        self.assertEqual(MATRIZ["hw"], 0)
        self.assertEqual(MATRIZ["placar"], {"cumpridos": 54, "total": 190})
        self.assertEqual(MATRIZ["gates_cumpridos"], [])

    def test_pcr_null_todos(self):
        self.assertEqual(len(MATRIZ["pcrs"]), 24)
        for x in MATRIZ["pcrs"]:
            self.assertIsNone(x["valor"], x["indice"])
            self.assertIsNone(x["medido"], x["indice"])
        for b in MATRIZ["bancos_pcr"]:
            self.assertIsNone(b["valor_pcr"], b["banco"])
            self.assertIsNone(b["prova"], b["banco"])

    def test_enroll_proibido_tres_travas(self):
        self.assertEqual(MATRIZ["desenho"]["enroll"], {
            "autorizado": False, "requer_ok_explicito": True,
            "estado_na_maquina": False})
        for k, v in [("autorizado", True), ("requer_ok_explicito", False),
                     ("estado_na_maquina", True)]:
            m = mut(lambda m, k=k, v=v:
                    m["desenho"]["enroll"].update({k: v}))
            self.assertTrue(validar(m), k)

    def test_null_honesto_desenho(self):
        for k in ("tpm_discreto", "ftpm_ta_presente", "tee_tipo",
                  "interface_medida"):
            self.assertIsNone(MATRIZ["desenho"][k], k)
            m = mut(lambda m, k=k: m["desenho"].update({k: True}))
            self.assertTrue(validar(m), k)

    def test_fixtures_negativas_rejeitam(self):
        fails = sorted((LANE / "fixtures").glob("fail-*.json"))
        self.assertGreaterEqual(len(fails), 12)
        for f in fails:
            dados = json.loads(f.read_text(encoding="utf-8"))
            self.assertTrue(validar(dados), f.name)

    def test_fixture_pass_e_cli(self):
        for alvo, rc in [(LANE / "matriz.json", 0),
                         (LANE / "fixtures" / "pass-matriz.json", 0),
                         (LANE / "fixtures" / "fail-hw-bool.json", 1)]:
            r = subprocess.run(
                [sys.executable, str(LANE / "tpm9_checker.py"), str(alvo)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, rc, (alvo, r.stdout))

    def test_cli_arquivo_vazio_fail_closed(self):
        vazio = LANE / "fixtures" / ".tmp-vazio.json"
        vazio.write_text("", encoding="utf-8")
        try:
            r = subprocess.run(
                [sys.executable, str(LANE / "tpm9_checker.py"), str(vazio)],
                capture_output=True, text=True)
            self.assertEqual(r.returncode, 1)
        finally:
            vazio.unlink()

    def test_leitura_desenho_aceita_sem_valor(self):
        self.assertEqual(avaliar_pedido(
            "get-capability", None, None, None), "aceito-desenho")
        self.assertEqual(avaliar_pedido(
            "pcr-read", 7, "sha256", None), "aceito-desenho")
        self.assertEqual(avaliar_pedido(
            "pcr-read", 23, "sha384", None), "aceito-desenho")

    def test_pcr_valor_alegado_rejeita(self):
        for dg in ("ab" * 32, "zz", "abc"):
            self.assertTrue(avaliar_pedido(
                "pcr-read", 7, "sha256", dg).startswith("rejeitado"), dg)

    def test_banco_fraco_e_faixa(self):
        for pcr, banco in [(7, "sha1"), (24, "sha256"), (-1, "sha256"),
                           (True, "sha256"), (7, "md5"), (None, "sha256")]:
            self.assertTrue(avaliar_pedido(
                "pcr-read", pcr, banco, None).startswith("rejeitado"),
                (pcr, banco))

    def test_enroll_e_escritas_sempre_rejeitam(self):
        for op in ("enroll", "take-ownership", "clear", "create-ak",
                   "quote", "seal", "unseal", "pcr-extend", "pcr-reset",
                   "nv-define", "nv-write", "dictionary-attack-reset",
                   "operacao-inventada"):
            self.assertTrue(avaliar_pedido(
                op, None, None, None).startswith("rejeitado"), op)
        self.assertEqual(avaliar_pedido("enroll", None, None, None),
                         "rejeitado-desenho:enroll-proibido")

    def test_operacoes_nenhuma_autorizada(self):
        for x in MATRIZ["operacoes"]:
            self.assertIs(x["autorizado"], False, x["nome"])
            self.assertIs(x["executado"], False, x["nome"])

    def test_tipos_fail_closed(self):
        for fn in [lambda m: m.update(authorizes="false"),
                   lambda m: m.update(authorizes=0),
                   lambda m: m.update(hw=False),
                   lambda m: m["placar"].update(cumpridos=-1),
                   lambda m: m.update(notas="  "),
                   lambda m: m["desenho"].update(medido=True)]:
            self.assertTrue(validar(mut(fn)))

    def test_gates_g0_g5_fechados(self):
        self.assertEqual([g["estado"] for g in MATRIZ["gates"]],
                         ["nao-cumprido"] * 6)

    def test_docs_declaram_limites(self):
        doc = (ROOT / "docs" / "swarm" / "w9-73-tpm9.md").read_text(
            encoding="utf-8")
        for trecho in ("NAO-FLASHABLE", "HW=0", "authorizes=false",
                       "54/190", "PCR null", "enroll"):
            self.assertIn(trecho, doc)


if __name__ == "__main__":
    unittest.main()
