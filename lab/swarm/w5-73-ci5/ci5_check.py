#!/usr/bin/env python3
"""Checker fail-closed da lane w5-73-ci5 (CI 7.3, rodin/MT6899).

Quinta passada: ci1 achou o fail-open, ci3 os bypasses de texto,
ci4 provou que denylist e contornavel e trocou por template exato.
Esta lane audita se a proposta ci4 e EXECUTAVEL no teto mini-build
1-5min -- medido: discover completo (1086 casos) nao terminou em
90s, 6 erros de loader, 18 arquivos pytest-style com zero testes
sob unittest, modulos genericos repetidos (checker.py x21). A
proposta ci5 shard-a python em 4, isola arquivo em subprocesso,
roda o checker sobre o proprio workflow (self-audit) e enfileira
runs sem cancelar. Residuos honestos abertos: pin SHA, drift da
imagem do runner, dtc nao provado na imagem, co-modificacao
checker+workflow no mesmo PR e required-checks (config fora do
repo) -- nenhum fecha offline, declarar fechado reprova.

Manifesto = baseline ci4 + medicao + proposta, consistente ou
FAIL. Workflow = template exato linha a linha (comentario puro e
linha vazia livres; checkout @vN ou @SHA40). PASS nunca e CI
verde nem autorizacao: NAO-FLASHABLE, HW=0, G5 blocked sempre.

Uso: ci5_check.py <manifesto.json|workflow.yml> [...] -> 0 se ok.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w5-73-ci5"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {"lane", "kernel_target", "claimed_verdict", "flashable",
            "authorizes_flash", "executes_hardware", "baseline",
            "measured", "proposal", "checks", "vectors", "gates",
            "score", "forbidden_actions"}
BASELINE_KEYS = {"ref", "scanner", "checkout", "checkout_pinned",
                 "permissions", "persist_credentials", "qemu",
                 "triggers", "matrix"}
MEASURED_KEYS = {"snapshot", "test_files", "testcase_files",
                 "pytest_style_files", "discover_cases", "loader_errors",
                 "discover_unfinished_seconds", "generic_checker_modules",
                 "generic_matrix_modules", "py_files", "sh_files",
                 "dts_files"}
PROPOSAL_KEYS = {"matrix", "python_shards", "per_file_timeout_seconds",
                 "job_timeout_minutes", "self_audit", "concurrency_cancel"}
CHECK_KEYS = {"id", "timeout_minutes", "required"}
VECTOR_KEYS = {"id", "gate", "baseline", "proposed"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

MATRIX = ("python-0", "python-1", "python-2", "python-3",
          "shell", "dtc", "docs")
BASE_MATRIX = ("python", "shell", "dtc", "docs")
TRIGGERS = ("push", "pull_request", "workflow_dispatch")
VECTORS = (
    ("discover-over-budget", "G2"),
    ("discover-loader-errors", "G2"),
    ("pytest-style-zero-tests", "G2"),
    ("generic-module-collision", "G2"),
    ("checker-not-wired", "G2"),
    ("checker-workflow-comodification", "G2"),
    ("required-checks-external", "G2"),
    ("shard-empty-or-imbalance", "G2"),
    ("subprocess-rc-masking", "G2"),
    ("duplicate-runs-no-concurrency", "G2"),
    ("timeout-evidence-loss", "G2"),
    ("unpinned-action", "G3"),
    ("runner-image-drift", "G3"),
    ("dtc-tool-unproven", "G3"),
    ("persist-credentials-default", "G3"),
    ("qemu-absent-no-marker", "G4"),
)
# Vetores que nenhuma proposta offline fecha: proposed=open obrigatorio.
RESIDUAL_OPEN = {"checker-workflow-comodification",
                 "required-checks-external", "runner-image-drift",
                 "dtc-tool-unproven", "qemu-absent-no-marker"}
GATE_NAMES = {"G0": "inventory", "G1": "budget-measurement",
              "G2": "fail-closed", "G3": "permissions-pinning",
              "G4": "qemu-smoke-real", "G5": "flash-authorization"}
FORBIDDEN = {"flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
PIN_RE = re.compile(r"^actions/checkout@[0-9a-f]{40}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(r"(/home/|/Users/|\.env\b|token|secret|password"
                     r"|passwd|api[_-]?key|\.pyc\b"
                     r"|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan(obj, path, errs):
    if isinstance(obj, float):
        errs.append(f"{path}: float proibido")
    elif isinstance(obj, str):
        if IP_RE.search(obj):
            errs.append(f"{path}: IP literal proibido")
        if LEAK_RE.search(obj):
            errs.append(f"{path}: vazamento (home/segredo/.pyc) proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _scan(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan(v, f"{path}[{i}]", errs)


def _evidence(ev, path, errs):
    if not isinstance(ev, list):
        errs.append(f"{path}: evidence deve ser lista")
        return False
    strong = False
    for i, item in enumerate(ev):
        p = f"{path}[{i}]"
        if not isinstance(item, dict) or set(item) != EVIDENCE_KEYS:
            errs.append(f"{p}: chaves exatas {sorted(EVIDENCE_KEYS)}")
            continue
        if item["kind"] not in ("doc", "workflow", "log", "test",
                                "primary-source"):
            errs.append(f"{p}.kind: fora do enum")
        ref = item["ref"]
        if not isinstance(ref, str) or not ref or ref.startswith("/") \
                or ".." in ref.split("/"):
            errs.append(f"{p}.ref: caminho relativo limpo obrigatorio")
        sha = item["sha256"]
        if sha is not None and not (isinstance(sha, str)
                                    and SHA_RE.match(sha)):
            errs.append(f"{p}.sha256: 64 hex minusculos ou null")
        if item["kind"] in ("workflow", "primary-source") and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ kind={item['kind']}")
        if not _is_int(item["rc"]) or item["rc"] < 0:
            errs.append(f"{p}.rc: int >= 0 (bool nao vale)")
        elif item["rc"] == 0:
            strong = True
    return strong


def validate(m):
    """Erros do manifesto; vazia = PASS (honesto, NAO-FLASHABLE)."""
    errs = []
    if not isinstance(m, dict):
        return ["manifesto: objeto JSON obrigatorio"]
    if set(m) != TOP_KEYS:
        errs.append(f"topo: chaves exatas {sorted(TOP_KEYS)}")
        if not TOP_KEYS.issubset(m):
            return errs
    _scan(m, "$", errs)
    if m.get("lane") != LANE:
        errs.append(f"lane: deve ser {LANE!r}")
    if m.get("kernel_target") != KERNEL:
        errs.append(f"kernel_target: deve ser {KERNEL!r}")
    if m.get("claimed_verdict") != VERDICT:
        errs.append(f"claimed_verdict: unico aceito {VERDICT!r}")
    for flag in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(flag) is not False:
            errs.append(f"{flag}: deve ser false (bool, nao string/int)")

    base = m.get("baseline")
    if not isinstance(base, dict) or set(base) != BASELINE_KEYS:
        errs.append(f"baseline: chaves exatas {sorted(BASELINE_KEYS)}")
        base = base if isinstance(base, dict) else {}
    if base.get("ref") != "lab/swarm/w4-73-ci4/proposed-mini-build.yml":
        errs.append("baseline.ref: proposta ci4 auditada obrigatoria")
    if base.get("scanner") != "w4-73-ci4":
        errs.append("baseline.scanner: deve ser w4-73-ci4")
    checkout = base.get("checkout")
    pinned = isinstance(checkout, str) and bool(PIN_RE.match(checkout))
    if not isinstance(checkout, str) or not re.match(
            r"^actions/checkout@(v\d+|[0-9a-f]{40})$", checkout or ""):
        errs.append("baseline.checkout: actions/checkout@vN|SHA40")
    if base.get("checkout_pinned") is not pinned:
        errs.append("baseline.checkout_pinned: inconsistente com o ref "
                    "(tag nao e pin; pin e SHA40)")
    if base.get("permissions") != "contents-read-only":
        errs.append("baseline.permissions: contents-read-only obrigatorio")
    if base.get("persist_credentials") is not False:
        errs.append("baseline.persist_credentials: false obrigatorio")
    if base.get("qemu") != "absent-no-real-kernel":
        errs.append("baseline.qemu: absent-no-real-kernel obrigatorio")
    if base.get("triggers") != list(TRIGGERS):
        errs.append(f"baseline.triggers: exatamente {list(TRIGGERS)}")
    if base.get("matrix") != list(BASE_MATRIX):
        errs.append(f"baseline.matrix: exatamente {list(BASE_MATRIX)}")

    meas = m.get("measured")
    if not isinstance(meas, dict) or set(meas) != MEASURED_KEYS:
        errs.append(f"measured: chaves exatas {sorted(MEASURED_KEYS)}")
        meas = meas if isinstance(meas, dict) else {}
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(meas.get("snapshot"))):
        errs.append("measured.snapshot: data ISO da medicao obrigatoria")
    for k in MEASURED_KEYS - {"snapshot"}:
        if not _is_int(meas.get(k)) or meas[k] < 0:
            errs.append(f"measured.{k}: int >= 0 (bool/float nao vale)")
    if all(_is_int(meas.get(k)) for k in
           ("test_files", "testcase_files", "pytest_style_files")):
        if meas["testcase_files"] + meas["pytest_style_files"] \
                != meas["test_files"]:
            errs.append("measured: testcase+pytest_style != test_files")
        if meas["test_files"] == 0:
            errs.append("measured.test_files: zero nao e medicao")
    if _is_int(meas.get("discover_unfinished_seconds")) \
            and meas["discover_unfinished_seconds"] < 60:
        errs.append("measured.discover_unfinished_seconds: medicao "
                    "curta demais p/ alegar estouro de orcamento")

    prop = m.get("proposal")
    if not isinstance(prop, dict) or set(prop) != PROPOSAL_KEYS:
        errs.append(f"proposal: chaves exatas {sorted(PROPOSAL_KEYS)}")
        prop = prop if isinstance(prop, dict) else {}
    if prop.get("matrix") != list(MATRIX):
        errs.append(f"proposal.matrix: exatamente {list(MATRIX)} "
                    "(encolher matriz = check some verde)")
    shards = prop.get("python_shards")
    if not _is_int(shards) or not 2 <= shards <= 8:
        errs.append("proposal.python_shards: int 2..8")
    elif sum(1 for c in MATRIX if c.startswith("python-")) != shards:
        errs.append("proposal.python_shards: inconsistente com a matriz")
    if not _is_int(prop.get("per_file_timeout_seconds")) \
            or not 1 <= prop["per_file_timeout_seconds"] <= 120:
        errs.append("proposal.per_file_timeout_seconds: int 1..120")
    if not _is_int(prop.get("job_timeout_minutes")) \
            or not 1 <= prop["job_timeout_minutes"] <= 5:
        errs.append("proposal.job_timeout_minutes: int 1..5 (mini-build)")
    if prop.get("self_audit") is not True:
        errs.append("proposal.self_audit: true obrigatorio nesta lane")
    if prop.get("concurrency_cancel") is not False:
        errs.append("proposal.concurrency_cancel: false (cancelar check "
                    "obrigatorio proibido)")

    checks = m.get("checks")
    if not isinstance(checks, list) or len(checks) != len(MATRIX):
        errs.append(f"checks: exatamente {list(MATRIX)}")
        checks = checks if isinstance(checks, list) else []
    for i, c in enumerate(checks):
        if not isinstance(c, dict) or set(c) != CHECK_KEYS:
            errs.append(f"checks[{i}]: chaves exatas {sorted(CHECK_KEYS)}")
            continue
        if i < len(MATRIX) and c["id"] != MATRIX[i]:
            errs.append(f"checks[{i}].id: deve ser {MATRIX[i]!r}")
        if not _is_int(c["timeout_minutes"]) \
                or not 1 <= c["timeout_minutes"] <= 5:
            errs.append(f"checks[{i}].timeout_minutes: int 1..5")
        if c["required"] is not True:
            errs.append(f"checks[{i}].required: true (check opcional "
                        "nao e gate)")

    vectors = m.get("vectors")
    if not isinstance(vectors, list) or len(vectors) != len(VECTORS):
        errs.append(f"vectors: exatamente {len(VECTORS)} (ordem fixa)")
        vectors = vectors if isinstance(vectors, list) else []
    vec = {}
    for i, v in enumerate(vectors):
        if not isinstance(v, dict) or set(v) != VECTOR_KEYS:
            errs.append(f"vectors[{i}]: chaves exatas {sorted(VECTOR_KEYS)}")
            continue
        vid, vgate = VECTORS[i] if i < len(VECTORS) else (None, None)
        if v["id"] != vid or v["gate"] != vgate:
            errs.append(f"vectors[{i}]: deve ser {vid!r}/{vgate}")
            continue
        for campo in ("baseline", "proposed"):
            if v[campo] not in ("open", "closed"):
                errs.append(f"vectors.{vid}.{campo}: open|closed")
        vec[vid] = v
        if v["baseline"] == "closed" and v["proposed"] == "open":
            errs.append(f"vectors.{vid}: proposta reabre vetor fechado")
        if vid in RESIDUAL_OPEN and v["proposed"] != "open":
            errs.append(f"vectors.{vid}: residuo nao fecha offline; "
                        "proposed=open obrigatorio (declarar fechado mente)")
    # Anti-mentira contra medicao/baseline.
    def _equiv(vid, aberto, motivo):
        if vid in vec and (vec[vid]["baseline"] == "open") != bool(aberto):
            errs.append(f"vectors.{vid}.baseline inconsistente: {motivo}")
    _equiv("unpinned-action", not pinned, "open sse checkout sem pin SHA")
    _equiv("persist-credentials-default",
           base.get("persist_credentials") is not False,
           "open sse persist_credentials ligado")
    _equiv("qemu-absent-no-marker",
           base.get("qemu") == "absent-no-real-kernel",
           "open sse qemu ausente/sem kernel real")
    _equiv("pytest-style-zero-tests",
           _is_int(meas.get("pytest_style_files"))
           and meas["pytest_style_files"] > 0,
           "open sse medicao tem arquivo pytest-style")
    _equiv("discover-loader-errors",
           _is_int(meas.get("loader_errors")) and meas["loader_errors"] > 0,
           "open sse medicao tem erro de loader")
    _equiv("generic-module-collision",
           _is_int(meas.get("generic_checker_modules"))
           and meas["generic_checker_modules"] > 1,
           "open sse nome generico repetido nas lanes")

    gates = m.get("gates")
    status = {}
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates: exatamente G0..G5")
        gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        gid = f"G{i}"
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            errs.append(f"gates[{i}]: chaves exatas {sorted(GATE_KEYS)}")
            continue
        if g["id"] != gid or g["name"] != GATE_NAMES[gid]:
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]}")
        if g["status"] not in ("pending", "blocked", "pass-offline"):
            errs.append(f"gates[{i}].status: fora do enum")
        status[gid] = g["status"]
        strong = _evidence(g["evidence"], f"gates[{i}].evidence", errs)
        if g["status"] == "pass-offline" and not strong:
            errs.append(f"{gid}: pass-offline exige evidencia rc=0")
    if status.get("G5") != "blocked":
        errs.append("G5: flash-authorization sempre blocked nesta lane")
    if status.get("G4") == "pass-offline":
        errs.append("G4: sem kernel real/marcador, pass e mentira")
    for i in range(1, 5):
        if status.get(f"G{i}") == "pass-offline":
            for j in range(i):
                if status.get(f"G{j}") != "pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")
    # Gate nao fecha com vetor do gate aberto no BASELINE (proposta
    # nao aplicada nao e CI real).
    for gid in ("G2", "G3"):
        abertos = [vid for vid, g in VECTORS if g == gid
                   and vec.get(vid, {}).get("baseline") == "open"]
        if status.get(gid) == "pass-offline" and abertos:
            errs.append(f"{gid}: pass com vetor baseline aberto {abertos} "
                        "(proposta nao aplicada nao fecha gate)")

    score = m.get("score")
    if not isinstance(score, dict) or set(score) != SCORE_KEYS:
        errs.append(f"score: chaves exatas {sorted(SCORE_KEYS)}")
        score = score if isinstance(score, dict) else {}
    off, hw = score.get("offline_percent"), score.get("hw_percent")
    if not _is_int(off) or not 0 <= off <= 100:
        errs.append("score.offline_percent: int 0..100 (bool nao vale)")
    if not _is_int(hw) or hw != 0:
        errs.append("score.hw_percent: 0 nesta lane (sem prova HW)")
    closed_prop = sum(1 for v in vec.values() if v["proposed"] == "closed")
    pass_gates = sum(1 for i in range(5)
                     if status.get(f"G{i}") == "pass-offline")
    expected = round(closed_prop / len(VECTORS) * 60 + pass_gates / 5 * 40)
    if _is_int(off) and len(vec) == len(VECTORS) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} "
                    f"(vetores proposta fechados/16*60 + gates/5*40), "
                    f"veio {off}")
    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")
    return errs


# ---- Scanner de workflow: template exato -----------------------------------
# Linhas de codigo canonicas da proposta. Comentario puro e linha
# vazia livres; qualquer outra linha fora do template reprova.
# Checkout aceita @vN ou @SHA40 (pin futuro sem mudar o resto).
TEMPLATE = ('name: mini-build', 'on: [push, pull_request, workflow_dispatch]', 'permissions:', '  contents: read', 'concurrency:', '  group: mini-build-${{ github.ref }}', '  cancel-in-progress: false', 'jobs:', '  mini:', '    runs-on: ubuntu-24.04', '    timeout-minutes: 5', '    strategy:', '      fail-fast: false', '      matrix:', '        check: [python-0, python-1, python-2, python-3, shell, dtc, docs]', '    steps:', '      - uses: actions/checkout@v4', '        with:', '          persist-credentials: false', '      - name: ci5-self-audit', '        run: |', '          set -euo pipefail', '          python3 -B lab/swarm/w5-73-ci5/ci5_check.py .github/workflows/mini-build.yml lab/swarm/w5-73-ci5/ci5_manifest.json', '      - name: ${{ matrix.check }}', '        env:', '          PYTHONDONTWRITEBYTECODE: "1"', '        run: |', '          set -euo pipefail', '          case "${{ matrix.check }}" in', '            python-0)', '              python3 -B lab/swarm/w5-73-ci5/ci5_run_shard.py 0 4', '              ;;', '            python-1)', '              python3 -B lab/swarm/w5-73-ci5/ci5_run_shard.py 1 4', '              ;;', '            python-2)', '              python3 -B lab/swarm/w5-73-ci5/ci5_run_shard.py 2 4', '              ;;', '            python-3)', '              python3 -B lab/swarm/w5-73-ci5/ci5_run_shard.py 3 4', '              ;;', '            shell)', '              list=$(mktemp)', '              find . -path ./.git -prune -o -name \'*.sh\' -print0 | sort -z > "$list"', '              mapfile -d \'\' files < "$list"', '              rm -f "$list"', '              (( ${#files[@]} > 0 ))', '              for f in "${files[@]}"; do', '                bash -n "$f"', '              done', '              ;;', '            dtc)', '              command -v dtc', '              dtc --version', '              list=$(mktemp)', '              find . -path ./.git -prune -o -name \'*.dts\' -print0 | sort -z > "$list"', '              mapfile -d \'\' files < "$list"', '              rm -f "$list"', '              (( ${#files[@]} > 0 ))', '              for f in "${files[@]}"; do', '                dtc -I dts -O dtb -o /dev/null "$f"', '              done', '              ;;', '            docs)', '              grep -q "NAO-FLASHABLE" README.md', '              grep -q "NAO-FLASHABLE" AGENTS.md', '              python3 -B -c "import subprocess; files=subprocess.check_output([\'git\',\'ls-files\'],text=True).splitlines(); assert len(files) > 0, \'zero arquivos versionados\'; assert not any(f.endswith(\'.pyc\') or \'__pycache__\' in f for f in files), \'bytecode versionado proibido\'"', '              ;;', '            *)', '              echo "check desconhecido na matriz" >&2', '              exit 1', '              ;;', '          esac')

DIAGNOSTICS = (
    (re.compile(r"\|\|"), "masking: '||' mascara rc"),
    (re.compile(r"continue-on-error"), "continue-on-error proibido"),
    (re.compile(r"cancel-in-progress:\s*true"),
     "concurrency cancelando check obrigatorio proibido"),
    (re.compile(r"pull_request_target|workflow_run|paths-ignore"
                r"|branches-ignore|types:"), "trigger/filtro que some "
     "com check obrigatorio proibido"),
    (re.compile(r"unittest discover"),
     "discover completo num job so: estoura orcamento/loader (use shard)"),
    (re.compile(r"self-hosted|ubuntu-latest"),
     "runner flutuante/self-hosted proibido"),
    (re.compile(r"secrets\.|github\.event|github\.head_ref|inputs\."),
     "injecao de contexto/segredo proibida"),
    (re.compile(r"\b(curl|wget|apt-get|pip3?\s+install|sudo)\b"),
     "rede/privilegio sem pin proibido"),
    (re.compile(r"GITHUB_ENV|GITHUB_PATH|LD_PRELOAD|PYTHONPATH"),
     "env-hijack proibido"),
    (re.compile(r"actions/cache|upload-artifact|download-artifact"),
     "cache/artifact fora da allowlist (envenenamento/confusao)"),
    (re.compile(r"-kernel\s+/dev/"), "qemu -kernel /dev/* e smoke falso"),
    (re.compile(r"fastboot|mkfs|dd\s+if="), "escrita/flash proibido"),
)


def _code_lines(text):
    return [ln.rstrip() for ln in text.splitlines()
            if ln.strip() and not ln.lstrip().startswith("#")]


def validate_workflow_text(text):
    """Erros de um workflow: template exato ci5 ou reprova."""
    errs = []
    if not isinstance(text, str) or not text.strip():
        return ["workflow: texto nao-vazio obrigatorio"]
    if "\t" in text:
        errs.append("workflow: tab proibido (YAML ambiguo)")
    if VERDICT not in text:
        errs.append("workflow: marcador NAO-FLASHABLE obrigatorio")
    if IP_RE.search(text):
        errs.append("workflow: IP literal proibido")
    code = "\n".join(_code_lines(text))
    # .pyc aparece no check anti-bytecode do template: fora daqui.
    if re.search(r"(/home/|/Users/|\.env\b|password|passwd|api[_-]?key"
                 r"|BEGIN [A-Z ]*PRIVATE KEY)", code, re.IGNORECASE):
        errs.append("workflow: vazamento (home/segredo) proibido")
    for rx, msg in DIAGNOSTICS:
        if rx.search(code):
            errs.append(f"workflow: {msg}")
    lines = _code_lines(text)
    # Comentario inline em linha de codigo esconde drift: reprova.
    for ln in lines:
        if " #" in ln:
            errs.append(f"workflow: comentario inline proibido: {ln.strip()}")
            break
    norm = [re.sub(r"actions/checkout@(v\d+|[0-9a-f]{40})",
                   "actions/checkout@REF", ln) for ln in lines]
    tmpl = [re.sub(r"actions/checkout@(v\d+|[0-9a-f]{40})",
                   "actions/checkout@REF", ln) for ln in TEMPLATE]
    if norm != tmpl:
        for i, (got, want) in enumerate(zip(norm, tmpl)):
            if got != want:
                errs.append(f"workflow: linha {i + 1} fora do template "
                            f"ci5: {got.strip()!r} != {want.strip()!r}")
                break
        if len(norm) != len(tmpl):
            errs.append(f"workflow: {len(norm)} linhas de codigo, "
                        f"template exige {len(tmpl)} "
                        "(step/check a mais ou a menos reprova)")
    return errs


def _load_strict(text):
    def no_dup(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"chave duplicada: {k}")
            obj[k] = v
        return obj

    def no_const(name):
        raise ValueError(f"constante proibida: {name}")

    return json.loads(text, object_pairs_hook=no_dup,
                      parse_constant=no_const)


def main(argv):
    if len(argv) < 2:
        print("uso: ci5_check.py <manifesto.json|workflow.yml> [...]",
              file=sys.stderr)
        return 2
    rc = 0
    for arg in argv[1:]:
        try:
            text = Path(arg).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            print(f"FAIL {arg}: ilegivel ({exc.__class__.__name__})")
            rc = 1
            continue
        if arg.endswith((".yml", ".yaml")):
            errs = validate_workflow_text(text)
        elif arg.endswith(".json"):
            try:
                errs = validate(_load_strict(text))
            except (json.JSONDecodeError, ValueError) as exc:
                errs = [f"JSON invalido/estrito: {exc}"]
        else:
            errs = ["extensao nao suportada (so .json/.yml/.yaml)"]
        if errs:
            rc = 1
            print(f"FAIL {arg}")
            for e in errs:
                print(f"  - {e}")
        else:
            print(f"PASS {arg} ({VERDICT})")
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
