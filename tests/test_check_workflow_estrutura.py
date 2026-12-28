#!/usr/bin/env python3
# test_check_workflow_estrutura.py -- mutantes do checker estrutural
# de workflows (coord4-1109 lane06). NAO-FLASHABLE, HW=0.
# Cada mutante e um furo que os grep ancorados do ci-guardas nao
# viam; o checker TEM que reprovar nomeando o arquivo. A base
# sintetica e os 8 workflows reais (quando presentes) TEM que passar.
import importlib.util
import pathlib
import unittest

RAIZ = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "check_workflow_estrutura",
    RAIZ / "scripts" / "ci" / "check-workflow-estrutura.py")
chk = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(chk)

BASE = """name: ci-testes-a
on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:
permissions:
  contents: read
concurrency:
  group: ci-testes-a-${{ github.ref }}
  cancel-in-progress: ${{ github.ref != 'refs/heads/main' }}
jobs:
  testes-a:
    runs-on: ubuntu-24.04
    timeout-minutes: 5
    steps:
      - uses: actions/checkout@11d5960a326750d5838078e36cf38b85af677262
        with:
          persist-credentials: false
      - name: shard
        timeout-minutes: 4
        run: |
          set -euo pipefail
          test -s scripts/ci/run-lane-tests.sh
          bash scripts/ci/run-lane-tests.sh 1/2
"""


def mutante(texto):
    return chk.checa_workflow("ci-testes-a.yml", texto)


class TestEstruturaWorkflows(unittest.TestCase):
    def test_base_sintetica_passa(self):
        self.assertEqual(mutante(BASE), [])

    def test_workflows_reais_passam(self):
        wf = RAIZ / ".github" / "workflows"
        self.assertTrue(wf.is_dir(), "sem .github/workflows na arvore")
        for nome in chk.ESPERADOS:
            texto = (wf / nome).read_text(errors="strict")
            self.assertEqual(chk.checa_workflow(nome, texto), [], nome)

    def test_cancel_job_level_reprova(self):
        m = BASE.replace(
            "    timeout-minutes: 5\n",
            "    timeout-minutes: 5\n"
            "    concurrency:\n"
            "      group: testes-a-job\n"
            "      cancel-in-progress: true\n")
        self.assertTrue(mutante(m), "concurrency de job passou")

    def test_permissions_flow_write_reprova(self):
        m = BASE.replace(
            "    timeout-minutes: 5\n",
            "    timeout-minutes: 5\n"
            "    permissions: {contents: write}\n")
        self.assertTrue(mutante(m), "permissions flow write passou")

    def test_permissions_espaco_write_all_reprova(self):
        m = BASE.replace(
            "    timeout-minutes: 5\n",
            "    timeout-minutes: 5\n"
            "    permissions : write-all\n")
        self.assertTrue(mutante(m), "permissions : write-all passou")

    def test_exit0_solto_reprova(self):
        m = BASE.replace("          set -euo pipefail\n",
                         "          set -euo pipefail\n          exit 0\n")
        self.assertTrue(mutante(m), "exit 0 solto passou")

    def test_set_mais_o_reprova(self):
        m = BASE.replace("          set -euo pipefail\n",
                         "          set -euo pipefail\n"
                         "          set +o errexit\n")
        self.assertTrue(mutante(m), "set +o errexit passou")

    def test_funcao_sombra_reprova(self):
        m = BASE.replace(
            "          test -s scripts/ci/run-lane-tests.sh\n",
            "          bash() { return 0; }\n"
            "          test -s scripts/ci/run-lane-tests.sh\n")
        self.assertTrue(mutante(m), "bash() sombra passou")

    def test_ban_fora_do_guardas_reprova(self):
        m = BASE.replace(
            "          test -s scripts/ci/run-lane-tests.sh\n",
            "          ban() { return 1; }\n"
            "          test -s scripts/ci/run-lane-tests.sh\n")
        self.assertTrue(mutante(m), "ban() fora do ci-guardas passou")

    def test_ban_guardas_uma_vez_passa_duplicado_reprova(self):
        base = BASE.replace(
            "          bash scripts/ci/run-lane-tests.sh 1/2\n", "")
        helpers = (
            "          ban() { return 1; }\n"
            "          ban_filtro() { return 1; }\n")
        ok = base.replace(
            "          test -s scripts/ci/run-lane-tests.sh\n",
            helpers + "          test -s scripts/ci/run-lane-tests.sh\n")
        self.assertEqual(chk.checa_workflow("ci-guardas.yml", ok), [])
        dup = ok.replace(
            "          test -s scripts/ci/run-lane-tests.sh\n",
            "          ban() { return 1; }\n"
            "          test -s scripts/ci/run-lane-tests.sh\n")
        self.assertTrue(
            chk.checa_workflow("ci-guardas.yml", dup),
            "ban() duplicado no ci-guardas passou")

    def test_shard_extra_reprova(self):
        m = BASE + "          bash scripts/ci/run-lane-tests.sh 2/2\n"
        self.assertTrue(mutante(m), "shard 2/2 extra no a passou")

    def test_merge_anchor_strategy_reprova(self):
        m = BASE.replace(
            "    timeout-minutes: 5\n",
            "    timeout-minutes: 5\n    <<: *ancora\n")
        self.assertTrue(mutante(m), "merge-key passou")

    def test_tag_yaml_strategy_reprova(self):
        m = BASE.replace(
            "    timeout-minutes: 5\n",
            "    timeout-minutes: 5\n"
            "    !!str strategy:\n"
            "      matrix:\n"
            "        x: [1]\n")
        self.assertTrue(mutante(m), "tag !!str strategy passou")

    def test_trap_err_e_path_reprovam(self):
        m = BASE.replace("          set -euo pipefail\n",
                         "          set -euo pipefail\n"
                         "          trap 'exit 0' ERR\n")
        self.assertTrue(mutante(m), "trap ERR passou")
        m = BASE.replace("          set -euo pipefail\n",
                         "          set -euo pipefail\n"
                         "          PATH=/tmp/fake:$PATH\n")
        self.assertTrue(mutante(m), "PATH= passou")


