#!/usr/bin/env python3
"""ci13 checker fail-closed (NAO-FLASHABLE, HW=0, authorizes_flash=false).

Proposta executavel a partir da auditoria ci8, NAO aplicada: .github
intocado nesta lane. Tres modos:
  ci13_check.py <manifest.json> <workflows_dir>  manifesto + self-audit
      de TODOS os workflows (conjunto exato, template exato, scan generico)
  ci13_check.py --scan-docs <dir>                segredo/IP/home/.pyc
  ci13_check.py --shell-exec-bit <root>          .sh com shebang executavel
Qualquer duvida reprova (rc!=0). Stdlib apenas.
"""
import json
import math
import os
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
JOBS = ["python-0", "python-1", "python-2", "python-3", "shell", "dtc", "docs"]
# id -> (estado obrigatorio na proposta, gate). Residuo "open" declarado
# "closed" reprova; vetor fechavel declarado "open" tambem reprova.
VECTORS = {
    "orphan-qemu-workflow": ("closed", "G2"),
    "self-audit-single-file": ("closed", "G2"),
    "async-test-vacuum": ("closed", "G2"),
    "skip-counted-executed": ("closed", "G2"),
    "os-exit-marker-forge": ("closed", "G2"),
    "shard-budget-overflow": ("closed", "G1"),
    "process-group-kill": ("closed", "G2"),
    "double-trigger": ("closed", "G1"),
    "pr-queue-cancel": ("closed", "G1"),
    "docs-secret-ip-scan": ("closed", "G3"),
    "shell-exec-bit": ("closed", "G2"),
    "shard-imbalance": ("open", "G1"),
    "required-check-rename": ("open", "G2"),
    "dtc-presence-unproven": ("open", "G3"),
    "shellcheck-absent": ("open", "G2"),
    "unpinned-action": ("open", "G3"),
    "qemu-absent-no-marker": ("open", "G4"),
    "checker-comodification": ("open", "G3"),
}
GATES = {"G0": "pass-offline", "G1": "pass-offline", "G2": "pending",
         "G3": "pending", "G4": "blocked", "G5": "blocked"}
WORKFLOWS = ["mini-build.yml", "qemu-smoke.yml"]


class Fail(Exception):
    pass


