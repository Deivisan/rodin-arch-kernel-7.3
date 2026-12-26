#!/usr/bin/env python3
"""Checker fail-closed da lane w1-73-ci (mini-builds CI, rodin/MT6899, 7.3).

Valida (offline, stdlib) um manifesto JSON que descreve o CI atual e um
texto de workflow proposto. Nao executa CI, nao autoriza flash e nao
prova suporte: campo desconhecido, tipo errado (bool como int, "false"
como string, float), mascaramento de falha (``|| true`` /
continue-on-error) declarado como fail-closed, gate afirmado sem a
condicao correspondente ou score fora da formula reprovam. Veredito
unico aceito: NAO-FLASHABLE, com G5 sempre bloqueado.

Achado que motiva a lane: os workflows atuais mascaram rc!=0 com
``|| true`` em python/dtc/qemu (fail-open); o manifesto canonico declara
isso honestamente e por isso G2/G4 nao passam. A correcao proposta vive
em proposed-mini-build.yml (fora de .github/, que nao e owns desta lane).

Uso: check_ci.py <manifesto.json|workflow.yml> [...] -> 0 se todos passam.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w1-73-ci"
KERNEL = "7.3"
VERDICT = "NAO-FLASHABLE"

TOP_KEYS = {
    "lane", "kernel_target", "claimed_verdict", "flashable",
    "authorizes_flash", "executes_hardware", "workflows", "jobs",
    "permissions_status", "actions", "qemu", "gates", "score",
    "forbidden_actions",
}
WORKFLOW_KEYS = {"name", "path", "triggers"}
JOB_KEYS = {"id", "workflow", "timeout_minutes", "fail_closed",
            "masking", "command_kind", "requires_network"}
ACTION_KEYS = {"uses", "pinned"}
QEMU_KEYS = {"kernel", "timeout_seconds", "machine"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "sha256", "rc"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

# Ordem fixa: matriz mini-build (python/shell/dtc/docs) + qemu-smoke.
JOB_ORDER = ("python", "shell", "dtc", "docs", "qemu")
JOB_WORKFLOW = {"python": "mini-build", "shell": "mini-build",
                "dtc": "mini-build", "docs": "mini-build",
                "qemu": "qemu-smoke"}
JOB_COMMAND = {"python": "py-compile-unittest", "shell": "bash-n",
               "dtc": "dtc-compile", "docs": "grep-nao-flashable",
               "qemu": "qemu-virt-smoke"}
# Teto por job: mini-build 1-5min; qemu smoke <=3min (metodologia 7.3).
JOB_TIMEOUT_MAX = {"python": 5, "shell": 5, "dtc": 5, "docs": 5, "qemu": 3}
WORKFLOWS = ("mini-build", "qemu-smoke")
TRIGGERS_OK = {"push", "pull_request", "workflow_dispatch"}
MASKING = {"none", "or-true", "continue-on-error"}
PERMISSIONS_STATUS = {"absent-default", "explicit-read-only"}
QEMU_KERNELS = {"none-dev-null", "artifact-image", "built-image"}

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
    """Float em qualquer lugar, IP literal e vazamento sao FAIL."""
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
    """Retorna True se ha >=1 evidencia forte (rc=0, hash quando exigido)."""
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
    """Retorna lista de erros; vazia = PASS (descricao honesta, NAO-FLASHABLE)."""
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
        errs.append(f"claimed_verdict: unico aceito {VERDICT!r} (BLOCKED/NAO-FLASHABLE)")
    for flag in ("flashable", "authorizes_flash", "executes_hardware"):
        if m.get(flag) is not False:
            errs.append(f"{flag}: deve ser false (bool, nao string/int)")

    # ---- Workflows -------------------------------------------------------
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
                        "(pull_request_target proibido)")

    # ---- Jobs (matriz) ----------------------------------------------------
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

    # ---- Permissoes / actions ---------------------------------------------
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

    # ---- QEMU ---------------------------------------------------------------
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

    # ---- Gates G0-G5 ----------------------------------------------------------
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
        errs.append("G5: flash-authorization sempre blocked nesta lane (NAO-RODADO/BLOCKED)")
    for i in range(1, 5):
        if gate_status.get(f"G{i}") == "pass-offline":
            for j in range(i):
                if gate_status.get(f"G{j}") != "pass-offline":
                    errs.append(f"G{i}: pass sem G{j} pass (gate pulado)")

    # Cruzamento afirmacao <-> condicao (nos dois sentidos).
    all_fc = len(job_by_id) == len(JOB_ORDER) and fail_closed_jobs == len(JOB_ORDER)
    if gate_status.get("G2") == "pass-offline" and not all_fc:
        errs.append("G2 pass exige todos os jobs fail_closed (sem || true)")
    if all_fc and gate_status.get("G2") not in (None, "pass-offline") \
            and gate_status.get("G1") == "pass-offline":
        errs.append("todos fail_closed exige G2 pass-offline (nao esconder)")
    g3_cond = perm == "explicit-read-only" and all_pinned
    if gate_status.get("G3") == "pass-offline" and not g3_cond:
        errs.append("G3 pass exige permissions explicit-read-only + actions pinned")
    if g3_cond and gate_status.get("G2") == "pass-offline" \
            and gate_status.get("G3") not in (None, "pass-offline"):
        errs.append("permissions+pinning ok exige G3 pass-offline (nao esconder)")
    qemu_job = job_by_id.get("qemu", {})
    g4_cond = qemu.get("kernel") != "none-dev-null" \
        and qemu_job.get("fail_closed") is True
    if gate_status.get("G4") == "pass-offline" and not g4_cond:
        errs.append("G4 pass exige kernel real (nao /dev/null) + qemu fail_closed")
    if g4_cond and gate_status.get("G3") == "pass-offline" \
            and gate_status.get("G4") not in (None, "pass-offline"):
        errs.append("qemu real fail_closed exige G4 pass-offline (nao esconder)")

    # ---- Score / travas -------------------------------------------------------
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
    # Formula documentada: jobs fail-closed valem 60, gates G0-G4 valem 40.
    expected = round(fail_closed_jobs / len(JOB_ORDER) * 60
                     + pass_gates / 5 * 40)
    if _is_int(off) and off != expected:
        errs.append(f"score.offline_percent: esperado {expected} pela formula, veio {off}")

    forb = m.get("forbidden_actions")
    if not isinstance(forb, list) or set(forb) != FORBIDDEN \
            or len(forb) != len(FORBIDDEN):
        errs.append(f"forbidden_actions: conjunto exato {sorted(FORBIDDEN)}")

    return errs


# ---- Scanner de texto de workflow (proposto) -------------------------------
WORKFLOW_FORBIDDEN = (
    (re.compile(r"\|\|\s*true\b"), "mascaramento '|| true' proibido (fail-open)"),
    (re.compile(r"continue-on-error:\s*true"), "continue-on-error proibido"),
    (re.compile(r"pull_request_target"), "pull_request_target proibido"),
    (re.compile(r"permissions:\s*write-all"), "permissions write-all proibido"),
    (re.compile(r"^\s*[a-z-]+:\s*write\s*$", re.M), "permissao write proibida"),
    (re.compile(r"\b(fastboot|flash|reboot|mkfs|dd\s+if=)\b"),
     "comando de flash/reboot/escrita proibido"),
    (re.compile(r"-kernel\s+/dev/null"), "qemu com -kernel /dev/null e smoke falso"),
)


def validate_workflow_text(text):
    """Erros de um workflow YAML (texto): fail-closed ou reprova."""
    errs = []
    if not isinstance(text, str) or not text.strip():
        return ["workflow: texto nao-vazio obrigatorio"]
    if IP_RE.search(text):
        errs.append("workflow: IP literal proibido")
    # Sem o termo .pyc aqui: workflow legitimo precisa poder *procurar*
    # bytecode versionado (grep anti-.pyc) sem se auto-reprovar.
    if re.search(r"(/home/|/Users/|\.env\b|secret|password|passwd"
                 r"|api[_-]?key|BEGIN [A-Z ]*PRIVATE KEY)", text, re.I):
        errs.append("workflow: vazamento (home/segredo) proibido")
    for rx, msg in WORKFLOW_FORBIDDEN:
        if rx.search(text):
            errs.append(f"workflow: {msg}")
    timeouts = re.findall(r"timeout-minutes:\s*(\S+)", text)
    if not timeouts:
        errs.append("workflow: timeout-minutes obrigatorio em todo job")
    for t in timeouts:
        if not t.isdigit() or not 1 <= int(t) <= 5:
            errs.append(f"workflow: timeout-minutes {t!r} fora de 1..5")
    if not re.search(r"^permissions:\s*$", text, re.M) \
            or not re.search(r"^\s+contents:\s*read\s*$", text, re.M):
        errs.append("workflow: permissions explicito contents: read obrigatorio")
    if "NAO-FLASHABLE" not in text:
        errs.append("workflow: marcador NAO-FLASHABLE obrigatorio")
    # Action por tag nao reprova o texto, mas tambem nao e pin: quem
    # declara pin e o manifesto (pinned=false p/ tag), e G3 so passa
    # com SHA de 40 hex de fonte primaria. Nao inventar SHA aqui.
    return errs


def _load_strict(text):
    """JSON estrito: chave duplicada e NaN/Infinity sao FAIL."""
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
        print("uso: check_ci.py <manifesto.json|workflow.yml> [...]",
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
