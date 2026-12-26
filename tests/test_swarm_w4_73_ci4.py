"""Testes w4-73-ci4: auditoria adversarial da proposta ci3 (7.3).

19 de 20 vetores estavam abertos no scanner ci3 (mutacao passava,
provado executando o checker ci3); a proposta ci4 fecha 18/20 com
template canonico exato. Residuos: pin SHA e qemu real. PASS e
honestidade, nunca autorizacao (NAO-FLASHABLE, HW=0, G5 blocked).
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
LAB = ROOT / "lab/swarm/w4-73-ci4"
CHECKER = LAB / "check_ci4.py"
spec = importlib.util.spec_from_file_location("checker_w4_ci4", CHECKER)
checker = importlib.util.module_from_spec(spec)
spec.loader.exec_module(checker)

PASS = ["pass_canonico_bypass_declarado", "pass_tudo_fechado_sintetico"]
FAIL = {
    "fail_flashable": "flashable",
    "fail_authorizes_string_false": "authorizes_flash",
    "fail_verdict_flashable": "NAO-FLASHABLE",
    "fail_lane_errada": "lane",
    "fail_score_errado": "esperado 70",
    "fail_hw_maior_zero": "hw_percent",
    "fail_matriz_encolhida": "baseline.matrix",
    "fail_trigger_encolhido": "baseline.triggers",
    "fail_check_opcional": "required",
    "fail_check_timeout_bool": "timeout_minutes",
    "fail_check_ordem": "ordem fixa",
    "fail_pin_mente": "checkout_pinned inconsistente",
    "fail_qemu_mente": "inconsistente",
    "fail_persist_mente": "inconsistente",
    "fail_permissions_mente": "inconsistente",
    "fail_vetor_omitido": "vetores",
    "fail_vetor_ordem_trocada": "ordem fixa",
    "fail_vetor_status_invalido": "enum",
    "fail_proposta_reabre_vetor": "reabre vetor fechado",
    "fail_g2_pass_proposta_nao_aplicada": "G2 pass exige",
    "fail_g3_pass_sem_pin": "G3 pass exige",
    "fail_g4_pass_sem_kernel": "G4 pass exige",
    "fail_g5_pass": "G5",
    "fail_gate_pulado": "gate pulado",
    "fail_evidencia_rc1": "evidencia rc=0",
    "fail_chave_extra_topo": "chaves exatas",
    "fail_forbidden_faltando": "forbidden_actions",
}


def load(nome):
    return json.loads((LAB / "fixtures" / f"{nome}.json").read_text())


def canon():
    return json.loads((LAB / "manifest.json").read_text())


class TestW473Ci4(unittest.TestCase):
    def test_manifesto_canonico_honesto_e_bloqueado(self):
        m = canon()
        self.assertEqual(checker.validate(m), [])
        self.assertEqual(m["claimed_verdict"], "NAO-FLASHABLE")
        self.assertIs(m["flashable"], False)
        self.assertIs(m["authorizes_flash"], False)
        self.assertEqual(m["score"], {"offline_percent": 70, "hw_percent": 0})
        abertos = [v["id"] for v in m["vectors"] if v["baseline"] == "open"]
        self.assertEqual(len(abertos), 19)
        prop = [v["id"] for v in m["vectors"] if v["proposed"] == "open"]
        self.assertEqual(prop, ["unpinned-action", "qemu-absent-no-marker"])
        gates = {g["id"]: g["status"] for g in m["gates"]}
        self.assertEqual(gates["G2"], "pending")
        self.assertEqual(gates["G3"], "pending")
        self.assertEqual(gates["G4"], "blocked")
        self.assertEqual(gates["G5"], "blocked")

    def test_fixtures_pass_e_sintetica_ainda_nao_flashable(self):
        for nome in PASS:
            with self.subTest(nome=nome):
                self.assertEqual(checker.validate(load(nome)), [])
        m = load("pass_tudo_fechado_sintetico")
        self.assertEqual(m["score"], {"offline_percent": 100, "hw_percent": 0})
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

    def test_proposta_passa_e_comentario_puro_livre(self):
        texto = (LAB / "proposed-mini-build.yml").read_text()
        self.assertEqual(checker.validate_workflow_text(texto), [])
        # Documentar o bypass em comentario puro nao reprova.
        self.assertEqual(checker.validate_workflow_text(
            "# || true, if cmd; then echo; fi, python3 -O\n" + texto), [])
        # Pin SHA de forma tambem passa no template (hash real e G3).
        self.assertEqual(checker.validate_workflow_text(
            texto.replace("actions/checkout@v4",
                          "actions/checkout@" + "a" * 40)), [])

    def test_scanner_reprova_mutacoes_que_passavam_no_ci3(self):
        base = (LAB / "proposed-mini-build.yml").read_text()

        def rep(a, b, n=1):
            assert a in base, a
            return base.replace(a, b, n)

        casos = {
            "matriz_encolhida": ("matrix-or-trigger-shrink", rep(
                "check: [python, shell, dtc, docs]", "check: [python]")),
            "matriz_exclude": ("matrix-or-trigger-shrink", rep(
                "check: [python, shell, dtc, docs]",
                "check: [python, shell, dtc, docs]\n        exclude:\n"
                "          - check: dtc")),
            "trigger_so_push": ("template canonico", rep(
                "on: [push, pull_request, workflow_dispatch]", "on: [push]")),
            "trigger_paths_ignore": ("matrix-or-trigger-shrink", rep(
                "on: [push, pull_request, workflow_dispatch]",
                "on:\n  push:\n    paths-ignore: ['**']\n"
                "  pull_request:\n    paths-ignore: ['**']\n"
                "  workflow_dispatch:")),
            "job_renomeado": ("template canonico", rep("  mini:", "  outro:")),
            "if_mascara": ("condition-exempt-masking", rep(
                'bash -n "$f"', 'if bash -n "$f"; then echo ok; fi')),
            "and_echo": ("condition-exempt-masking", rep(
                'bash -n "$f"', 'bash -n "$f" && echo ok')),
            "until_break": ("condition-exempt-masking", rep(
                "command -v dtc", "until dtc --version; do break; done")),
            "local_cmdsub": ("condition-exempt-masking", rep(
                "command -v dtc",
                "f() { local x=$(dtc --version); return 0; }\n              f")),
            "export_cmdsub": ("condition-exempt-masking", rep(
                "command -v dtc", "export V=$(dtc --version)")),
            "set_mais_errexit": ("errexit-pipefail-downgrade", rep(
                "set -euo pipefail", "set -euo pipefail\n          set +o errexit")),
            "set_mais_pipefail": ("errexit-pipefail-downgrade", rep(
                "set -euo pipefail", "set -euo pipefail\n          set +o pipefail")),
            "python_O": ("assert-strip-optimize",
                         rep("python3 -B -c", "python3 -O -B -c")),
            "pythonoptimize": ("assert-strip-optimize", rep(
                'PYTHONDONTWRITEBYTECODE: "1"', 'PYTHONOPTIMIZE: "1"')),
            "guarda_echo": ("guard-as-text", rep(
                "              (( ${#files[@]} > 0 ))\n",
                "              echo '${#files[@]} > 0'\n")),
            "count_print": ("guard-as-text", rep(
                "assert suite.countTestCases() > 0, 'zero testes'",
                "print('countTestCases')")),
            "noop_colon": ("noop-or-missing", rep('bash -n "$f"', ":")),
            "echo_no_lugar_dtc": ("noop-or-missing", rep(
                'dtc -I dts -O dtb -o /dev/null "$f"', 'echo "$f"')),
            "sem_unittest_run": ("template canonico", rep(
                "              python3 -B -m unittest discover -s tests -v\n", "")),
            "unittest_k": ("test-or-find-narrowing", rep(
                "discover -s tests -v", "discover -s tests -k smoke -v")),
            "find_maxdepth": ("test-or-find-narrowing",
                              rep("-name '*.sh'", "-maxdepth 1 -name '*.sh'")),
            "grep_vacuo": ("test-or-find-narrowing", rep(
                'grep -q "NAO-FLASHABLE" README.md', "grep -q . README.md")),
            "dtc_force": ("tool-flag-suppression", rep(
                'dtc -I dts', 'dtc -f -q -Wno-unit_address_vs_reg -I dts')),
            "make_ignore": ("tool-flag-suppression", rep(
                "command -v dtc", "make -i -k CC=true KCFLAGS=-w dtbs")),
            "eval": ("dynamic-exec-or-shadow",
                     rep("command -v dtc", 'eval "dtc --version"')),
            "bash_c": ("dynamic-exec-or-shadow", rep(
                'bash -n "$f"', "bash -c 'bash -n \"$1\"' _ \"$f\"")),
            "source_script": ("dynamic-exec-or-shadow", rep(
                "command -v dtc", "source ./scripts/setup.sh")),
            "funcao_sombra": ("dynamic-exec-or-shadow", rep(
                "command -v dtc", "dtc() { return 0; }")),
            "alias_sombra": ("dynamic-exec-or-shadow",
                             rep("command -v dtc", "alias dtc=true")),
            "coproc": ("dynamic-exec-or-shadow",
                       rep('bash -n "$f"', 'coproc bash -n "$f"')),
            "ld_preload": ("env-hijack", rep(
                'PYTHONDONTWRITEBYTECODE: "1"', "LD_PRELOAD: /tmp/x.so")),
            "github_env": ("env-hijack", rep(
                "command -v dtc",
                'echo "PATH=/tmp:$PATH" >> "$GITHUB_ENV"')),
            "github_path": ("env-hijack", rep(
                "command -v dtc", 'echo "/tmp" >> "$GITHUB_PATH"')),
            "inputs_injection": ("context-injection", rep(
                'echo "check desconhecido na matriz"',
                'echo "${{ inputs.cmd }}"')),
            "head_ref": ("context-injection", rep(
                'echo "check desconhecido na matriz"',
                'echo "${{ github.head_ref }}"')),
            "checkout_ref": ("checkout-scope-hijack", rep(
                "persist-credentials: false",
                "persist-credentials: false\n          ref: main")),
            "checkout_token": ("context-injection", rep(
                "persist-credentials: false",
                "persist-credentials: false\n"
                "          token: ${{ github.token }}")),
            "checkout_sparse": ("checkout-scope-hijack", rep(
                "persist-credentials: false",
                "persist-credentials: false\n          sparse-checkout: docs")),
            "working_directory": ("workflow-shape-drift", rep(
                "        env:", "        working-directory: docs\n        env:")),
            "environment": ("workflow-shape-drift", rep(
                "timeout-minutes: 5",
                "timeout-minutes: 5\n    environment: production")),
            "needs": ("workflow-shape-drift", rep(
                "timeout-minutes: 5", "timeout-minutes: 5\n    needs: [mini]")),
            "secrets_inherit": ("workflow-shape-drift", rep(
                "timeout-minutes: 5",
                "timeout-minutes: 5\n    secrets: inherit")),
            "cancel_expr": ("workflow-shape-drift", rep(
                "permissions:",
                "concurrency:\n  group: x\n"
                "  cancel-in-progress: ${{ true }}\npermissions:")),
            "fail_fast_true": ("workflow-shape-drift",
                               rep("fail-fast: false", "fail-fast: true")),
            "git_push": ("egress-or-writeback", rep(
                "command -v dtc", "git push origin HEAD:main")),
            "docker_priv": ("egress-or-writeback", rep(
                "command -v dtc", "docker run --privileged -v /:/host alpine true")),
            "base64_pipe": ("egress-or-writeback", rep(
                "command -v dtc", "base64 -d payload.b64 | bash")),
            "ssh_egress": ("egress-or-writeback",
                           rep("command -v dtc", "ssh host true")),
            "stderr_devnull": ("stderr-or-pipe-filter",
                               rep('bash -n "$f"', 'bash -n "$f" 2>/dev/null')),
            "pipe_grep_v": ("stderr-or-pipe-filter", rep(
                'bash -n "$f"', 'bash -n "$f" 2>&1 | grep -v error')),
            "permissions_extra": ("permissions-extra-scope", rep(
                "  contents: read",
                "  contents: read\n  actions: read\n  id-token: read")),
            "comentario_inline": ("comentario inline", rep(
                "- uses: actions/checkout@v4",
                "- uses: actions/checkout@v4 # pin")),
            "linha_extra": ("template canonico",
                            base + "  extra:\n    runs-on: ubuntu-24.04\n"),
            "sem_persist": ("template canonico", rep(
                "        with:\n          persist-credentials: false\n", "")),
            "or_true": ("bypass ci3",
                        rep('bash -n "$f"', 'bash -n "$f" || true')),
            "vazio": ("nao-vazio", ""),
        }
        for nome, (trecho, texto) in casos.items():
            with self.subTest(nome=nome):
                errs = checker.validate_workflow_text(texto)
                self.assertTrue(errs, nome)
                self.assertIn(trecho, " | ".join(errs), nome)

    def test_semantica_bash_dos_mascaramentos(self):
        # Prova executavel: falha em condicao nao derruba set -e.
        for script in ("if false; then echo ok; fi; echo fim",
                       "false && echo ok; echo fim",
                       "f() { local x=$(false); return 0; }; f; echo fim",
                       "export V=$(false); echo fim",
                       "coproc false; echo fim"):
            with self.subTest(script=script):
                r = subprocess.run(
                    ["bash", "-c", "set -euo pipefail; " + script],
                    capture_output=True, text=True)
                self.assertEqual(r.returncode, 0, script)
                self.assertIn("fim", r.stdout)
        r = subprocess.run(["bash", "-c",
                            "set -euo pipefail; python3 -O -c 'assert False'"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0)

    def test_mutacoes_fail_closed_em_memoria(self):
        mutacoes = [
            lambda m: m["checks"][0].update(required=1),
            lambda m: m["vectors"][0].update(gate="G3"),
            lambda m: m["vectors"][0].update(extra="x"),
            lambda m: m["gates"][0]["evidence"][0].update(kind="workflow"),
            lambda m: m.update(score={"offline_percent": True,
                                       "hw_percent": 0}),
            lambda m: m["baseline"].update(qemu="raspi4b"),
            lambda m: m["baseline"].update(checkout="actions/cache@v4"),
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
             str(LAB / "fixtures/fail_matriz_encolhida.json")],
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