def _no_dup(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise Fail(f"chave JSON duplicada: {k}")
        obj[k] = v
    return obj


def _reject_const(name):
    raise Fail(f"constante JSON proibida: {name}")


def load_manifest(path):
    text = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(text, object_pairs_hook=_no_dup,
                          parse_constant=_reject_const)
    except Fail:
        raise
    except Exception as exc:
        raise Fail(f"JSON invalido: {exc}")
    _no_floats(data)
    return data


def _no_floats(node):
    if isinstance(node, float):
        raise Fail("float proibido no manifesto")
    if isinstance(node, dict):
        for v in node.values():
            _no_floats(v)
    elif isinstance(node, list):
        for v in node:
            _no_floats(v)


def _exact_keys(obj, keys, where):
    if not isinstance(obj, dict) or set(obj) != set(keys):
        raise Fail(f"{where}: chaves exatas esperadas {sorted(keys)}")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def check_manifest(m):
    _exact_keys(m, ["lane", "marker", "flashable", "authorizes_flash", "hw",
                    "applied", "timeout_minutes", "jobs", "budget", "vectors",
                    "gates", "score"], "manifesto")
    if m["lane"] != "w13-73-ci13":
        raise Fail("lane != w13-73-ci13")
    if m["marker"] != "NAO-FLASHABLE":
        raise Fail("marker != NAO-FLASHABLE")
    for key in ("flashable", "authorizes_flash", "applied"):
        if m[key] is not False:  # "false"/0/None nao servem
            raise Fail(f"{key} deve ser false literal (proposta nao aplicada)")
    if not _is_int(m["hw"]) or m["hw"] != 0:
        raise Fail("hw deve ser int 0")
    if not _is_int(m["timeout_minutes"]) or not 1 <= m["timeout_minutes"] <= 5:
        raise Fail("timeout_minutes fora de 1..5 (mini-build 1-5min)")
    if m["jobs"] != JOBS:
        raise Fail(f"jobs deve ser exatamente {JOBS}")
    b = m["budget"]
    _exact_keys(b, ["test_files_measured", "nshards", "per_file_timeout_s",
                    "shard_deadline_s", "overhead_s", "job_timeout_s"], "budget")
    for k, v in b.items():
        if not _is_int(v) or v <= 0:
            raise Fail(f"budget.{k} deve ser int > 0")
    if b["job_timeout_s"] != m["timeout_minutes"] * 60:
        raise Fail("job_timeout_s != timeout_minutes*60")
    if b["shard_deadline_s"] + b["overhead_s"] > b["job_timeout_s"]:
        raise Fail("deadline do shard + overhead estoura o timeout do job")
    if b["per_file_timeout_s"] > b["shard_deadline_s"]:
        raise Fail("timeout por arquivo maior que o deadline do shard")
    per_shard = math.ceil(b["test_files_measured"] / b["nshards"])
    worst = per_shard * b["per_file_timeout_s"]
    if b["shard_deadline_s"] >= worst:
        raise Fail("deadline nao limita o pior caso: orcamento nao fecha")
    if b["nshards"] != 4:
        raise Fail("nshards != 4 (matriz python-0..3)")
    if not isinstance(m["vectors"], list) or len(m["vectors"]) != len(VECTORS):
        raise Fail("vectors: quantidade exata esperada")
    seen = set()
    closed = 0
    for vec in m["vectors"]:
        _exact_keys(vec, ["id", "proposal", "gate"], "vector")
        vid = vec["id"]
        if vid not in VECTORS or vid in seen:
            raise Fail(f"vetor desconhecido/duplicado: {vid}")
        seen.add(vid)
        want_state, want_gate = VECTORS[vid]
        if vec["proposal"] != want_state:
            raise Fail(f"vetor {vid}: proposal deve ser {want_state} "
                       "(residuo nao fecha no papel)")
        if vec["gate"] != want_gate:
            raise Fail(f"vetor {vid}: gate deve ser {want_gate}")
        closed += want_state == "closed"
    if m["gates"] != GATES:
        raise Fail(f"gates devem ser exatamente {GATES} "
                   "(proposta nao aplicada nao fecha G2/G3; G4/G5 blocked)")
    passed = sum(1 for g in ("G0", "G1", "G2", "G3", "G4")
                 if GATES[g] == "pass-offline")
    score = closed * 60 // len(VECTORS) + passed * 40 // 5
    if not _is_int(m["score"]) or m["score"] != score:
        raise Fail(f"score recomputado = {score}, manifesto diz {m['score']!r}")
    return score


# --- scan generico de workflow (independente do template) -----------------
DANGEROUS = [
    (r"\|\|\s*(true|:|exit\s+0)", "mascaramento || true"),
    (r"continue-on-error", "continue-on-error"),
    (r"pull_request_target|workflow_run|workflow_call", "trigger perigoso"),
    (r"secrets\.", "secrets em workflow"),
    (r":\s*write(-all)?\b", "permissao write"),
    (r"self-hosted|ubuntu-latest", "runner flutuante/self-hosted"),
    (r"\bsudo\b|\bcurl\b|apt-get|pip\s+install", "rede/privilegio sem pin"),
    (r"git\s+push|fastboot|sp[_-]?flash|adb\s+reboot", "escrita/flash"),
    (r"-kernel\s+/dev/null|QEMU_SMOKE_OK", "qemu fake-OK"),
    (r"(?m)^\s*exit\s+0\s*$", "exit 0 precoce"),
    (r"\bset\s+\+e\b|set\s+\+o\s+(errexit|pipefail)", "errexit desligado"),
    (r"shell:\s*(?!bash\b)\S", "shell customizado"),
    (r"uses:\s*(?!actions/checkout@)\S", "uses fora da allowlist"),
    (r"^\s*push:", "trigger push (double-trigger)"),
]


def code_lines(text):
    out = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#"):
            out.append(line.rstrip())
    return out


def check_workflows(wf_dir):
    wf = Path(wf_dir)
    if not wf.is_dir():
        raise Fail(f"diretorio de workflows ausente: {wf_dir}")
    present = sorted(p.name for p in wf.iterdir()
                     if p.suffix in (".yml", ".yaml"))
    if present != sorted(WORKFLOWS):
        raise Fail(f"conjunto de workflows deve ser exatamente {WORKFLOWS}, "
                   f"achei {present} (orfao/novo escapa do self-audit)")
    for name in WORKFLOWS:
        text = (wf / name).read_text(encoding="utf-8")
        if "NAO-FLASHABLE" not in text:
            raise Fail(f"{name}: sem marcador NAO-FLASHABLE")
        for pattern, why in DANGEROUS:
            if re.search(pattern, text, re.M):
                raise Fail(f"{name}: {why} ({pattern})")
        timeouts = [int(t) for t in re.findall(r"timeout-minutes:\s*(\d+)", text)]
        if not timeouts or any(not 1 <= t <= 5 for t in timeouts):
            raise Fail(f"{name}: timeout-minutes ausente ou fora de 1..5")
        if text.count("contents: read") != 1 or "permissions:" not in text:
            raise Fail(f"{name}: permissions contents:read unico obrigatorio")
        template = (HERE / "proposed" / name).read_text(encoding="utf-8")
        if code_lines(text) != code_lines(template):
            raise Fail(f"{name}: difere do template canonico ci13 "
                       "(drift reprova; mudanca legitima atualiza template+testes)")
    mini = (wf / "mini-build.yml").read_text(encoding="utf-8")
    if "persist-credentials: false" not in mini:
        raise Fail("mini-build: persist-credentials: false ausente")
    if ".github/workflows" not in mini:
        raise Fail("mini-build: self-audit nao cobre todos os workflows")


# --- scan de docs / exec-bit ----------------------------------------------
LEAKS = [
    (r"\b(?:100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])|192\.168|10\.\d+|"
     r"172\.(?:1[6-9]|2\d|3[01]))\.\d+\.\d+\b", "IP privado literal"),
    (r"/" + r"home/[^/\s]+/", "caminho home literal"),
    (r"(?i)\b(api[_-]?key|access[_-]?token|password|passwd|secret)"
     r"\s*[:=]\s*\S+", "atribuicao de segredo"),
    (r"BEGIN [A-Z ]*PRIVATE KEY", "chave privada"),
]


def scan_docs(root):
    base = Path(root)
    if not base.is_dir():
        raise Fail(f"docs ausente: {root}")
    count = 0
    for path in sorted(base.rglob("*")):
        if path.is_dir():
            continue
        if path.suffix == ".pyc" or "__pycache__" in path.parts:
            raise Fail(f"bytecode em docs: {path}")
        try:
            text = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        count += 1
        for pattern, why in LEAKS:
            if re.search(pattern, text):
                raise Fail(f"{path}: {why}")
    if count == 0:
        raise Fail("docs vazio: check vacuo reprova")
    return count


def shell_exec_bit(root):
    base = Path(root)
    scripts = [p for p in sorted(base.rglob("*.sh"))
               if ".git" not in p.parts]
    if not scripts:
        raise Fail("nenhum .sh: check vacuo reprova")
    for path in scripts:
        first = path.read_bytes()[:2]
        if first == b"#!" and not os.access(path, os.X_OK):
            raise Fail(f"{path}: shebang sem exec-bit")
    return len(scripts)


def main(argv):
    try:
        if len(argv) == 3 and argv[1] == "--scan-docs":
            print(f"ci13 scan-docs OK arquivos={scan_docs(argv[2])} "
                  "NAO-FLASHABLE HW=0")
        elif len(argv) == 3 and argv[1] == "--shell-exec-bit":
            print(f"ci13 shell-exec-bit OK scripts={shell_exec_bit(argv[2])} "
                  "NAO-FLASHABLE HW=0")
        elif len(argv) == 3:
            score = check_manifest(load_manifest(argv[1]))
            check_workflows(argv[2])
            print(f"ci13 OK score={score} workflows={len(WORKFLOWS)} "
                  "NAO-FLASHABLE HW=0 authorizes_flash=false applied=false")
        else:
            raise Fail("uso: ci13_check.py <manifest> <workflows_dir> | "
                       "--scan-docs <dir> | --shell-exec-bit <root>")
    except Fail as exc:
        print(f"ci13 FAIL: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