PATHS_PESADO = """    paths:
      - '**'
      - '!docs/**'
      - '!*.md'
      - '!**/*.md'
      - '!.github/ISSUE_TEMPLATE/**'
      - '!.github/PULL_REQUEST_TEMPLATE.md'
      - '!.github/CODEOWNERS'
"""

BASE_PESADO = BASE.replace(
    "name: ci-testes-a", "name: ci-build").replace(
    "group: ci-testes-a-", "group: ci-build-").replace(
    "  push:\n    branches: [main]\n  pull_request:\n",
    "  push:\n    branches: [main]\n" + PATHS_PESADO +
    "  pull_request:\n" + PATHS_PESADO).replace(
    "          bash scripts/ci/run-lane-tests.sh 1/2\n",
    "          bash scripts/ci/mini-build.sh\n") + "\n".join(chk.BUILD_UPLOAD_EXACT) + "\n"


def mutante_pesado(texto):
    return chk.checa_workflow("ci-build.yml", texto)


class TestPathsDoisNiveis(unittest.TestCase):
    # CI dois niveis: pesado so filtra docs/templates, whitelist
    # EXATA nos dois blocos (push+PR). Estreitar mantendo '**'
    # (ex.: '!drivers/**') pulava o pesado em silencio.
    def test_pesado_canonico_passa(self):
        self.assertEqual(mutante_pesado(BASE_PESADO), [])

    def test_hidden_config_required_in_exact_upload(self):
        canon = BASE_PESADO
        self.assertEqual(mutante_pesado(canon), [])
        for mutant in (
            canon.replace("          include-hidden-files: true\n", ""),
            canon.replace("include-hidden-files: true", "include-hidden-files: false"),
            canon.replace("include-hidden-files: true", "include-hidden-files: ${{ true }}"),
            canon.replace("            .kernel-out/.config\n", ""),
            canon.replace("            .kernel-out/.config", "            .kernel-out/**"),
            canon.replace("          include-hidden-files: true\n",
                          "          include-hidden-files: true\n          include-hidden-files: false\n"),
            canon.replace("          include-hidden-files: true\n", "")
                 .replace("        with:\n          persist-credentials:",
                          "        with:\n          include-hidden-files: true\n          persist-credentials:"),
            canon.replace("        timeout-minutes: 5\n        uses: actions/upload-artifact",
                          "        if: false\n        timeout-minutes: 5\n        uses: actions/upload-artifact"),
        ):
            with self.subTest(mutant=mutant[-550:]):
                self.assertTrue(mutante_pesado(mutant))

    def test_estreitar_mantendo_glob_reprova(self):
        m = BASE_PESADO.replace(
            "      - '!docs/**'\n",
            "      - '!docs/**'\n      - '!drivers/**'\n", 1)
        self.assertTrue(mutante_pesado(m),
                        "exclusao extra mantendo '**' passou")

    def test_trocar_exclusao_reprova(self):
        m = BASE_PESADO.replace("'!docs/**'", "'!docs/**'\n      - '!scripts/**'", 1)
        self.assertTrue(mutante_pesado(m), "exclusao scripts passou")
        m = BASE_PESADO.replace("'!*.md'", "'!*.md'\n      - '!*.py'", 1)
        self.assertTrue(mutante_pesado(m), "exclusao *.py passou")

    def test_remover_exclusao_ou_reordenar_reprova(self):
        m = BASE_PESADO.replace("      - '!*.md'\n", "", 1)
        self.assertTrue(mutante_pesado(m), "remover exclusao passou")
        m = BASE_PESADO.replace(
            "      - '**'\n      - '!docs/**'\n",
            "      - '!docs/**'\n      - '**'\n", 1)
        self.assertTrue(mutante_pesado(m), "reordenar '**' passou")

    def test_so_um_bloco_paths_reprova(self):
        m = BASE_PESADO.replace(PATHS_PESADO, "", 1)
        self.assertTrue(mutante_pesado(m), "pesado com 1 bloco passou")
        m = BASE_PESADO.replace(PATHS_PESADO, "")
        self.assertTrue(mutante_pesado(m), "pesado sem paths passou")

    def test_paths_flow_e_paths_ignore_reprovam(self):
        m = BASE_PESADO.replace(PATHS_PESADO, "    paths: ['**']\n", 1)
        self.assertTrue(mutante_pesado(m), "paths flow passou")
        m = BASE_PESADO.replace("    paths:", "    paths-ignore:", 1)
        self.assertTrue(mutante_pesado(m), "paths-ignore passou")

    def test_leve_com_paths_reprova(self):
        m = BASE.replace("  pull_request:\n",
                         "  pull_request:\n" + PATHS_PESADO)
        self.assertTrue(mutante(m), "leve com paths passou")



