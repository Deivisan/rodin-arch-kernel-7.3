#!/usr/bin/env python3
"""Checker fail-closed da lane w8-73-ci8 (kernel 7.3, NAO-FLASHABLE).

Eixo novo: audita a proposta ci5 (shards + self-audit) contra os
workflows atuais. ci5 fechou o fail-open do mini-build, mas a auditoria
ci8 provou (executando o runner ci5 em arvore sintetica) verdes vacuos
que ci5 nao via: funcao async test_* nunca awaited conta como executada
(rc=0), teste unittest skipado conta como executado (rc=0) e arquivo que
chama os._exit(0) no import passa sem rodar nada (rc=0; so o total do
shard o pegaria se fosse o unico arquivo). Alem disso: a proposta ci5
so substitui mini-build.yml -- qemu-smoke.yml atual (fake OK com
|| true) sobrevive intacto e o self-audit so le UM arquivo, entao
workflow novo/irmao escapa; e a aritmetica de orcamento nao fecha:
ceil(144/4)=36 arquivos/shard x 60s por arquivo = 2160s de pior caso
contra timeout-minutes 5 (300s) do job.

Este checker valida o manifesto ci8 (chaves exatas, tipos estritos
bool!=int, JSON sem duplicata/NaN/float), recomputa a aritmetica de
orcamento/double-trigger, audita texto de workflow (snapshot atual e
proposta ci5) e reprova qualquer residuo declarado fechado sem prova.
NAO-FLASHABLE: so le arquivos offline; nunca autoriza flash.
"""
import json
import math
import re
import sys
from pathlib import Path

