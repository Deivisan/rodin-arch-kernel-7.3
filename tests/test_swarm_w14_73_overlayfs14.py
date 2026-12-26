"""Testes w14-73-overlayfs14: desenho overlayfs null honesto, fail-closed."""
import copy
import importlib.util
import json
import os
import subprocess
import sys
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAB = os.path.join(RAIZ, "lab", "swarm", "w14-73-overlayfs14")
sys.path.insert(0, LAB)
sys.dont_write_bytecode = True
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"


def _carregar_modulo(nome):
    spec = importlib.util.spec_from_file_location(nome, os.path.join(LAB, nome + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


checker = _carregar_modulo("overlayfs14_checker")
slots_mod = _carregar_modulo("overlayfs14_slots")
ledger = _carregar_modulo("overlayfs14_ledger")


def ler_json(caminho):
    with open(caminho, encoding="utf-8") as f:
        return checker.carregar(f.read())


class TestOverlayfs14(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.manifest = ler_json(os.path.join(LAB, "fixtures", "manifest.json"))
        cls.matriz = ler_json(os.path.join(LAB, "matriz.json"))

    def test_matriz_canonica_null_honesto(self):
        self.assertEqual(checker.validar(self.matriz), [])
        self.assertEqual(self.matriz["verdict"], "BLOCKED")
        self.assertIs(self.matriz["authorizes"], False)
        self.assertIs(self.matriz["flashable"], False)
        self.assertEqual(self.matriz["hw_executado"], 0)
        for s in self.matriz["desenho"]["slots"]:
            self.assertIsNone(s["valor"])
        self.assertIsNone(self.matriz["desenho"]["proveniencia"])

    def test_fixtures_pass(self):
        self.assertGreaterEqual(len(self.manifest["pass"]), 4)
        for nome in self.manifest["pass"]:
            doc = ler_json(os.path.join(LAB, "fixtures", nome + ".json"))
            self.assertEqual(checker.validar(doc), [], nome)

    def test_fixtures_fail_com_motivo(self):
        self.assertGreaterEqual(len(self.manifest["fail"]), 12)
        for nome, trecho in self.manifest["fail"].items():
            doc = ler_json(os.path.join(LAB, "fixtures", nome + ".json"))
            erros = checker.validar(doc)
            self.assertTrue(erros, nome)
            self.assertIn(trecho, " | ".join(erros), nome)

    def test_total_fixtures_minimo(self):
        total = len(self.manifest["pass"]) + len(self.manifest["fail"])
        self.assertGreaterEqual(total, 12)

    def test_sem_fixtures_orfas(self):
        arquivos = {f[:-5] for f in os.listdir(os.path.join(LAB, "fixtures"))
                    if f.endswith(".json") and f != "manifest.json"}
        self.assertEqual(arquivos, set(self.manifest["pass"]) | set(self.manifest["fail"]))

    def test_registro_slots_unicos(self):
        self.assertGreaterEqual(len(slots_mod.SLOTS), 12)
        self.assertEqual(len(set(slots_mod.SLOTS)), len(slots_mod.SLOTS))
        for nome in slots_mod.SLOTS:
            motivos, evidencias, desbloqueios, padrao = slots_mod.REGISTRO[nome]
            self.assertIn(padrao[0], motivos)
            self.assertIn(padrao[1], evidencias)
            self.assertIn(padrao[2], desbloqueios)

    def test_eixos_overlayfs_presentes(self):
        for eixo in ("lower_rootfs_origem", "upper_tmpfs_tamanho",
                     "workdir_local", "merged_ponto_montagem",
                     "opcoes_overlayfs", "persistencia_upper"):
            self.assertIn(eixo, slots_mod.SLOTS)

    def test_ledger_recalcula(self):
        slots = self.matriz["desenho"]["slots"]
        n = len(slots_mod.SLOTS)
        self.assertEqual(ledger.calcular_resumo(slots),
                         {"slots_total": n, "slots_nulos": n,
                          "slots_preenchidos": 0, "cobertura_motivos": n})
        mentiroso = dict(self.matriz["desenho"]["resumo"], slots_nulos=n - 1)
        self.assertTrue(ledger.validar_resumo(mentiroso, slots))

    def test_mutacao_preencher_qualquer_slot_falha(self):
        for i in range(len(slots_mod.SLOTS)):
            doc = copy.deepcopy(self.matriz)
            doc["desenho"]["slots"][i]["valor"] = 1
            self.assertTrue(checker.validar(doc), slots_mod.SLOTS[i])

    def test_mutacao_travas_falham(self):
        for chave, valor in [("authorizes", True), ("authorizes", 0),
                             ("flashable", True), ("hw_executado", 1),
                             ("hw_executado", True), ("verdict", "OK"),
                             ("estado", "MONTADO")]:
            doc = copy.deepcopy(self.matriz)
            doc[chave] = valor
            self.assertTrue(checker.validar(doc), f"{chave}={valor!r}")

    def test_mutacao_gate_pass_falha(self):
        for gate in checker.GATES:
            doc = copy.deepcopy(self.matriz)
            doc["gates"][gate] = "PASS"
            self.assertTrue(checker.validar(doc), gate)

    def test_json_estrito_duplicada_e_constante(self):
        with self.assertRaises(ValueError):
            checker.carregar('{"a": 1, "a": 2}')
        with self.assertRaises(ValueError):
            checker.carregar('{"a": NaN}')
        with self.assertRaises(ValueError):
            checker.carregar('{"a": Infinity}')

    def test_cli_exit_codes(self):
        script = os.path.join(LAB, "overlayfs14_checker.py")
        ok = subprocess.run([sys.executable, script, os.path.join(LAB, "matriz.json")],
                            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        ruim = subprocess.run(
            [sys.executable, script,
             os.path.join(LAB, "fixtures", "fail-valor-tmpfs-tamanho-inventado.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        uso = subprocess.run([sys.executable, script], capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        ausente = subprocess.run([sys.executable, script, os.path.join(LAB, "nao-existe.json")],
                                 capture_output=True, text=True)
        self.assertEqual(ausente.returncode, 2)

    def test_modulos_prefixados(self):
        modulos = [f for f in os.listdir(LAB) if f.endswith(".py")]
        self.assertGreaterEqual(len(modulos), 3)
        for f in modulos:
            self.assertTrue(f.startswith("overlayfs14_"), f)

    def test_scan_lane_sem_vazamento(self):
        proibidos = ["/" + "home/", "100" + ".", "BEGIN " + "PRIVATE", "." + "pyc"]
        alvos = [LAB, os.path.join(RAIZ, "docs", "swarm", "w14-73-overlayfs14.md"),
                 os.path.join(RAIZ, "tests", "test_swarm_w14_73_overlayfs14.py")]
        for alvo in alvos:
            arquivos = ([os.path.join(b, n) for b, _d, fs in os.walk(alvo) for n in fs]
                        if os.path.isdir(alvo) else [alvo])
            for caminho in arquivos:
                if caminho.endswith((".py", ".json", ".md", ".sh")):
                    with open(caminho, encoding="utf-8") as f:
                        texto = f.read()
                    for p in proibidos:
                        self.assertNotIn(p, texto, f"{caminho}: {p}")


if __name__ == "__main__":
    unittest.main()
