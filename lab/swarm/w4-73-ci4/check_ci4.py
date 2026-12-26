#!/usr/bin/env python3
"""Checker fail-closed da lane w4-73-ci4 (CI 7.3, rodin/MT6899).

Quarta passada: auditoria adversarial da PROPOSTA ci3. Mutacoes que
passavam no scanner ci3 (verificadas executando o checker ci3 sobre
a proposta ci3 mutada, e a semantica bash executando bash):

- encolher o que roda: matriz [python] so, exclude do dtc, trigger
  so push / paths-ignore / branches / types [closed], job renomeado;
- mascarar sem ``||``: ``if cmd; then echo; fi``, ``cmd && echo``,
  ``until cmd; do break; done``, ``local/export x=$(cmd)`` (falha em
  condicao/atribuicao e isenta do ``set -e``), ``set +o errexit`` /
  ``set +o pipefail``, ``coproc``, funcao/alias que sombreia a
  ferramenta, ``:``/``echo`` no lugar do check, remover o unittest
  mantendo a guarda de contagem;
- guarda como texto: ``echo '${#files[@]} > 0'`` e
  ``print('countTestCases')`` satisfaziam o scanner ci3 sem executar;
- estreitar/suprimir: unittest ``-k``, find ``-maxdepth``, grep
  vacuo, dtc ``-f -q -Wno-*``, ``make -i CC=true KCFLAGS=-w``,
  ``python3 -O``/``PYTHONOPTIMIZE`` (assert removido);
- sequestrar ambiente/contexto: ``LD_PRELOAD``, ``PYTHONPATH``,
  ``GITHUB_ENV``/``GITHUB_PATH``, ``${{ inputs.* }}``,
  ``github.head_ref``, checkout com ``ref``/``token``/sparse,
  ``defaults``/``working-directory``/``environment``/``needs``/
  ``secrets: inherit``/concurrency com expressao/fail-fast true,
  permissions com escopo extra, ``git push``/ssh/docker
  ``--privileged``/``base64 -d | bash``, ``2>/dev/null``.

Conclusao da lane: denylist de texto e contornavel por construcao.
O checker ci4 e ALLOWLIST canonica: o workflow proposto tem que ser
linha a linha o template esperado (comentario puro e linha vazia
livres; checkout ``@vN`` ou ``@SHA40``), mais diagnosticos nomeados
por vetor para a mutacao dizer o que quebrou. Mudanca legitima de
CI atualiza template + testes na mesma revisao, nao passa calada.

Manifesto: ``baseline`` descreve a proposta ci3 auditada; vetor
``baseline: open`` = a mutacao PASSA no scanner ci3 (nao quer dizer
presente no arquivo ci3). ``proposed: closed`` = o ci4 reprova a
mutacao. Residuos abertos de proposito: pin SHA do checkout (hash
nao se inventa) e qemu real (kernel nao existe). PASS e honestidade
da descricao, nunca CI verde nem autorizacao: NAO-FLASHABLE, HW=0,
G5 sempre blocked.

Uso: check_ci4.py <manifesto.json|workflow.yml> [...] -> 0 se passam.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w4-73-ci4"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {"lane", "kernel_target", "claimed_verdict", "flashable",
            "authorizes_flash", "executes_hardware", "baseline",
            "checks", "vectors", "gates", "score", "forbidden_actions"}
BASELINE_KEYS = {"ref", "scanner", "matrix", "triggers", "permissions",
                 "checkout", "checkout_pinned", "persist_credentials",
                 "qemu"}
CHECK_KEYS = {"id", "command_kind", "timeout_minutes", "required"}
VECTOR_KEYS = {"id", "gate", "baseline", "proposed"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

CHECKS = (("python", "py-compile-unittest"), ("shell", "bash-n"),
          ("dtc", "dtc-compile"), ("docs", "grep-nao-flashable"))
MATRIX = ["python", "shell", "dtc", "docs"]
TRIGGERS = ["push", "pull_request", "workflow_dispatch"]
PERMISSIONS = {"contents-read-only", "extra-read-scopes",
               "absent-default", "write"}
QEMU_STATES = {"absent-no-real-kernel", "dev-null",
               "built-image-with-marker"}
VECTOR_STATUS = {"open", "closed"}

# Ordem fixa. baseline=open: mutacao passa no scanner ci3 (provado).
# proposed=closed: ci4 reprova (provado nos testes). Dois residuos.
VECTORS = (
    ("matrix-or-trigger-shrink", "G2"),
    ("required-check-identity", "G2"),
    ("condition-exempt-masking", "G2"),
    ("errexit-pipefail-downgrade", "G2"),
    ("assert-strip-optimize", "G2"),
    ("guard-as-text", "G2"),
    ("noop-or-missing-check-command", "G2"),
    ("test-or-find-narrowing", "G2"),
    ("tool-flag-suppression", "G2"),
    ("dynamic-exec-or-shadow", "G2"),
    ("env-hijack", "G2"),
    ("context-injection", "G2"),
    ("checkout-scope-hijack", "G2"),
    ("workflow-shape-drift", "G2"),
    ("egress-or-writeback", "G2"),
    ("stderr-or-pipe-filter", "G2"),
    ("unpinned-action", "G3"),
    ("permissions-extra-scope", "G3"),
    ("persist-credentials-default", "G3"),
    ("qemu-absent-no-marker", "G4"),
)
GATE_NAMES = {"G0": "inventory", "G1": "adversarial-matrix",
              "G2": "fail-closed", "G3": "permissions-pinning",
              "G4": "qemu-smoke-real", "G5": "flash-authorization"}
FORBIDDEN = {"flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"}
GATE_STATUS = {"pending", "blocked", "pass-offline"}
EVIDENCE_KINDS = {"doc", "workflow", "log", "test", "primary-source"}
HASH_KINDS = {"workflow", "primary-source"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
PIN_RE = re.compile(r"^[0-9a-f]{40}$")
CHECKOUT_RE = re.compile(r"^actions/checkout@(v\d+|[0-9a-f]{40})$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(r"(/home/|/Users/|\.env\b|token|secret|password"
                     r"|passwd|api[_-]?key|\.pyc\b"
                     r"|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_str(v):
    return isinstance(v, str) and v != "" and v == v.strip()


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


def _check_evidence(ev, path, errs):
    if not isinstance(ev, list):
        errs.append(f"{path}: evidence deve ser lista")
        return False
    strong = False
    for i, item in enumerate(ev):
        p = f"{path}[{i}]"
        if not isinstance(item, dict) or set(item) != EVIDENCE_KEYS:
            errs.append(f"{p}: chaves exatas {sorted(EVIDENCE_KEYS)}")
            continue
        if item["kind"] not in EVIDENCE_KINDS:
            errs.append(f"{p}.kind: fora do enum {sorted(EVIDENCE_KINDS)}")
        ref = item["ref"]
        if not _is_str(ref) or ref.startswith("/") or ".." in ref.split("/"):
            errs.append(f"{p}.ref: caminho relativo limpo obrigatorio")
        sha = item["sha256"]
        if sha is not None and not (isinstance(sha, str) and SHA_RE.match(sha)):
            errs.append(f"{p}.sha256: 64 hex minusculos ou null")
        if item["kind"] in HASH_KINDS and sha is None:
            errs.append(f"{p}.sha256: obrigatorio p/ kind={item['kind']}")
        rc = item["rc"]
        if not _is_int(rc) or rc < 0:
            errs.append(f"{p}.rc: int >= 0 (bool nao vale)")
        elif rc == 0 and (item["kind"] not in HASH_KINDS or sha is not None):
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
    if base.get("ref") != "lab/swarm/w3-73-ci3/proposed-mini-build.yml":
        errs.append("baseline.ref: proposta ci3 auditada obrigatoria")
    if base.get("scanner") != "w3-73-ci3":
        errs.append("baseline.scanner: deve ser 'w3-73-ci3'")
    if base.get("matrix") != MATRIX:
        errs.append(f"baseline.matrix: exatamente {MATRIX} (sem encolher)")
    if base.get("triggers") != TRIGGERS:
        errs.append(f"baseline.triggers: exatamente {TRIGGERS}")
    if base.get("permissions") not in PERMISSIONS:
        errs.append(f"baseline.permissions: enum {sorted(PERMISSIONS)}")
    checkout = base.get("checkout")
    cm = CHECKOUT_RE.match(checkout) if isinstance(checkout, str) else None
    if not cm:
        errs.append("baseline.checkout: actions/checkout@vN|SHA40 obrigatorio")
    pinned = base.get("checkout_pinned")
    if not isinstance(pinned, bool):
        errs.append("baseline.checkout_pinned: bool obrigatorio")
    elif cm and pinned != bool(PIN_RE.match(cm.group(1))):
        errs.append("baseline.checkout_pinned inconsistente com a ref "
                    "(tag nao e pin; pin e SHA 40 hex)")
    if base.get("persist_credentials") is not False \
            and not isinstance(base.get("persist_credentials"), bool):
        errs.append("baseline.persist_credentials: bool obrigatorio")
    if base.get("qemu") not in QEMU_STATES:
        errs.append(f"baseline.qemu: enum {sorted(QEMU_STATES)}")

    checks = m.get("checks")
    if not isinstance(checks, list) or len(checks) != len(CHECKS):
        errs.append(f"checks: lista com exatamente {[c for c, _ in CHECKS]}")
        checks = checks if isinstance(checks, list) else []
    for i, c in enumerate(checks):
        if not isinstance(c, dict) or set(c) != CHECK_KEYS:
            errs.append(f"checks[{i}]: chaves exatas {sorted(CHECK_KEYS)}")
            continue
        cid, kind = CHECKS[i] if i < len(CHECKS) else (None, None)
        if c["id"] != cid or c["command_kind"] != kind:
            errs.append(f"checks[{i}]: deve ser {cid!r}/{kind} (ordem fixa)")
        t = c["timeout_minutes"]
        if not _is_int(t) or not 1 <= t <= 5:
            errs.append(f"checks.{cid}.timeout_minutes: int 1..5 "
                        "(bool/float nao vale)")
        if c["required"] is not True:
            errs.append(f"checks.{cid}.required: true obrigatorio "
                        "(check opcional nao e gate)")

    vectors = m.get("vectors")
    if not isinstance(vectors, list) or len(vectors) != len(VECTORS):
        errs.append(f"vectors: lista com exatamente {len(VECTORS)} vetores "
                    "(ordem fixa, sem omitir bypass)")
        vectors = vectors if isinstance(vectors, list) else []
    vec = {}
    for i, v in enumerate(vectors):
        if not isinstance(v, dict) or set(v) != VECTOR_KEYS:
            errs.append(f"vectors[{i}]: chaves exatas {sorted(VECTOR_KEYS)}")
            continue
        vid, vgate = VECTORS[i] if i < len(VECTORS) else (None, None)
        if v["id"] != vid or v["gate"] != vgate:
            errs.append(f"vectors[{i}]: deve ser {vid!r}/{vgate} (ordem fixa)")
            continue
        for campo in ("baseline", "proposed"):
            if v[campo] not in VECTOR_STATUS:
                errs.append(f"vectors.{vid}.{campo}: enum "
                            f"{sorted(VECTOR_STATUS)}")
        vec[vid] = v
    closed_proposed = sum(1 for v in vec.values()
                          if v["proposed"] == "closed")

    def gate_closed(gid, campo):
        return len(vec) == len(VECTORS) and all(
            vec[vid][campo] == "closed"
            for vid, g in VECTORS if g == gid)

    def _equiv(vid, aberto, motivo):
        if vid in vec and (vec[vid]["baseline"] == "open") != bool(aberto):
            errs.append(f"vectors.{vid}.baseline inconsistente: {motivo}")

    _equiv("unpinned-action", pinned is not True,
           "open sse checkout sem pin SHA")
    _equiv("qemu-absent-no-marker",
           base.get("qemu") != "built-image-with-marker",
           "open sse sem kernel real com marcador")
    _equiv("persist-credentials-default",
           base.get("persist_credentials") is not False,
           "open sse persist-credentials nao e false")
    _equiv("permissions-extra-scope",
           base.get("permissions") != "contents-read-only"
           or vec.get("permissions-extra-scope", {}).get("baseline") == "open",
           "scanner ci3 aceita escopo extra (open) ou baseline ja tem extra")
    for vid, v in vec.items():
        if v["baseline"] == "closed" and v["proposed"] == "open":
            errs.append(f"vectors.{vid}: proposta reabre vetor fechado "
                        "(regressao)")

    gates = m.get("gates")
    gate_status = {}
    if not isinstance(gates, list) or len(gates) != 6:
        errs.append("gates: lista com exatamente G0..G5")
        gates = gates if isinstance(gates, list) else []
    for i, g in enumerate(gates):
        gid = f"G{i}"
        if not isinstance(g, dict) or set(g) != GATE_KEYS:
            errs.append(f"gates[{i}]: chaves exatas {sorted(GATE_KEYS)}")
            continue
        if g["id"] != gid or g["name"] != GATE_NAMES[gid]:
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]} "
                        "(ordem fixa)")
        if g["status"] not in GATE_STATUS:
            errs.append(f"gates[{i}].status: enum {sorted(GATE_STATUS)}")
        gate_status[gid] = g["status"]
        strong = _check_evidence(g["evidence"], f"gates[{i}].evidence", errs)
        if g["status"] == "pass-offline" and not strong:
            errs.append(f"{gid}: pass-offline exige evidencia rc=0")
    if gate_status.get("G5") != "blocked":
        errs.append("G5: flash-authorization sempre blocked nesta lane")
    for i in range(1, 5):
        if gate_status.get(f"G{i}") == "pass-offline":
            for j in range(i):
                if gate_status.get(f"G{j}") != "pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")

    # Gate so passa sobre o BASELINE fechado: proposta nao aplicada
    # nao fecha gate nenhum (ci4 proposta != CI real).
    conds = {
        "G2": gate_closed("G2", "baseline"),
        "G3": gate_closed("G3", "baseline") and pinned is True
              and base.get("permissions") == "contents-read-only"
              and base.get("persist_credentials") is False,
        "G4": gate_closed("G4", "baseline")
              and base.get("qemu") == "built-image-with-marker",
    }
    for gid, cond in conds.items():
        if gate_status.get(gid) == "pass-offline" and not cond:
            errs.append(f"{gid} pass exige baseline fechado "
                        "(proposta nao aplicada nao fecha gate)")
        prev = f"G{int(gid[1]) - 1}"
        if cond and gate_status.get(prev) == "pass-offline" \
                and gate_status.get(gid) not in (None, "pass-offline"):
            errs.append(f"{gid}: condicao satisfeita exige pass-offline "
                        "(nao esconder)")

    score = m.get("score")
    if not isinstance(score, dict) or set(score) != SCORE_KEYS:
        errs.append(f"score: chaves exatas {sorted(SCORE_KEYS)}")
        score = score if isinstance(score, dict) else {}
    off, hw = score.get("offline_percent"), score.get("hw_percent")
    if not _is_int(off) or not 0 <= off <= 100:
        errs.append("score.offline_percent: int 0..100 (bool nao vale)")
    if not _is_int(hw) or hw != 0:
        errs.append("score.hw_percent: 0 nesta lane (sem prova de hardware)")
    pass_gates = sum(1 for i in range(5)
                     if gate_status.get(f"G{i}") == "pass-offline")
    # Formula (proposta): vetores fechados na proposta valem 60,
    # gates G0-G4 pass valem 40. Nao e placar do CI real.
    expected = round(closed_proposed / len(VECTORS) * 60
                     + pass_gates / 5 * 40)
    if _is_int(off) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} pela "
                    f"formula, veio {off}")
    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")
    return errs


# ---- Scanner de workflow: template canonico + diagnosticos --------------
# Linhas de codigo esperadas, exatas e na ordem (comentario puro e
# linha vazia livres). "@CHECKOUT@" aceita @vN ou @SHA40.
EXPECTED_LINES = ('name: mini-build', 'on: [push, pull_request, workflow_dispatch]', 'permissions:', '  contents: read', 'jobs:', '  mini:', '    runs-on: ubuntu-24.04', '    timeout-minutes: 5', '    strategy:', '      fail-fast: false', '      matrix:', '        check: [python, shell, dtc, docs]', '    steps:', '      - uses: actions/checkout@CHECKOUT@', '        with:', '          persist-credentials: false', '      - name: ${{ matrix.check }}', '        env:', '          PYTHONDONTWRITEBYTECODE: "1"', '        run: |', '          set -euo pipefail', '          case "${{ matrix.check }}" in', '            python)', '              python3 -B -c "import ast,pathlib,unittest; files=[p for p in pathlib.Path(\'.\').rglob(\'*.py\') if \'.git\' not in p.parts]; assert len(files) > 0, \'zero arquivos python\'; [ast.parse(p.read_text()) for p in files]; suite=unittest.TestLoader().discover(\'tests\'); assert suite.countTestCases() > 0, \'zero testes\'"', '              python3 -B -m unittest discover -s tests -v', '              ;;', '            shell)', '              list=$(mktemp)', '              find . -path ./.git -prune -o -name \'*.sh\' -print0 | sort -z > "$list"', '              mapfile -d \'\' files < "$list"', '              rm -f "$list"', '              (( ${#files[@]} > 0 ))', '              for f in "${files[@]}"; do', '                bash -n "$f"', '              done', '              ;;', '            dtc)', '              command -v dtc', '              list=$(mktemp)', '              find . -path ./.git -prune -o -name \'*.dts\' -print0 | sort -z > "$list"', '              mapfile -d \'\' files < "$list"', '              rm -f "$list"', '              (( ${#files[@]} > 0 ))', '              for f in "${files[@]}"; do', '                dtc -I dts -O dtb -o /dev/null "$f"', '              done', '              ;;', '            docs)', '              grep -q "NAO-FLASHABLE" README.md', '              grep -q "NAO-FLASHABLE" AGENTS.md', '              python3 -B -c "import subprocess; files=subprocess.check_output([\'git\',\'ls-files\'],text=True).splitlines(); assert len(files) > 0, \'zero arquivos versionados\'; assert not any(f.endswith(\'.pyc\') or \'__pycache__\' in f for f in files), \'bytecode versionado proibido\'"', '              ;;', '            *)', '              echo "check desconhecido na matriz" >&2', '              exit 1', '              ;;', '          esac')

DIAGNOSTICS = (
    (re.compile(r"check:\s*\[(?!python, shell, dtc, docs\])"),
     "matrix-or-trigger-shrink: matriz nao e [python, shell, dtc, docs]"),
    (re.compile(r"\b(exclude|include|max-parallel)\s*:"),
     "matrix-or-trigger-shrink: exclude/include/max-parallel proibido"),
    (re.compile(r"paths(-ignore)?\s*:|branches(-ignore)?\s*:|types\s*:|tags\s*:"),
     "matrix-or-trigger-shrink: filtro de trigger proibido"),
    (re.compile(r"^\s*if\s+.*;\s*then|^\s*until\b|&&|"
                r"\b(local|declare|export|readonly)\s+\w+=\$\(", re.M),
     "condition-exempt-masking: if/until/&&/atribuicao $() isenta do set -e"),
    (re.compile(r"set\s+\+|shopt\b"),
     "errexit-pipefail-downgrade: set +.../shopt proibido"),
    (re.compile(r"python3?\s+-\w*O|PYTHONOPTIMIZE"),
     "assert-strip-optimize: python -O/PYTHONOPTIMIZE remove assert"),
    (re.compile(r"(echo|print)\s*\(?\s*['\"][^'\"]*"
                r"(countTestCases|\$\{#\w+\[@\]\})"),
     "guard-as-text: guarda em echo/print nao executa"),
    (re.compile(r"^\s*:\s*$|^\s*echo\s+\"\$f\"\s*$", re.M),
     "noop-or-missing-check-command: ':'/echo no lugar do check"),
    (re.compile(r"unittest.*\s(-k|-p|--pattern)\b|-maxdepth\b|"
                r"grep\s+-q\s+\.\s"),
     "test-or-find-narrowing: -k/-p/-maxdepth/grep vacuo proibido"),
    (re.compile(r"\bdtc\s+.*(-f\b|-q\b|-Wno)|\bmake\b.*(-i\b|--ignore-errors|"
                r"CC=|KCFLAGS)"),
     "tool-flag-suppression: dtc -f/-q/-Wno, make -i/CC=/KCFLAGS proibido"),
    (re.compile(r"\b(eval|coproc|alias|nohup|setsid|disown)\b|"
                r"\b(bash|sh)\s+-c\b|^\s*(source|\.)\s+\S|"
                r"^\s*\w+\s*\(\)\s*\{", re.M),
     "dynamic-exec-or-shadow: eval/bash -c/source/alias/funcao/coproc proibido"),
    (re.compile(r"LD_PRELOAD|LD_LIBRARY_PATH|PYTHONPATH|PYTHONSTARTUP|"
                r"BASH_ENV|GITHUB_ENV|GITHUB_PATH|GITHUB_OUTPUT|"
                r"NODE_OPTIONS|^\s*PATH\s*[:=]|\bGIT_(DIR|WORK_TREE|CONFIG)"),
     "env-hijack: env que sequestra ferramenta proibido"),
    (re.compile(r"inputs\.|github\.(head_ref|ref_name|token|actor|event)"),
     "context-injection: inputs/head_ref/ref_name/token/event proibido"),
    (re.compile(r"^\s*(ref|token|path|sparse-checkout|submodules|"
                r"fetch-depth|fetch-tags)\s*:", re.M),
     "checkout-scope-hijack: ref/token/path/sparse/submodules proibido"),
    (re.compile(r"^\s*(defaults|working-directory|environment|needs|"
                r"concurrency|secrets|container|services|shell|"
                r"continue-on-error|if)\s*:", re.M),
     "workflow-shape-drift: chave fora do template canonico"),
    (re.compile(r"fail-fast:\s*true|cancel-in-progress"),
     "workflow-shape-drift: fail-fast true/cancel-in-progress proibido"),
    (re.compile(r"\bgit\s+(push|commit|config)\b|\bgh\s|"
                r"\b(ssh|scp|rsync|nc|docker|podman|base64)\b|"
                r"chmod\s+\+x|--privileged"),
     "egress-or-writeback: push/gh/ssh/docker/base64/chmod +x proibido"),
    (re.compile(r"2>\s*/dev/null|2>&1\s*\|\s*grep\s+-v|\|\s*tee\b"),
     "stderr-or-pipe-filter: 2>/dev/null/grep -v/tee esconde evidencia"),
    (re.compile(r"^\s+(actions|id-token|attestations|checks|statuses|"
                r"pull-requests|issues|packages)\s*:", re.M),
     "permissions-extra-scope: so contents: read no template"),
    (re.compile(r"\|\||\btrap\b|\bexit\s+0\b|continue-on-error|"
                r"self-hosted|ubuntu-latest|secrets\.|"
                r"\b(curl|wget|apt-get|sudo)\b|pip3?\s+install|"
                r"pull_request_target|workflow_run|fastboot|mkfs"),
     "bypass ci3: padrao ja proibido na lane anterior"),
)


def validate_workflow_text(text):
    """Erros de um workflow: template canonico exato ou reprova."""
    errs = []
    if not isinstance(text, str) or not text.strip():
        return ["workflow: texto nao-vazio obrigatorio"]
    if "\t" in text:
        errs.append("workflow: tab proibido (YAML ambiguo)")
    if "NAO-FLASHABLE" not in text:
        errs.append("workflow: marcador NAO-FLASHABLE obrigatorio")
    if IP_RE.search(text):
        errs.append("workflow: IP literal proibido")
    code_lines = [ln.rstrip() for ln in text.splitlines()
                  if ln.strip() and not ln.lstrip().startswith("#")]
    code = "\n".join(code_lines)
    if re.search(r"(/home/|/Users/|\.env\b|password|passwd"
                 r"|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY)", code, re.I):
        errs.append("workflow: vazamento (home/segredo) proibido")
    for ln in code_lines:
        if " #" in ln:
            errs.append("workflow: comentario inline proibido "
                        "(template exato; comentario e linha pura)")
            break
    for rx, msg in DIAGNOSTICS:
        if rx.search(code):
            errs.append(f"workflow: {msg}")
    # Expressao ${{ }}: so matrix.check, exatamente 2x (name + case).
    exprs = re.findall(r"\$\{\{[^}]*\}\}", code)
    if exprs != ["${{ matrix.check }}"] * 2:
        errs.append("workflow: context-injection: so ${{ matrix.check }} "
                    f"2x no template, veio {exprs}")
    # Template exato, linha a linha.
    esperado = list(EXPECTED_LINES)
    obtido = []
    for ln in code_lines:
        m = re.match(r"^(\s*- uses: actions/checkout@)(v\d+|[0-9a-f]{40})$", ln)
        obtido.append(m.group(1) + "CHECKOUT@" if m else ln)
    if obtido != esperado:
        for i, (a, b) in enumerate(zip(obtido, esperado)):
            if a != b:
                errs.append(f"workflow: template canonico diverge na "
                            f"linha de codigo {i + 1}: esperado {b!r}, "
                            f"veio {a!r} (required-check-identity/"
                            "shape-drift: mudanca exige template+testes)")
                break
        else:
            errs.append(f"workflow: template canonico com "
                        f"{len(esperado)} linhas de codigo, veio "
                        f"{len(obtido)} (linha extra/ausente reprova)")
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
        print("uso: check_ci4.py <manifesto.json|workflow.yml> [...]",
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
