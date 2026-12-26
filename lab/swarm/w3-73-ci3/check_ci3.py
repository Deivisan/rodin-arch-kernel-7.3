#!/usr/bin/env python3
"""Checker fail-closed da lane w3-73-ci3 (CI 7.3, rodin/MT6899).

Terceira passada sobre o CI mini-build/qemu-smoke. A w1 fechou o
``|| true`` literal; esta lane fecha os bypasses que sobravam num
scanner de texto e numa proposta de workflow:

- mascaramento alternativo: ``|| :``, ``|| echo ok``, ``; echo OK``,
  ``set +e``, ``trap ... EXIT``, ``exit 0`` precoce, background ``&``
  (``wait`` sem pid retorna 0 mesmo com filho morto), ``! cmd``;
- job/step que nao roda mas fica verde: ``if: false``/``if: always()``,
  ``continue-on-error`` com qualquer valor (inclusive expressao),
  ``cancel-in-progress: true``;
- runner/shell sequestravel: ``self-hosted`` (poderia ser maquina com
  hardware), ``ubuntu-latest`` flutuante, ``shell:`` customizado,
  ``container:``/``services:``, ``uses:`` fora da allowlist
  (docker://, action local, reusable workflow, cache);
- injecao/vazamento: ``secrets.``, ``github.event`` em run, curl/wget/
  apt/pip/sudo (rede + privilegio sem pin), persist-credentials ligado;
- YAML que esconde: chave duplicada no mesmo nivel (ultima vence),
  ancora/alias/merge-key, tab, permissions inline com write, segundo
  job sem timeout (scanner antigo exigia so >=1 timeout no arquivo);
- check vacuo: find sem guarda de nao-vazio, unittest discover com
  zero testes, ``case`` sem branch default (valor de matriz errado
  passa verde), qemu sem assert de marcador no serial.

Manifesto JSON descreve o CI ATUAL honestamente (vetores abertos
declarados) e o estado da proposta. PASS = descricao honesta e
consistente, nunca CI verde, nunca autorizacao: veredito unico
NAO-FLASHABLE, HW=0, G5 sempre blocked.

Uso: check_ci3.py <manifesto.json|workflow.yml> [...] -> 0 se todos passam.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w3-73-ci3"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {
    "lane", "kernel_target", "claimed_verdict", "flashable",
    "authorizes_flash", "executes_hardware", "workflows", "jobs",
    "permissions_status", "actions", "qemu", "vectors", "gates",
    "score", "forbidden_actions",
}
WORKFLOW_KEYS = {"name", "path", "triggers"}
JOB_KEYS = {"id", "workflow", "timeout_minutes", "fail_closed",
            "masking", "command_kind", "requires_network"}
ACTION_KEYS = {"uses", "pinned"}
QEMU_KEYS = {"kernel", "timeout_seconds", "machine"}
VECTOR_KEYS = {"id", "gate", "current", "proposed"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

JOB_ORDER = ("python", "shell", "dtc", "docs", "qemu")
JOB_WORKFLOW = {"python": "mini-build", "shell": "mini-build",
                "dtc": "mini-build", "docs": "mini-build",
                "qemu": "qemu-smoke"}
JOB_COMMAND = {"python": "py-compile-unittest", "shell": "bash-n",
               "dtc": "dtc-compile", "docs": "grep-nao-flashable",
               "qemu": "qemu-virt-smoke"}
JOB_TIMEOUT_MAX = {"python": 5, "shell": 5, "dtc": 5, "docs": 5, "qemu": 3}
WORKFLOWS = ("mini-build", "qemu-smoke")
TRIGGERS_OK = {"push", "pull_request", "workflow_dispatch"}
MASKING = {"none", "or-true", "continue-on-error"}
PERMISSIONS_STATUS = {"absent-default", "explicit-read-only"}
QEMU_KERNELS = {"none-dev-null", "artifact-image", "built-image"}
VECTOR_STATUS = {"open", "closed"}

# Vetores de bypass, ordem fixa. gate = gate que o vetor bloqueia.
# current/proposed: open = bypass presente/possivel, closed = fechado.
VECTORS = (
    ("masking-or-true", "G2"),
    ("masking-semicolon-success", "G2"),
    ("vacuous-empty-check", "G2"),
    ("case-no-default", "G2"),
    ("continue-on-error", "G2"),
    ("job-if-skip-or-always", "G2"),
    ("self-hosted-or-floating-runner", "G2"),
    ("custom-shell", "G2"),
    ("credential-or-event-injection", "G2"),
    ("network-install-sudo", "G2"),
    ("duplicate-yaml-keys", "G2"),
    ("background-or-trap-masking", "G2"),
    ("dangerous-trigger", "G2"),
    ("uses-outside-allowlist", "G2"),
    ("unpinned-action", "G3"),
    ("permissions-absent-or-write", "G3"),
    ("persist-credentials-default", "G3"),
    ("qemu-dev-null-no-marker", "G4"),
)
VECTOR_GATE = dict(VECTORS)

GATE_NAMES = {
    "G0": "inventory",
    "G1": "matrix-timeouts",
    "G2": "fail-closed",
    "G3": "permissions-pinning",
    "G4": "qemu-smoke-real",
    "G5": "flash-authorization",
}
FORBIDDEN = {"flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"}
GATE_STATUS = {"pending", "blocked", "pass-offline"}
EVIDENCE_KINDS = {"doc", "workflow", "log", "test", "primary-source"}
HASH_KINDS = {"workflow", "primary-source"}

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
USES_RE = re.compile(r"^[a-z0-9][a-z0-9._-]*/[a-z0-9][a-z0-9._-]*@(.+)$")
PIN_RE = re.compile(r"^[0-9a-f]{40}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/home/|/Users/|\.env\b|token|secret|password|passwd|api[_-]?key"
    r"|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)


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

    wfs = m.get("workflows")
    if not isinstance(wfs, list) or len(wfs) != len(WORKFLOWS):
        errs.append(f"workflows: lista com exatamente {list(WORKFLOWS)}")
        wfs = wfs if isinstance(wfs, list) else []
    for i, w in enumerate(wfs):
        if not isinstance(w, dict) or set(w) != WORKFLOW_KEYS:
            errs.append(f"workflows[{i}]: chaves exatas {sorted(WORKFLOW_KEYS)}")
            continue
        if i < len(WORKFLOWS) and w["name"] != WORKFLOWS[i]:
            errs.append(f"workflows[{i}].name: deve ser {WORKFLOWS[i]!r} (ordem fixa)")
        if w["path"] != f".github/workflows/{w['name']}.yml":
            errs.append(f"workflows[{i}].path: deve ser .github/workflows/<name>.yml")
        trig = w["triggers"]
        if not isinstance(trig, list) or not trig or len(set(trig)) != len(trig) \
                or not set(trig) <= TRIGGERS_OK:
            errs.append(f"workflows[{i}].triggers: subconjunto nao-vazio de "
                        f"{sorted(TRIGGERS_OK)} sem duplicar "
                        "(pull_request_target/workflow_run proibidos)")

    jobs = m.get("jobs")
    if not isinstance(jobs, list) or len(jobs) != len(JOB_ORDER):
        errs.append(f"jobs: lista com exatamente {list(JOB_ORDER)}")
        jobs = jobs if isinstance(jobs, list) else []
    job_by_id = {}
    fail_closed_jobs = 0
    for i, j in enumerate(jobs):
        if not isinstance(j, dict) or set(j) != JOB_KEYS:
            errs.append(f"jobs[{i}]: chaves exatas {sorted(JOB_KEYS)}")
            continue
        jid = JOB_ORDER[i] if i < len(JOB_ORDER) else None
        if j["id"] != jid:
            errs.append(f"jobs[{i}].id: deve ser {jid!r} (ordem fixa, sem duplicar)")
            continue
        job_by_id[jid] = j
        if j["workflow"] != JOB_WORKFLOW[jid]:
            errs.append(f"jobs.{jid}.workflow: deve ser {JOB_WORKFLOW[jid]!r}")
        if j["command_kind"] != JOB_COMMAND[jid]:
            errs.append(f"jobs.{jid}.command_kind: deve ser {JOB_COMMAND[jid]!r}")
        t = j["timeout_minutes"]
        if not _is_int(t) or not 1 <= t <= JOB_TIMEOUT_MAX[jid]:
            errs.append(f"jobs.{jid}.timeout_minutes: int 1..{JOB_TIMEOUT_MAX[jid]} "
                        "(mini-build 1-5min, bool/float nao vale)")
        if j["masking"] not in MASKING:
            errs.append(f"jobs.{jid}.masking: enum {sorted(MASKING)}")
        if not isinstance(j["fail_closed"], bool):
            errs.append(f"jobs.{jid}.fail_closed: bool obrigatorio")
        elif j["fail_closed"] != (j["masking"] == "none"):
            errs.append(f"jobs.{jid}: fail_closed inconsistente com masking "
                        f"{j['masking']!r} (mascarado nao e fail-closed)")
        elif j["fail_closed"]:
            fail_closed_jobs += 1
        if not isinstance(j["requires_network"], bool):
            errs.append(f"jobs.{jid}.requires_network: bool obrigatorio")

    perm = m.get("permissions_status")
    if perm not in PERMISSIONS_STATUS:
        errs.append(f"permissions_status: enum {sorted(PERMISSIONS_STATUS)} "
                    "(write nao e opcao nesta lane)")
    actions = m.get("actions")
    if not isinstance(actions, list) or not actions:
        errs.append("actions: lista nao-vazia obrigatoria")
        actions = actions if isinstance(actions, list) else []
    all_pinned = bool(actions)
    for i, a in enumerate(actions):
        if not isinstance(a, dict) or set(a) != ACTION_KEYS:
            errs.append(f"actions[{i}]: chaves exatas {sorted(ACTION_KEYS)}")
            all_pinned = False
            continue
        match = USES_RE.match(a["uses"]) if isinstance(a["uses"], str) else None
        if not match:
            errs.append(f"actions[{i}].uses: formato owner/repo@ref obrigatorio")
            all_pinned = False
            continue
        if not isinstance(a["pinned"], bool):
            errs.append(f"actions[{i}].pinned: bool obrigatorio")
            all_pinned = False
        elif a["pinned"] != bool(PIN_RE.match(match.group(1))):
            errs.append(f"actions[{i}]: pinned inconsistente com ref "
                        f"{match.group(1)!r} (tag nao e pin; pin e SHA 40 hex)")
            all_pinned = False
        elif not a["pinned"]:
            all_pinned = False

    qemu = m.get("qemu")
    if not isinstance(qemu, dict) or set(qemu) != QEMU_KEYS:
        errs.append(f"qemu: chaves exatas {sorted(QEMU_KEYS)}")
        qemu = qemu if isinstance(qemu, dict) else {}
    if qemu.get("kernel") not in QEMU_KERNELS:
        errs.append(f"qemu.kernel: enum {sorted(QEMU_KERNELS)}")
    qt = qemu.get("timeout_seconds")
    if not _is_int(qt) or not 1 <= qt <= 60:
        errs.append("qemu.timeout_seconds: int 1..60 (smoke <=60s)")
    if qemu.get("machine") != "virt":
        errs.append("qemu.machine: deve ser 'virt' nesta lane")

    # ---- Vetores de bypass ------------------------------------------------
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
        for campo in ("current", "proposed"):
            if v[campo] not in VECTOR_STATUS:
                errs.append(f"vectors.{vid}.{campo}: enum {sorted(VECTOR_STATUS)}")
        vec[vid] = v
    closed_current = sum(1 for v in vec.values() if v["current"] == "closed")

    def gate_vectors_closed(gid, campo="current"):
        return all(vec[vid][campo] == "closed"
                   for vid, g in VECTORS if g == gid and vid in vec) \
            and len(vec) == len(VECTORS)

    # Vetor declarado nao pode mentir contra os outros campos (current).
    def _equiv(vid, condicao_aberto, motivo):
        if vid in vec and (vec[vid]["current"] == "open") != bool(condicao_aberto):
            errs.append(f"vectors.{vid}.current inconsistente: {motivo}")

    _equiv("masking-or-true",
           any(j.get("masking") == "or-true" for j in job_by_id.values()),
           "open sse algum job tem masking or-true")
    _equiv("continue-on-error",
           any(j.get("masking") == "continue-on-error"
               for j in job_by_id.values()),
           "open sse algum job tem masking continue-on-error")
    _equiv("permissions-absent-or-write", perm == "absent-default",
           "open sse permissions_status absent-default")
    _equiv("unpinned-action", not all_pinned,
           "open sse alguma action sem pin SHA")
    _equiv("qemu-dev-null-no-marker", qemu.get("kernel") == "none-dev-null",
           "open sse qemu.kernel none-dev-null")
    # Proposta nao pode regredir vetor ja fechado no current.
    for vid, v in vec.items():
        if v["current"] == "closed" and v["proposed"] == "open":
            errs.append(f"vectors.{vid}: proposta reabre vetor fechado (regressao)")

    # ---- Gates -------------------------------------------------------------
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
            errs.append(f"gates[{i}]: deve ser {gid}/{GATE_NAMES[gid]} (ordem fixa)")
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

    all_fc = len(job_by_id) == len(JOB_ORDER) and fail_closed_jobs == len(JOB_ORDER)
    g2_cond = all_fc and gate_vectors_closed("G2")
    g3_cond = perm == "explicit-read-only" and all_pinned \
        and gate_vectors_closed("G3")
    qemu_job = job_by_id.get("qemu", {})
    g4_cond = qemu.get("kernel") != "none-dev-null" \
        and qemu_job.get("fail_closed") is True \
        and gate_vectors_closed("G4")
    for gid, cond, motivo in (
            ("G2", g2_cond, "todos jobs fail_closed + vetores G2 fechados"),
            ("G3", g3_cond, "permissions read-only + pin + vetores G3 fechados"),
            ("G4", g4_cond, "kernel real + qemu fail_closed + vetor G4 fechado")):
        if gate_status.get(gid) == "pass-offline" and not cond:
            errs.append(f"{gid} pass exige {motivo}")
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
    # Formula: vetores fechados no current valem 60, gates G0-G4 valem 40.
    expected = round(closed_current / len(VECTORS) * 60
                     + pass_gates / 5 * 40)
    if _is_int(off) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} pela formula, veio {off}")

    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")
    return errs


# ---- Scanner de texto de workflow -------------------------------------------
# Padroes sobre o codigo (linhas de comentario puro sao removidas antes:
# documentar o bypass nao pode reprovar, e comentario nao executa).
CODE_FORBIDDEN = (
    (re.compile(r"\|\|"), "operador '||' proibido (qualquer fallback mascara rc)"),
    (re.compile(r";\s*(echo|true|:|exit\s+0)\b"),
     "'; echo/true/exit 0' mascara rc do comando anterior"),
    (re.compile(r"^\s*true\s*$", re.M), "comando 'true' solto proibido"),
    (re.compile(r"\bset\s+\+e\b"), "'set +e' proibido"),
    (re.compile(r"\btrap\b"), "'trap' proibido (pode converter falha em exit 0)"),
    (re.compile(r"\bexit\s+0\b"), "'exit 0' proibido (sucesso tem que ser natural)"),
    (re.compile(r"^\s*!\s+\S", re.M), "negacao '! cmd' proibida"),
    (re.compile(r"\bcontinue-on-error\s*:"), "continue-on-error proibido (qualquer valor)"),
    (re.compile(r"^\s*-?\s*if\s*:", re.M),
     "'if:' proibido (skip/always fica verde sem rodar)"),
    (re.compile(r"cancel-in-progress:\s*true"), "cancel-in-progress proibido"),
    (re.compile(r"pull_request_target|workflow_run|issue_comment|"
                r"repository_dispatch"), "trigger perigoso proibido"),
    (re.compile(r"self-hosted"), "runner self-hosted proibido (risco de hardware)"),
    (re.compile(r"^\s*-?\s*shell\s*:", re.M), "shell customizado proibido"),
    (re.compile(r"^\s*(container|services)\s*:", re.M),
     "container/services proibidos (imagem sem pin)"),
    (re.compile(r"\bsecrets\s*\."), "uso de secrets proibido nesta lane"),
    (re.compile(r"github\.event"), "github.event proibido (injecao em run)"),
    (re.compile(r"\b(curl|wget|apt-get|apt\s+install|pip3?\s+install|sudo)\b"),
     "rede/privilegio sem pin proibido (curl/wget/apt/pip/sudo)"),
    (re.compile(r"\b(fastboot|mkfs|dd\s+if=)\b"),
     "comando de escrita/flash proibido"),
    (re.compile(r"-kernel\s+/dev/"), "qemu com -kernel /dev/* e smoke falso"),
    (re.compile(r"echo\s+.*\b[A-Z_]*_OK\b"), "echo *_OK incondicional proibido"),
    (re.compile(r"\bwhile\b.*\bdo\b"), "loop while proibido (use array+for auditavel)"),
)
USES_LINE_RE = re.compile(r"^\s*-?\s*uses:\s*(\S+)\s*$", re.M)
USES_OK_RE = re.compile(r"^actions/checkout@(v\d+|[0-9a-f]{40})$")
RUNS_ON_RE = re.compile(r"^\s*runs-on:\s*(\S+)\s*$", re.M)
RUNNER_OK_RE = re.compile(r"^ubuntu-\d\d\.\d\d$")


def _strip_comment_lines(text):
    return "\n".join(line for line in text.splitlines()
                     if not line.lstrip().startswith("#"))


def _yaml_lines(text):
    """Linhas YAML fora de bloco run: (script nao e chave YAML).

    Retorna (linhas, blocos_run) onde linhas = [(indent, chave, raw)]
    e blocos_run = [texto do script]. Run inline e erro do chamador.
    """
    linhas, blocos = [], []
    run_indent = None
    bloco = []
    for raw in text.splitlines():
        if not raw.strip():
            if run_indent is not None:
                bloco.append("")
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        if run_indent is not None and indent > run_indent:
            bloco.append(raw.strip())
            continue
        if run_indent is not None:
            blocos.append("\n".join(bloco))
            bloco, run_indent = [], None
        m = re.match(r"^\s*-?\s*([A-Za-z0-9_-]+):(.*)$", raw)
        if m:
            linhas.append((indent, m.group(1), raw))
            if m.group(1) == "run" and m.group(2).strip() in ("|", "|-", ">", ">-"):
                run_indent = indent
        else:
            linhas.append((indent, None, raw))
    if run_indent is not None:
        blocos.append("\n".join(bloco))
    return linhas, blocos


def validate_workflow_text(text):
    """Erros de um workflow YAML (texto): fail-closed ou reprova."""
    errs = []
    if not isinstance(text, str) or not text.strip():
        return ["workflow: texto nao-vazio obrigatorio"]
    if "\t" in text:
        errs.append("workflow: tab proibido (YAML ambiguo)")
    if "NAO-FLASHABLE" not in text:
        errs.append("workflow: marcador NAO-FLASHABLE obrigatorio")
    if IP_RE.search(text):
        errs.append("workflow: IP literal proibido")
    code = _strip_comment_lines(text)
    if re.search(r"(/home/|/Users/|\.env\b|password|passwd"
                 r"|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY)", code, re.I):
        errs.append("workflow: vazamento (home/segredo) proibido")
    for rx, msg in CODE_FORBIDDEN:
        if rx.search(code):
            errs.append(f"workflow: {msg}")
    # Background: '&' solto (fora de &&, >&N, &>) desacopla o rc.
    sem_amp = re.sub(r"&&|>&\d|&>", "", code)
    if re.search(r"(?<![\w$])&(?![\w])", sem_amp):
        errs.append("workflow: background '&' proibido (rc desacoplado)")

    linhas, blocos = _yaml_lines(code)
    # Chave duplicada no mesmo pai (indent+contexto): ultima venceria.
    pilha = []  # (indent, chave)
    vistos = set()
    for indent, chave, _raw in linhas:
        while pilha and pilha[-1][0] >= indent:
            pilha.pop()
        if chave is not None:
            caminho = tuple(k for _i, k in pilha) + (chave,)
            # Itens de lista (- uses:/- name:) repetem legitimamente:
            # so reprova duplicata fora de item de lista.
            if not _raw.lstrip().startswith("- "):
                if caminho in vistos:
                    errs.append(f"workflow: chave YAML duplicada "
                                f"{'.'.join(caminho)} (ultima venceria)")
                vistos.add(caminho)
            pilha.append((indent, chave))
        if re.search(r"<<\s*:|:\s*&[A-Za-z]|\s\*[A-Za-z]", _raw):
            errs.append("workflow: ancora/alias/merge-key proibido")
            break

    # Triggers: allowlist, inline ou bloco.
    trig = None
    m = re.search(r"^on:\s*\[([^\]]*)\]\s*$", code, re.M)
    if m:
        trig = [t.strip().strip("'\"") for t in m.group(1).split(",") if t.strip()]
    else:
        m = re.search(r"^on:\s*$\n((?:[ ]+.*\n?)+)", code, re.M)
        if m:
            trig = re.findall(r"^\s+-?\s*([a-z_]+):?\s*$", m.group(1), re.M)
    if not trig:
        errs.append("workflow: triggers 'on:' obrigatorios e parseaveis")
    elif not set(trig) <= TRIGGERS_OK or len(set(trig)) != len(trig):
        errs.append(f"workflow: triggers fora da allowlist {sorted(TRIGGERS_OK)}: {trig}")

    # Permissions: exatamente um bloco top-level contents: read, sem write.
    perms = [(i, raw) for i, k, raw in linhas if k == "permissions"]
    if len(perms) != 1 or perms[0][0] != 0 \
            or perms[0][1].strip() != "permissions:":
        errs.append("workflow: exatamente um 'permissions:' top-level em bloco "
                    "(inline/job-level proibido)")
    elif not re.search(r"^permissions:\s*$\n\s+contents:\s*read\s*$", code, re.M):
        errs.append("workflow: permissions deve ser contents: read")
    if re.search(r":\s*['\"]?write(-all)?['\"]?\s*$", code, re.M) \
            or "write-all" in code or "read-all" in code:
        errs.append("workflow: permissao write/read-all proibida")

    # Jobs: cada um com timeout 1..5 e runner ubuntu pinado.
    jobs_m = re.search(r"^jobs:\s*$", code, re.M)
    if not jobs_m:
        errs.append("workflow: bloco jobs: obrigatorio")
        job_blocks = []
    else:
        resto = code[jobs_m.end():]
        partes = re.split(r"^  ([a-z0-9_-]+):\s*$", resto, flags=re.M)
        job_blocks = [(partes[i], partes[i + 1])
                      for i in range(1, len(partes) - 1, 2)]
        if not job_blocks:
            errs.append("workflow: nenhum job parseavel sob jobs:")
    for nome, bloco in job_blocks:
        timeouts = re.findall(r"timeout-minutes:\s*(\S+)", bloco)
        if len(timeouts) != 1 or not timeouts[0].isdigit() \
                or not 1 <= int(timeouts[0]) <= 5:
            errs.append(f"workflow: job {nome} exige exatamente um "
                        "timeout-minutes int 1..5")
        runners = RUNS_ON_RE.findall(bloco)
        if len(runners) != 1 or not RUNNER_OK_RE.match(runners[0]):
            errs.append(f"workflow: job {nome} exige runs-on ubuntu-XX.YY "
                        "pinado (latest/self-hosted proibido)")
        if "run:" not in bloco and "uses:" not in bloco:
            errs.append(f"workflow: job {nome} sem step run/uses (vazio verde)")

    # uses: allowlist + persist-credentials false para cada checkout.
    uses = USES_LINE_RE.findall(code)
    for u in uses:
        if not USES_OK_RE.match(u):
            errs.append(f"workflow: uses fora da allowlist "
                        f"(so actions/checkout@vN|SHA40): {u}")
    if uses and code.count("persist-credentials: false") != len(uses):
        errs.append("workflow: cada checkout exige persist-credentials: false")

    # Run blocks: bloco (nao inline), set -euo pipefail na 1a linha util.
    run_keys = [raw for _i, k, raw in linhas if k == "run"]
    if len(run_keys) != len(blocos):
        errs.append("workflow: run inline proibido (use bloco 'run: |')")
    for bloco in blocos:
        uteis = [l for l in bloco.splitlines() if l.strip()]
        if not uteis or uteis[0] != "set -euo pipefail":
            errs.append("workflow: todo run: | comeca com 'set -euo pipefail'")
    script = "\n".join(blocos)
    if re.search(r"\bcase\b", script) and not re.search(
            r"\*\)\s*\n[^)]*exit\s+[1-9]", script):
        errs.append("workflow: case sem branch default '*) exit N' "
                    "(valor inesperado passaria verde)")
    # One guard per find: 2 loops (shell/dtc) sharing 1 guard
    # left the unguarded loop vacuous-green.
    finds = len(re.findall(r"\bfind\b", script))
    guards = len(re.findall(
        r"\$\{#\w+\[@\]\}\s*>\s*0|-gt\s+0|grep -q \.", script))
    if finds and guards < finds:
        errs.append("workflow: find sem guarda de nao-vazio "
                    "(check vacuo passa verde)")
    if "unittest" in script and "countTestCases" not in script:
        errs.append("workflow: unittest sem guarda countTestCases>0 "
                    "(zero testes passa verde)")
    if "qemu-system" in code:
        if not re.search(r"\btimeout\s+([1-9]\d?)\b", code) \
                or int(re.search(r"\btimeout\s+(\d+)", code).group(1)) > 60:
            errs.append("workflow: qemu exige timeout <=60s explicito")
        if "grep -q" not in code:
            errs.append("workflow: qemu exige assert de marcador (grep -q) "
                        "no log serial, nao echo OK")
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
        print("uso: check_ci3.py <manifesto.json|workflow.yml> [...]",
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
