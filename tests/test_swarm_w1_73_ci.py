"""Testes w1-73-ci: checker de mini-builds fail-closed (7.3, offline).

O manifesto canonico declara o CI atual como ele e: python/dtc/qemu
mascarados com ``|| true`` (fail-open), sem permissions explicito,
checkout por tag e qemu com kernel /dev/null. PASS aqui e honestidade
da descricao, nunca prova de CI verde nem autorizacao (NAO-FLASHABLE,
HW=0, G5 blocked). A fixture tudo-fechado e sintetica de forma.
"""
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LAB = ROOT / "lab/swarm/w1-73-ci"
CHECKER = LAB / "check_ci.py"
spec = importlib.util.spec_from_file_location("checker_w1_ci", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_canonico_fail_open_declarado", "pass_tudo_fechado_sintetico"]
FAIL = {
    "fail_flashable": "flashable",
    "fail_authorizes_string_false": "authorizes_flash",
    "fail_verdict_flashable": "NAO-FLASHABLE",
    "fail_timeout_zero": "timeout_minutes",
    "fail_timeout_seis": "timeout_minutes",
    "fail_timeout_qemu_quatro": "timeout_minutes",
    "fail_timeout_bool": "timeout_minutes",
    "fail_timeout_float": "float proibido",
    "fail_masking_inconsistente": "fail_closed inconsistente",
    "fail_g2_pass_mascarado": "G2 pass exige",
    "fail_g5_pass": "G5",
    "fail_gate_pulado": "gate pulado",
    "fail_score_errado": "esperado 40",
    "fail_hw_maior_zero": "hw_percent",
    "fail_permissions_write": "permissions_status",
    "fail_pin_tag": "pinned inconsistente",
    "fail_trigger_pr_target": "pull_request_target",
    "fail_g4_devnull": "G4 pass exige",
    "fail_chave_extra_topo": "chaves exatas",
    "fail_job_duplicado": "ordem fixa",
    "fail_forbidden_faltando": "forbidden_actions",
    "fail_evidencia_rc1": "evidencia rc=0",
    "fail_qemu_timeout_61": "timeout_seconds",
    "fail_lane_errada": "lane",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


def canon():
    return json.loads((LAB / "manifest.json").read_text())


class TestW173Ci(unittest.TestCase):
    def test_manifesto_canonico_honesto_e_bloqueado(self):
        m = canon()
        self.assertEqual(checker.validate(m), [])
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(m["flashable"], False)
        self.assertIs(m["authorizes_flash"], False)
        self.assertEqual(m["score"], {"offline_percent": 40, "hw_percent": 0})
        masked = [j["id"] for j in m["jobs"] if j["masking"] == "or-true"]
        self.assertEqual(masked, ["python", "dtc", "qemu"])
        gates = {g["id"]: g["status"] for g in m["gates"]}
        self.assertEqual(gates["G2"], "pending")
        self.assertEqual(gates["G4"], "blocked")
        self.assertEqual(gates["G5"], "blocked")
        self.assertEqual(m["qemu"]["kernel"], "none-dev-null")

    def test_fixtures_pass(self):
        for nome in PASS:
            with self.subTest(nome=nome):
                self.assertEqual(checker.validate(load(nome)), [])

    def test_fixture_sintetica_100_ainda_nao_flashable(self):
        m = load("pass_tudo_fechado_sintetico")
        self.assertEqual(m["score"]["offline_percent"], 100)
        self.assertEqual(m["score"]["hw_percent"], 0)
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertEqual(m["gates"][5]["status"], "blocked")

    def test_fixtures_fail_com_motivo(self):
        for nome, trecho in FAIL.items():
            with self.subTest(nome=nome):
                errs = checker.validate(load(nome))
                self.assertTrue(errs, nome)
                self.assertIn(trecho, " | ".join(errs))

    def test_minimo_12_fixtures_e_sem_orfa(self):
        arquivos = {p.stem for p in (LAB / "fixtures").glob("*.json")}
        self.assertGreaterEqual(len(arquivos), 12)
        self.assertEqual(arquivos, set(PASS) | set(FAIL))

    def test_workflow_proposto_passa_scanner(self):
        texto = (LAB / "proposed-mini-build.yml").read_text()
        self.assertEqual(checker.validate_workflow_text(texto), [])
        self.assertNotIn("|| true", texto)

    def test_scanner_reprova_mascaramento_e_abuso(self):
        base = (LAB / "proposed-mini-build.yml").read_text()
        casos = {
            "or_true": base + "\n# x || true\n",
            "continue_on_error": base.replace(
                "timeout-minutes: 5",
                "timeout-minutes: 5\n    continue-on-error: true"),
            "timeout_seis": base.replace("timeout-minutes: 5",
                                         "timeout-minutes: 6"),
            "sem_timeout": base.replace("timeout-minutes: 5\n", ""),
            "write": base.replace("contents: read", "contents: write"),
            "sem_permissions": base.replace(
                "permissions:\n  contents: read\n", ""),
            "pr_target": base.replace("pull_request,", "pull_request_target,"),
            "devnull": base + "\n# qemu-system-aarch64 -kernel /dev/null\n",
            "sem_marcador": base.replace("NAO-FLASHABLE", "OK"),
            "vazio": "",
        }
        for nome, texto in casos.items():
            with self.subTest(nome=nome):
                self.assertTrue(checker.validate_workflow_text(texto), nome)

    def test_mutacoes_fail_closed_em_memoria(self):
        mutacoes = [
            lambda m: m["jobs"][1].update(fail_closed=1),
            lambda m: m["jobs"][1].update(requires_network="false"),
            lambda m: m["actions"][0].update(pinned=0),
            lambda m: m["gates"][0]["evidence"][0].update(rc=True),
            lambda m: m["gates"][0]["evidence"][0].update(kind="workflow"),
            lambda m: m["workflows"][0].update(path="mini-build.yml"),
            lambda m: m.update(score={"offline_percent": True, "hw_percent": 0}),
            lambda m: m["qemu"].update(machine="raspi4b"),
        ]
        for i, fn in enumerate(mutacoes):
            with self.subTest(i=i):
                m = copy.deepcopy(canon())
                fn(m)
                self.assertTrue(checker.validate(m))

    def test_cli_exit_codes_e_json_estrito(self):
        ok = subprocess.run(
            [sys.executable, "-B", str(CHECKER), str(LAB / "manifest.json"),
             str(LAB / "proposed-mini-build.yml")],
            capture_output=True, text=True)
        self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)
        self.assertIn("NAO-FLASHABLE", ok.stdout)
        ruim = subprocess.run(
            [sys.executable, "-B", str(CHECKER),
             str(LAB / "fixtures/fail_g2_pass_mascarado.json")],
            capture_output=True, text=True)
        self.assertEqual(ruim.returncode, 1)
        uso = subprocess.run([sys.executable, "-B", str(CHECKER)],
                             capture_output=True, text=True)
        self.assertEqual(uso.returncode, 2)
        with tempfile.TemporaryDirectory() as td:
            for nome, conteudo in (("dup.json", '{"lane":"a","lane":"b"}'),
                                   ("nan.json", '{"lane":NaN}'),
                                   ("x.txt", "{}")):
                p = Path(td) / nome
                p.write_text(conteudo)
                r = subprocess.run([sys.executable, "-B", str(CHECKER), str(p)],
                                   capture_output=True, text=True)
                self.assertEqual(r.returncode, 1, nome)


if __name__ == "__main__":
    unittest.main()
