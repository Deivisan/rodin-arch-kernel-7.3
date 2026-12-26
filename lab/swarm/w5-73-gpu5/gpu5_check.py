#!/usr/bin/env python3
"""Checker fail-closed da lane w5-73-gpu5 (seguranca GPU, rodin/MT6899, 7.3).

Desenho offline NAO-FLASHABLE: valida manifesto/fixtures sem executar
hardware. Eixo novo frente a w1 (identidade/driver/firmware), w2 (ciclo
de vida DVFS/thermal/runtime-PM/ABI), w3 (sequencia de bring-up) e w4
(stack userspace Mesa/API): aqui o foco e SEGURANCA, ISOLAMENTO E
CONFIANCA -- isolamento de address space, sandbox de shader nao
confiavel, verificacao de assinatura de firmware, politica de contexto
seguro, preempcao/prioridade de jobs, particionamento de cache contra
side-channel, gating de acesso de debug e auditoria de faults.
Qualquer duvida reprova: chaves exatas, tipos estritos (bool != int,
"false" != False), numeros (contagens, tamanhos, timeouts) so com
subsistema verificado + evidencia rc=0 com SHA-256, gates em ordem sem
pulo, G5 nunca passa, score recalculado e coerencia do plano de
seguranca (modelo de confianca, politica de debug e tenancy decididos
antes de verificar quem depende deles; combinacoes contraditorias como
open-debug com multi-tenant-isolated reprovam; isolamento verificado
exige G4 e todos os subsistemas). Stdlib apenas.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w5-73-gpu5"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
TOP_KEYS = {"lane", "kernel_target", "claimed_verdict", "flashable",
            "authorizes_flash", "executes_hardware", "forbidden_actions",
            "gpu", "security", "security_plan", "gates", "score"}
GPU_KEYS = {"device", "soc", "model", "kernel_driver_candidate",
            "driver_support_status"}
PLAN_KEYS = {"isolation_status", "trust_model", "debug_policy",
             "tenancy_policy", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SUB_KEYS = {"status", "evidence", "numeric_claims"}
CLAIM_KEYS = {"kind", "value", "unit"}
GATE_KEYS = {"id", "name", "status", "evidence"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

# subsistema -> (gate exigido, kinds numericos permitidos)
SUBSYSTEMS = {
    "address-space-isolation": ("G1", {"address-space-count": "count",
                                       "page-size-bytes": "bytes"}),
    "untrusted-shader-sandbox": ("G1", {"sandbox-context-count": "count",
                                        "instruction-limit-count": "count"}),
    "firmware-signature-verification": ("G2", {"signature-size-bytes": "bytes",
                                               "verify-timeout-ms": "ms"}),
    "secure-context-policy": ("G2", {"secure-context-count": "count"}),
    "job-preemption-priority": ("G3", {"priority-level-count": "count",
                                       "preemption-timeout-ms": "ms"}),
    "cache-partitioning-sidechannel": ("G3", {"cache-partition-count": "count",
                                              "partition-size-bytes": "bytes"}),
    "debug-access-gating": ("G4", {"debug-session-timeout-ms": "ms"}),
    "fault-audit-logging": ("G4", {"audit-record-size-bytes": "bytes",
                                   "audit-buffer-count": "count"}),
}
GATES = [("G0", "inventory-security"), ("G1", "address-sandbox-source"),
         ("G2", "firmware-trust-source"), ("G3", "runtime-isolation"),
         ("G4", "debug-audit-observability"),
         ("G5", "flash-authorization")]
SUB_STATUS = {"unknown", "unverified", "verified-offline", "unsupported"}
GATE_STATUS = {"pass-offline", "pending", "blocked"}
KERNEL_DRIVERS = {"panthor", "vendor-kbase", "undecided"}
TRUST_MODELS = {"undecided", "firmware-rooted", "kernel-rooted",
                "no-trust-claim"}
DEBUG_POLICIES = {"undecided", "disabled-by-default", "gated-authenticated",
                  "open-debug"}
TENANCY_POLICIES = {"undecided", "single-tenant-only",
                    "multi-tenant-isolated", "multi-tenant-shared"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/ho" r"me/|~/|BEGIN [A-Z ]*PRIVATE KEY|\.pyc\b|"
    r"(?i:\b(password|passwd|secret|api[_-]?key|access[_-]?token)\b\s*[:=]))")


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def exact_keys(obj, keys, where):
    check(isinstance(obj, dict), f"{where}: esperado objeto")
    check(set(obj) == keys,
          f"{where}: chaves {sorted(set(obj) ^ keys)} divergem do esquema")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def scan_strings(obj, where="$"):
    if isinstance(obj, str):
        check(not IP_RE.search(obj), f"{where}: IP literal proibido")
        check(not LEAK_RE.search(obj), f"{where}: vazamento proibido")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            scan_strings(k, where)
            scan_strings(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_strings(v, f"{where}[{i}]")


def check_evidence(ev, where, sha_required):
    check(isinstance(ev, list), f"{where}: evidence deve ser lista")
    for i, item in enumerate(ev):
        w = f"{where}.evidence[{i}]"
        exact_keys(item, EVIDENCE_KEYS, w)
        check(item["kind"] in EVIDENCE_KINDS, f"{w}: kind invalido")
        ref = item["ref"]
        check(isinstance(ref, str) and ref, f"{w}: ref invalida")
        check(not ref.startswith(("/", "~")) and ".." not in ref.split("/")
              and "\\" not in ref and ":" not in ref,
              f"{w}: ref deve ser caminho relativo sem ..")
        check(ref.endswith(REF_SUFFIXES), f"{w}: ref com sufixo nao aceito")
        check(is_int(item["rc"]) and item["rc"] == 0,
              f"{w}: rc de evidencia deve ser int 0")
        sha = item["sha256"]
        if sha_required:
            check(isinstance(sha, str) and SHA_RE.match(sha),
                  f"{w}: sha256 de 64 hex obrigatorio")
        else:
            check(sha is None or (isinstance(sha, str) and SHA_RE.match(sha)),
                  f"{w}: sha256 invalido")


def validate(m):
    exact_keys(m, TOP_KEYS, "$")
    scan_strings(m)
    check(m["lane"] == LANE, "lane errada")
    check(m["kernel_target"] == "7.3", "kernel_target deve ser 7.3")
    check(m["claimed_verdict"] == VERDICT, "veredito deve ser NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        check(m[k] is False, f"{k} deve ser false (bool, nao string/int)")
    check(m["forbidden_actions"] == FORBIDDEN,
          "forbidden_actions deve ser exatamente a lista de travas")

    gpu = m["gpu"]
    exact_keys(gpu, GPU_KEYS, "gpu")
    check(gpu["device"] == "rodin" and gpu["soc"] == "MT6899"
          and gpu["model"] == "Mali-G720", "identidade gpu divergente")
    check(gpu["kernel_driver_candidate"] in KERNEL_DRIVERS,
          "driver kernel candidato invalido")
    check(gpu["driver_support_status"] in SUB_STATUS,
          "driver_support_status invalido")

    plan = m["security_plan"]
    exact_keys(plan, PLAN_KEYS, "security_plan")
    check(plan["isolation_status"] in SUB_STATUS,
          "security_plan.isolation_status invalido")
    check(plan["trust_model"] in TRUST_MODELS,
          "security_plan.trust_model invalido")
    check(plan["debug_policy"] in DEBUG_POLICIES,
          "security_plan.debug_policy invalida")
    check(plan["tenancy_policy"] in TENANCY_POLICIES,
          "security_plan.tenancy_policy invalida")
    # combinacao contraditoria como desenho, mesmo sem verificacao:
    # debug aberto nao coexiste com promessa de isolamento multi-tenant.
    check(not (plan["debug_policy"] == "open-debug"
               and plan["tenancy_policy"] == "multi-tenant-isolated"),
          "open-debug com multi-tenant-isolated: combinacao contraditoria")

    gates = m["gates"]
    check(isinstance(gates, list) and len(gates) == len(GATES),
          "gates: esperados G0..G5")
    gate_status = {}
    for gate, (gid, gname) in zip(gates, GATES):
        exact_keys(gate, GATE_KEYS, f"gate {gid}")
        check(gate["id"] == gid and gate["name"] == gname,
              f"gate fora de ordem/nome: {gate.get('id')}")
        check(gate["status"] in GATE_STATUS, f"{gid}: status invalido")
        gate_status[gid] = gate["status"]
        check_evidence(gate["evidence"], gid, sha_required=(gid != "G0"))
        if gate["status"] == "pass-offline":
            check(len(gate["evidence"]) >= 1, f"{gid} pass sem evidencia")
    check(gate_status["G0"] == "pass-offline", "G0 deve ser pass-offline")
    check(gate_status["G5"] == "blocked", "G5 nunca passa nesta lane")
    seen_not_pass = False
    for gid, _ in GATES[:-1]:
        if gate_status[gid] != "pass-offline":
            seen_not_pass = True
        else:
            check(not seen_not_pass, f"{gid} pass pulando gate anterior")

    security = m["security"]
    check(isinstance(security, dict)
          and set(security) == set(SUBSYSTEMS),
          "security: subsistemas divergem do esquema")
    verified = 0
    for name, (gid, kinds) in SUBSYSTEMS.items():
        sub = security[name]
        exact_keys(sub, SUB_KEYS, name)
        check(sub["status"] in SUB_STATUS, f"{name}: status invalido")
        is_verified = sub["status"] == "verified-offline"
        check_evidence(sub["evidence"], name, sha_required=is_verified)
        if is_verified:
            verified += 1
            check(len(sub["evidence"]) >= 1,
                  f"{name} verificado sem evidencia")
            check(gate_status[gid] == "pass-offline",
                  f"{name} verificado sem {gid} pass-offline")
        claims = sub["numeric_claims"]
        check(isinstance(claims, list), f"{name}: numeric_claims deve ser lista")
        if not is_verified:
            check(claims == [],
                  f"{name}: numero afirmado sem verificacao")
        seen_kinds = set()
        for c in claims:
            exact_keys(c, CLAIM_KEYS, f"{name}.numeric_claims")
            check(c["kind"] in kinds,
                  f"{name}: kind numerico nao permitido aqui: {c['kind']}")
            check(c["unit"] == kinds[c["kind"]],
                  f"{name}: unidade errada para {c['kind']}")
            check(is_int(c["value"]) and c["value"] > 0,
                  f"{name}: valor deve ser int positivo (bool/float/negativo reprova)")
            check(c["kind"] not in seen_kinds,
                  f"{name}: kind numerico duplicado {c['kind']}")
            seen_kinds.add(c["kind"])
    for name, (gid, _) in SUBSYSTEMS.items():
        if gate_status[gid] == "pass-offline" and gid != "G0":
            check(security[name]["status"] == "verified-offline",
                  f"{gid} pass mas {name} nao verificado")
    if gpu["driver_support_status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "suporte de driver verificado sem G4 pass-offline")

    def is_ver(name):
        return security[name]["status"] == "verified-offline"

    isolation_verified = plan["isolation_status"] == "verified-offline"
    check_evidence(plan["evidence"], "security_plan",
                   sha_required=isolation_verified)
    # dependencias do plano: nao verifica quem depende de decisao aberta
    if is_ver("address-space-isolation"):
        check(plan["tenancy_policy"] in ("single-tenant-only",
                                         "multi-tenant-isolated"),
              "address-space verificado sem tenancy isolada decidida")
    if is_ver("untrusted-shader-sandbox"):
        check(is_ver("address-space-isolation"),
              "sandbox verificado sem address-space-isolation verificado")
    if is_ver("firmware-signature-verification"):
        check(plan["trust_model"] in ("firmware-rooted", "kernel-rooted"),
              "assinatura de firmware verificada sem trust_model enraizado")
    if is_ver("secure-context-policy"):
        check(plan["trust_model"] in ("firmware-rooted", "kernel-rooted"),
              "contexto seguro verificado sem trust_model enraizado")
        check(plan["debug_policy"] != "open-debug",
              "contexto seguro verificado com debug aberto")
    if is_ver("job-preemption-priority"):
        check(plan["tenancy_policy"] != "undecided",
              "preempcao verificada com tenancy undecided")
        check(is_ver("address-space-isolation"),
              "preempcao verificada sem address-space-isolation")
    if is_ver("cache-partitioning-sidechannel"):
        check(plan["tenancy_policy"] == "multi-tenant-isolated",
              "particionamento de cache verificado sem multi-tenant-isolated")
    if is_ver("debug-access-gating"):
        check(plan["debug_policy"] in ("disabled-by-default",
                                       "gated-authenticated"),
              "gating de debug verificado sem politica fechada/autenticada")
    if is_ver("fault-audit-logging"):
        check(is_ver("debug-access-gating"),
              "auditoria verificada sem debug-access-gating verificado")
    if plan["trust_model"] == "no-trust-claim":
        for name in ("firmware-signature-verification",
                     "secure-context-policy"):
            check(not is_ver(name)
                  and security[name]["numeric_claims"] == [],
                  f"no-trust-claim mas {name} afirma confianca")
    if plan["tenancy_policy"] in ("single-tenant-only",
                                  "multi-tenant-shared"):
        check(not is_ver("cache-partitioning-sidechannel")
              and security["cache-partitioning-sidechannel"]
              ["numeric_claims"] == [],
              "tenancy sem isolamento multi mas afirma particionamento")
    if plan["debug_policy"] == "open-debug":
        for name in ("secure-context-policy", "debug-access-gating"):
            check(not is_ver(name)
                  and security[name]["numeric_claims"] == [],
                  f"open-debug mas {name} afirma protecao")
    if isolation_verified:
        check(len(plan["evidence"]) >= 1, "isolamento verificado sem evidencia")
        check(gate_status["G4"] == "pass-offline",
              "isolamento verificado sem G4 pass-offline")
        check(verified == len(SUBSYSTEMS),
              "isolamento verificado sem todos os subsistemas verificados")
        check(plan["trust_model"] != "undecided"
              and plan["debug_policy"] != "undecided"
              and plan["tenancy_policy"] != "undecided",
              "isolamento verificado com trust/debug/tenancy em aberto")

    score = m["score"]
    exact_keys(score, SCORE_KEYS, "score")
    for k in SCORE_KEYS:
        check(is_int(score[k]) and 0 <= score[k] <= 100,
              f"score.{k} deve ser int 0..100 (bool/float reprova)")
    check(score["hw_percent"] == 0, "hw_percent forcado a 0 (sem prova HW)")
    gates_pass = sum(gate_status[g] == "pass-offline" for g, _ in GATES[:-1])
    expected = round(verified / len(SUBSYSTEMS) * 60 + gates_pass / 5 * 40)
    check(score["offline_percent"] == expected,
          f"offline_percent {score['offline_percent']} != recalculado {expected} "
          f"({verified}/{len(SUBSYSTEMS)} subsistemas, {gates_pass}/5 gates)")
    return verified, gates_pass, expected


def load(path):
    text = Path(path).read_text(encoding="utf-8")

    def no_dupes(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Fail(f"chave JSON duplicada: {k}")
            obj[k] = v
        return obj

    def no_const(c):
        raise Fail(f"constante JSON proibida: {c}")

    return json.loads(text, object_pairs_hook=no_dupes,
                      parse_constant=no_const)


def main(argv):
    if len(argv) < 2:
        print("uso: gpu5_check.py <manifest.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for path in argv[1:]:
        try:
            verified, gates_pass, pct = validate(load(path))
        except (Fail, ValueError, OSError, UnicodeDecodeError) as e:
            print(f"FAIL {path}: {e}")
            rc = 1
        else:
            print(f"PASS {path} NAO-FLASHABLE offline={pct}% hw=0% "
                  f"subsistemas={verified}/{len(SUBSYSTEMS)} gates={gates_pass}/5")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