# --- escape \UXXXXXXXX (revisao 28/12): chave/valor double-quoted
# com escape hex de 8 digitos decodifica no YAML ("if", "paths",
# "write") invisivel as regex literais; checker tem que reprovar
# em linha estrutural e aceitar dentro de run block.
class TestEscapeU(unittest.TestCase):
    def test_bases_passam(self):
        self.assertEqual(chk.checa_workflow("ci-testes-a.yml", BASE), [])
        self.assertEqual(
            chk.checa_workflow("ci-build.yml", BASE_PESADO), [])

    def test_escape_no_run_block_nao_reprova(self):
        # os grep da propria guarda vivem no run block com \\u/\\x;
        # banir la quebraria o ci-guardas legitimo
        m = BASE.replace(
            "          test -s scripts/ci/run-lane-tests.sh\n",
            "          grep -E '\\\\u[0-9a-f]{4}' /dev/null || true\n"
            "          test -s scripts/ci/run-lane-tests.sh\n")
        # '|| true' e problema de outra guarda; aqui so o escape
        m = m.replace(" || true", " || exit 1")
        self.assertEqual(chk.checa_workflow("ci-testes-a.yml", m), [])

    def test_leve_paths_escapado_reprova(self):
        m = BASE.replace(
            "  pull_request:\n",
            '  pull_request:\n    "\\U00000070aths":\n'
            "      - 'docs/**'\n")
        self.assertTrue(chk.checa_workflow("ci-testes-a.yml", m),
                        "paths escapado em leve passou (leve so "
                        "rodaria em docs/**)")

    def test_if_false_escapado_reprova(self):
        m = BASE.replace(
            "    runs-on: ubuntu-24.04\n",
            '    runs-on: ubuntu-24.04\n    "\\U00000069f": false\n')
        self.assertTrue(chk.checa_workflow("ci-testes-a.yml", m),
                        "if:false escapado passou (job pulado verde)")

    def test_continue_on_error_escapado_reprova(self):
        m = BASE.replace(
            "        timeout-minutes: 4\n",
            '        timeout-minutes: 4\n'
            '        "\\U00000063ontinue-on-error": true\n')
        self.assertTrue(chk.checa_workflow("ci-testes-a.yml", m),
                        "continue-on-error escapado passou")

    def test_pesado_types_escapado_reprova(self):
        m = BASE_PESADO.replace(
            "  pull_request:\n",
            '  pull_request:\n    "\\U00000074ypes": [closed]\n')
        self.assertTrue(chk.checa_workflow("ci-build.yml", m),
                        "types:[closed] escapado no pesado passou "
                        "(PR aberto/sync nao dispara)")

    def test_pr_branches_escapado_reprova(self):
        m = BASE.replace(
            "  pull_request:\n",
            '  pull_request:\n'
            '    "\\U00000062ranches": [nunca-existe]\n')
        self.assertTrue(chk.checa_workflow("ci-testes-a.yml", m),
                        "branches escapado no PR passou")

    def test_valor_write_escapado_reprova(self):
        m = BASE.replace(
            "  contents: read\n",
            '  contents: read\n  actions: "\\U00000077rite"\n')
        self.assertTrue(chk.checa_workflow("ci-testes-a.yml", m),
                        "actions: write escapado passou")


if __name__ == "__main__":
    unittest.main(verbosity=2)
