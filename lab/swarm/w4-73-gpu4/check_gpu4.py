#!/usr/bin/env python3
"""Checker fail-closed da lane w4-73-gpu4 (userspace GPU, rodin/MT6899, 7.3).

Desenho offline NAO-FLASHABLE: valida manifesto/fixtures sem executar
hardware. Complementa w1 (identidade/driver/firmware), w2 (DVFS/
thermal/runtime-PM/ABI kernel) e w3 (sequencia de bring-up): aqui o
foco e a STACK USERSPACE e sua validacao -- selecao do driver Mesa,
pipeline de shader, conformidade Vulkan e OpenGL/GLES, semantica de
fence/syncobj, compartilhamento dma-buf/GBM, orcamento de memoria e
captura de crash dump. Qualquer duvida reprova: chaves exatas, tipos
estritos (bool != int, "false" != False), numeros (extensoes,
features, timeout, alinhamento, orcamento, tamanho de dump) so com
subsistema verificado + evidencia rc=0 com SHA-256, gates em ordem
sem pulo, G5 nunca passa, score recalculado e coerencia do plano
userspace (API alvo, politica de conformidade e candidato Mesa
decididos antes de verificar quem depende deles; stack verificada
exige G4 e todos os subsistemas). Stdlib apenas.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w4-73-gpu4"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
TOP_KEYS = {"lane", "kernel_target", "claimed_verdict", "flashable",
            "authorizes_flash", "executes_hardware", "forbidden_actions",
            "gpu", "userspace", "userspace_plan", "gates", "score"}
GPU_KEYS = {"device", "soc", "model", "kernel_driver_candidate",
            "driver_support_status"}
PLAN_KEYS = {"stack_status", "api_target", "conformance_policy",
             "mesa_driver_candidate", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SUB_KEYS = {"status", "evidence", "numeric_claims"}
CLAIM_KEYS = {"kind", "value", "unit"}
GATE_KEYS = {"id", "name", "status", "evidence"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

# subsistema -> (gate exigido, kinds numericos permitidos)
SUBSYSTEMS = {
    "mesa-driver-selection": ("G1", {}),
    "shader-compiler-pipeline": ("G1", {"compile-time-ms": "ms",
                                        "shader-stage-count": "count"}),
    "vulkan-feature-conformance": ("G2", {"extension-count": "count",
                                          "feature-count": "count"}),
    "opengl-gles-conformance": ("G2", {"extension-count": "count",
                                       "feature-count": "count"}),
    "fence-syncobj-semantics": ("G3", {"timeout-ms": "ms"}),
    "dma-buf-gbm-sharing": ("G3", {"buffer-count": "count",
                                   "alignment-bytes": "bytes"}),
    "memory-allocation-budget": ("G4", {"budget-bytes": "bytes",
                                        "allocation-count": "count"}),
    "crash-dump-capture": ("G4", {"dump-size-bytes": "bytes",
                                  "timeout-ms": "ms"}),
}
GATES = [("G0", "inventory-userspace"), ("G1", "mesa-stack-source"),
         ("G2", "api-conformance-source"), ("G3", "sync-buffer-sharing"),
         ("G4", "memory-crash-observability"),
         ("G5", "flash-authorization")]
SUB_STATUS = {"unknown", "unverified", "verified-offline", "unsupported"}
GATE_STATUS = {"pass-offline", "pending", "blocked"}
KERNEL_DRIVERS = {"panthor", "vendor-kbase", "undecided"}
MESA_DRIVERS = {"undecided", "panvk", "panfrost", "panvk+panfrost",
                "vendor-blob"}
API_TARGETS = {"undecided", "vulkan", "opengl-gles", "vulkan+opengl-gles"}
CONFORMANCE = {"undecided", "cts-required", "smoke-only",
               "no-conformance-claim"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
LEAK_RE = re.compile(
    r"(/home/|~/|BEGIN [A-Z ]*PRIVATE KEY|\.pyc\b|"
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
    # coerencia kernel x userspace: blob vendor nao casa com panthor,
    # e panvk/panfrost nao casam com kbase (ABI e da lane w2; aqui so
    # se impede afirmar a combinacao contraditoria como desenho).
    plan_raw = m["userspace_plan"]
    exact_keys(plan_raw, PLAN_KEYS, "userspace_plan")
    mesa = plan_raw["mesa_driver_candidate"]
    check(mesa in MESA_DRIVERS, "mesa_driver_candidate invalido")
    if mesa in ("panvk", "panfrost", "panvk+panfrost"):
        check(gpu["kernel_driver_candidate"] != "vendor-kbase",
              "Mesa aberto com kernel vendor-kbase: combinacao contraditoria")
    if mesa == "vendor-blob":
        check(gpu["kernel_driver_candidate"] != "panthor",
              "vendor-blob com kernel panthor: combinacao contraditoria")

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

    userspace = m["userspace"]
    check(isinstance(userspace, dict)
          and set(userspace) == set(SUBSYSTEMS),
          "userspace: subsistemas divergem do esquema")
    verified = 0
    for name, (gid, kinds) in SUBSYSTEMS.items():
        sub = userspace[name]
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
            check(userspace[name]["status"] == "verified-offline",
                  f"{gid} pass mas {name} nao verificado")
    if gpu["driver_support_status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "suporte de driver verificado sem G4 pass-offline")

    plan = plan_raw
    check(plan["stack_status"] in SUB_STATUS,
          "userspace_plan.stack_status invalido")
    check(plan["api_target"] in API_TARGETS,
          "userspace_plan.api_target invalido")
    check(plan["conformance_policy"] in CONFORMANCE,
          "userspace_plan.conformance_policy invalida")
    stack_verified = plan["stack_status"] == "verified-offline"
    check_evidence(plan["evidence"], "userspace_plan",
                   sha_required=stack_verified)
    # dependencias do plano: nao verifica quem depende de decisao aberta
    if userspace["mesa-driver-selection"]["status"] == "verified-offline":
        check(mesa != "undecided",
              "mesa-driver-selection verificado com candidato undecided")
    if userspace["shader-compiler-pipeline"]["status"] == "verified-offline":
        check(userspace["mesa-driver-selection"]["status"]
              == "verified-offline",
              "shader verificado sem mesa-driver-selection verificado")
    if userspace["vulkan-feature-conformance"]["status"] == "verified-offline":
        check(plan["api_target"] in ("vulkan", "vulkan+opengl-gles"),
              "vulkan verificado sem api_target incluindo vulkan")
    if userspace["opengl-gles-conformance"]["status"] == "verified-offline":
        check(plan["api_target"] in ("opengl-gles", "vulkan+opengl-gles"),
              "opengl-gles verificado sem api_target incluindo opengl-gles")
    if plan["conformance_policy"] == "no-conformance-claim":
        for name in ("vulkan-feature-conformance",
                     "opengl-gles-conformance"):
            check(userspace[name]["status"] != "verified-offline"
                  and userspace[name]["numeric_claims"] == [],
                  f"no-conformance-claim mas {name} afirma conformidade")
    if plan["api_target"] == "vulkan":
        check(userspace["opengl-gles-conformance"]["numeric_claims"] == [],
              "api_target vulkan mas com numero opengl-gles afirmado")
    if plan["api_target"] == "opengl-gles":
        check(userspace["vulkan-feature-conformance"]["numeric_claims"] == [],
              "api_target opengl-gles mas com numero vulkan afirmado")
    if stack_verified:
        check(len(plan["evidence"]) >= 1, "stack verificada sem evidencia")
        check(gate_status["G4"] == "pass-offline",
              "stack verificada sem G4 pass-offline")
        check(verified == len(SUBSYSTEMS),
              "stack verificada sem todos os subsistemas verificados")
        check(plan["api_target"] != "undecided"
              and plan["conformance_policy"] != "undecided"
              and mesa != "undecided",
              "stack verificada com api/conformance/mesa em aberto")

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
        print("uso: check_gpu4.py <manifest.json> [...]", file=sys.stderr)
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