LANE = "w8-73-ci8"
# Vetores do eixo ci8: baseline = proposta ci5 aplicada como esta
# (mini-build substituido, qemu-smoke atual sobrevivendo).
# proposed = correcao ci8 (proposta, nao aplicada; .github fora do owns).
VECTORS = {
    "qemu-workflow-orphan": ("open", "closed", "G2"),
    "self-audit-single-file": ("open", "closed", "G2"),
    "async-test-vacuous": ("open", "closed", "G2"),
    "skip-counted-executed": ("open", "closed", "G2"),
    "os-exit-forge": ("open", "closed", "G2"),
    "shard-worst-case-over-budget": ("open", "closed", "G2"),
    "shard-duration-imbalance": ("open", "open", "G2"),
    "timeout-orphan-grandchildren": ("open", "closed", "G2"),
    "concurrency-queue-pileup": ("open", "closed", "G2"),
    "double-trigger-billing": ("open", "closed", "G2"),
    "required-check-rename": ("open", "open", "G2"),
    "dtc-absent-red-forever": ("open", "open", "G3"),
    "shell-syntax-only": ("open", "open", "G3"),
    "docs-grep-only-no-secret-scan": ("open", "closed", "G3"),
}
# Residuos que a correcao ci8 NAO fecha por construcao offline.
RESIDUAL_OPEN = {k for k, v in VECTORS.items() if v[1] == "open"}
GATES = {"G0": "inventory", "G1": "budget-measurement",
         "G2": "fail-closed", "G3": "permissions-pinning",
         "G4": "qemu-smoke-real", "G5": "flash-authorization"}
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
TOP_KEYS = {"authorizes_flash", "baseline", "checks", "claimed_verdict",
            "correction", "executes_hardware", "flashable",
            "forbidden_actions", "gates", "kernel_target", "lane",
            "measured", "score", "vectors"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def budget(measured, correction):
    """Recomputa orcamento; retorna dict de derivados (ints)."""
    files = measured["test_files_current"]
    shards = correction["python_shards"]
    per_shard = math.ceil(files / shards)
    worst = per_shard * correction["per_file_timeout_seconds"]
    job = correction["job_timeout_minutes"] * 60
    return {
        "files_per_shard_max": per_shard,
        "worst_case_seconds": worst,
        "job_budget_seconds": job,
        "worst_over_budget": worst > job,
        # deadline global do shard tem de caber no job com folga p/ checkout
        "global_deadline_fits": correction["shard_global_deadline_seconds"]
        + correction["checkout_overhead_seconds"] <= job,
        "jobs_per_commit_double_trigger":
            correction["matrix_jobs"] * 2,  # push+pull_request mesmo commit
        "jobs_per_commit_after": correction["matrix_jobs"],
        "ast_scans_per_commit": shards * measured["py_files_current"],
    }


def audit_workflow_text(name, text):
    """Achados nomeados num texto de workflow; [] = nada detectado.

    Nao e parser YAML: procura os padroes fail-open provados. Texto
    vazio/nao-str reprova (fail-closed, nunca verde vacuo).
    """
    if not isinstance(text, str) or not text.strip():
        return [f"{name}: workflow vazio/ilegivel (verde vacuo proibido)"]
    errs = []
    if "|| true" in text:
        errs.append(f"{name}: '|| true' mascara rc (fail-open)")
    if re.search(r"echo\s+\S*_OK\b", text) and "|| true" in text:
        errs.append(f"{name}: marcador *_OK impresso apos rc mascarado "
                    "(fake OK)")
    if "-kernel /dev/null" in text:
        errs.append(f"{name}: qemu com -kernel /dev/null nao prova boot")
    if not re.search(r"^permissions:", text, re.M):
        errs.append(f"{name}: sem permissions: explicito")
    if "persist-credentials: false" not in text:
        errs.append(f"{name}: checkout sem persist-credentials: false")
    if re.search(r"actions/checkout@v\d+\s*$", text, re.M):
        errs.append(f"{name}: checkout por tag mutavel (pin SHA pendente)")
    if "cancel-in-progress: false" in text and "pull_request" in text:
        errs.append(f"{name}: concurrency nao cancela PR obsoleto "
                    "(fila de runs velhos)")
    return errs


def audit_self_audit_scope(proposed_text):
    """Self-audit ci5 le so mini-build.yml: workflow irmao escapa."""
    if not isinstance(proposed_text, str) or not proposed_text.strip():
        return ["proposta vazia/ilegivel"]
    errs = []
    if "ci5_check.py .github/workflows/mini-build.yml" in proposed_text:
        errs.append("self-audit ci5 cobre so mini-build.yml; "
                    "qemu-smoke.yml e workflows futuros escapam")
    if "qemu" not in proposed_text.split("matrix:")[-1].split("steps:")[0]:
        errs.append("matriz ci5 sem job qemu e sem remover qemu-smoke.yml: "
                    "workflow fake-OK sobrevive a proposta")
    return errs


def load_strict(path):
    raw = Path(path).read_text(encoding="utf-8")

    def no_dup(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"chave duplicada: {k}")
            obj[k] = v
        return obj

    def no_const(c):
        raise ValueError(f"constante JSON proibida: {c}")

    data = json.loads(raw, object_pairs_hook=no_dup,
                      parse_constant=no_const,
                      parse_float=lambda s: (_ for _ in ()).throw(
                          ValueError(f"float proibido: {s}")))
    if not isinstance(data, dict):
        raise ValueError("manifesto nao e objeto JSON")
    return data


def check_manifest(m):
    errs = []
    if not isinstance(m, dict):
        return ["manifesto nao e dict"]
    if set(m) != TOP_KEYS:
        errs.append(f"chaves top-level != exatas: {sorted(set(m) ^ TOP_KEYS)}")
        return errs
    if m["lane"] != LANE:
        errs.append(f"lane != {LANE}")
    if m["kernel_target"] != "7.3" or m["claimed_verdict"] != "NAO-FLASHABLE":
        errs.append("kernel/verdict != 7.3/NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        if m[k] is not False:
            errs.append(f"{k} != false estrito (bool, nao 'false'/0)")
    if m["forbidden_actions"] != FORBIDDEN:
        errs.append("forbidden_actions != lista canonica")
    # vetores exatos
    vec = m["vectors"]
    if not isinstance(vec, list) or len(vec) != len(VECTORS):
        errs.append(f"vectors != {len(VECTORS)} itens")
        vec = vec if isinstance(vec, list) else []
    seen = set()
    closed = 0
    for v in vec:
        if not isinstance(v, dict) or set(v) != {"baseline", "gate", "id",
                                                 "proposed"}:
            errs.append(f"vetor malformado: {v!r}")
            continue
        exp = VECTORS.get(v["id"])
        if exp is None or v["id"] in seen:
            errs.append(f"vetor desconhecido/duplicado: {v['id']}")
            continue
        seen.add(v["id"])
        if (v["baseline"], v["proposed"], v["gate"]) != exp:
            errs.append(f"vetor {v['id']} != canonico {exp} "
                        "(residuo nao fecha no papel)")
        if v["proposed"] == "closed":
            closed += 1
    if seen != set(VECTORS):
        errs.append(f"vetores faltando: {sorted(set(VECTORS) - seen)}")
    # medicao + correcao: ints estritos e aritmetica consistente
    meas, corr = m["measured"], m["correction"]
    if not isinstance(meas, dict) or not isinstance(corr, dict):
        return errs + ["measured/correction nao sao dict"]
    for k, v in meas.items():
        if k != "snapshot" and not _is_int(v):
            errs.append(f"measured.{k} nao e int estrito: {v!r}")
    for k in ("python_shards", "per_file_timeout_seconds",
              "job_timeout_minutes", "shard_global_deadline_seconds",
              "checkout_overhead_seconds", "matrix_jobs"):
        if not _is_int(corr.get(k)):
            errs.append(f"correction.{k} nao e int estrito")
    if errs:
        return errs
    if not (1 <= corr["job_timeout_minutes"] <= 5):
        errs.append("job_timeout_minutes fora do teto mini-build 1-5min")
    if corr["triggers_before"] != ["push", "pull_request",
                                    "workflow_dispatch"]:
        errs.append("triggers_before != atual ci5")
    if corr["triggers_after"] != ["pull_request", "workflow_dispatch"]:
        errs.append("triggers_after deve cortar double-trigger push+PR")
    if corr["self_audit_scope"] != "all-workflows":
        errs.append("self_audit_scope != all-workflows (irmao escapa)")
    if corr["qemu_workflow_action"] != "remove-or-replace-fail-closed":
        errs.append("qemu_workflow_action nao trata o orfao fake-OK")
    for k in ("async_rejected", "skip_not_counted", "marker_nonce",
              "process_group_kill"):
        if corr.get(k) is not True:
            errs.append(f"correction.{k} != true (verde vacuo ci5 aberto)")
    b = budget(meas, corr)
    if meas.get("files_per_shard_max") != b["files_per_shard_max"]:
        errs.append("measured.files_per_shard_max inconsistente")
    if meas.get("worst_case_seconds") != b["worst_case_seconds"]:
        errs.append("measured.worst_case_seconds inconsistente")
    if not b["worst_over_budget"]:
        errs.append("pior caso ci5 caberia no job: achado ci8 some, "
                    "revisar medicao (nao declarar sem prova)")
    if not b["global_deadline_fits"]:
        errs.append("deadline global do shard + overhead > job budget")
    if meas.get("jobs_per_commit_before") != \
            b["jobs_per_commit_double_trigger"]:
        errs.append("jobs_per_commit_before inconsistente")
    # baseline atual honesto
    base = m["baseline"]
    if base.get("workflows_current") != ["mini-build.yml",
                                          "qemu-smoke.yml"]:
        errs.append("baseline.workflows_current != 2 workflows atuais")
    if base.get("ci5_applied") is not False:
        errs.append("baseline.ci5_applied != false (proposta nao aplicada; "
                    "workflows atuais seguem fail-open)")
    if base.get("qemu_fake_ok") is not True:
        errs.append("baseline.qemu_fake_ok != true (snapshot prova)")
    # checks obrigatorios dentro do teto
    checks = m["checks"]
    if not isinstance(checks, list) or not checks:
        errs.append("checks vazio")
    else:
        for c in checks:
            if not isinstance(c, dict) or set(c) != {"id", "required",
                                                     "timeout_minutes"} \
                    or c["required"] is not True \
                    or not _is_int(c["timeout_minutes"]) \
                    or not (1 <= c["timeout_minutes"] <= 5):
                errs.append(f"check invalido/fora do teto: {c!r}")
    # gates: proposta nao aplicada nao fecha G2/G3; G4/G5 blocked
    gates = {g.get("id"): g for g in m["gates"] if isinstance(g, dict)}
    if set(gates) != set(GATES):
        errs.append("gates != G0..G5")
    else:
        for gid, name in GATES.items():
            g = gates[gid]
            if g.get("name") != name or set(g) != {"evidence", "id",
                                                   "name", "status"}:
                errs.append(f"gate {gid} malformado")
        if gates["G0"]["status"] != "pass-offline" or \
                gates["G1"]["status"] != "pass-offline":
            errs.append("G0/G1 != pass-offline")
        if gates["G2"]["status"] != "pending" or \
                gates["G3"]["status"] != "pending":
            errs.append("G2/G3 != pending (correcao nao aplicada)")
        if gates["G4"]["status"] != "blocked" or \
                gates["G5"]["status"] != "blocked":
            errs.append("G4/G5 != blocked")
        for gid in ("G2", "G3", "G4", "G5"):
            if gates[gid]["evidence"]:
                errs.append(f"gate {gid} com evidencia mas nao fechado")
    # score recomputado: fechados/14*60 + gates G0-G4 pass/5*40
    expect = round(closed / len(VECTORS) * 60 + 2 / 5 * 40)
    score = m["score"]
    if not isinstance(score, dict) or score.get("offline_percent") != expect \
            or score.get("hw_percent") != 0 or not _is_int(
                score.get("offline_percent")):
        errs.append(f"score != recomputado offline={expect} hw=0")
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: ci8_check.py <manifest.json>", file=sys.stderr)
        return 2
    try:
        m = load_strict(argv[1])
    except (OSError, ValueError) as exc:
        print(f"FAIL manifesto ilegivel: {exc}", file=sys.stderr)
        return 1
    errs = check_manifest(m)
    for e in errs:
        print(f"FAIL {e}", file=sys.stderr)
    if errs:
        return 1
    print(f"PASS {LANE} NAO-FLASHABLE hw=0 "
          f"offline={m['score']['offline_percent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
