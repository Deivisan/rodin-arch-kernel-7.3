#!/usr/bin/env python3
"""Checker fail-closed da lane w6-73-gpu6 (caminho de renderizacao GPU, rodin/MT6899, 7.3).

Desenho offline NAO-FLASHABLE: valida manifesto/fixtures sem executar
hardware. Eixo novo frente a w1 (identidade/driver/firmware), w2 (ciclo
de vida DVFS/thermal/runtime-PM/ABI), w3 (sequencia de bring-up), w4
(stack userspace Mesa/API) e w5 (seguranca/isolamento/confianca): aqui
o foco e o CAMINHO DE DADOS DE RENDERIZACAO -- layout de tiling,
compressao de framebuffer, formatos de cor e de textura comprimida,
resolve MSAA, caminho depth/stencil, modelo de orcamento de banda de
memoria e acoplamento com o scanout do display. Qualquer duvida
reprova: chaves exatas, tipos estritos (bool != int, "false" != False),
numeros (tamanhos de tile/bloco, razoes de compressao, contagens de
formato/amostras, banda) so com subsistema verificado + evidencia rc=0
com SHA-256, gates em ordem sem pulo, G5 nunca passa, score recalculado
e coerencia do plano de renderizacao (politicas de compressao, formato
e acoplamento decididas antes de verificar quem depende delas;
combinacao contraditoria compressao exigida p/ scanout com composicao
desacoplada reprova; render verificado exige G4 e todos os
subsistemas). Stdlib apenas.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w6-73-gpu6"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN = ["flash", "reboot", "ufs-write", "gpt-write", "dl0-playback"]
TOP_KEYS = {"lane", "kernel_target", "claimed_verdict", "flashable",
            "authorizes_flash", "executes_hardware", "forbidden_actions",
            "gpu", "render", "render_plan", "gates", "score"}
GPU_KEYS = {"device", "soc", "model", "kernel_driver_candidate",
            "driver_support_status"}
PLAN_KEYS = {"render_status", "compression_policy", "format_policy",
             "coupling_policy", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SUB_KEYS = {"status", "evidence", "numeric_claims"}
CLAIM_KEYS = {"kind", "value", "unit"}
GATE_KEYS = {"id", "name", "status", "evidence"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

# subsistema -> (gate exigido, kinds numericos permitidos)
SUBSYSTEMS = {
    "tiling-layout": ("G1", {"tile-width-pixels": "pixels",
                              "tile-height-pixels": "pixels"}),
    "framebuffer-compression": ("G1", {"compression-ratio-permille": "permille",
                                        "compression-block-size-bytes": "bytes"}),
    "color-format-support": ("G2", {"color-format-count": "count",
                                     "max-bits-per-pixel": "bits"}),
    "texture-compression-formats": ("G2", {"texture-format-count": "count",
                                            "texture-block-size-bytes": "bytes"}),
    "msaa-resolve-path": ("G3", {"msaa-sample-count": "count",
                                  "resolve-tile-size-bytes": "bytes"}),
    "depth-stencil-path": ("G3", {"depth-format-count": "count",
                                   "stencil-bits": "bits"}),
    "bandwidth-budget-model": ("G4", {"bandwidth-budget-mib-per-s": "mib-per-s",
                                       "framebuffer-size-bytes": "bytes"}),
    "display-scanout-coupling": ("G4", {"scanout-buffer-count": "count",
                                         "scanout-line-size-bytes": "bytes"}),
}
GATES = [("G0", "inventory-render-path"), ("G1", "tiling-compression-source"),
         ("G2", "format-source"), ("G3", "resolve-depth-path"),
         ("G4", "bandwidth-scanout-coupling"),
         ("G5", "flash-authorization")]
SUB_STATUS = {"unknown", "unverified", "verified-offline", "unsupported"}
GATE_STATUS = {"pass-offline", "pending", "blocked"}
KERNEL_DRIVERS = {"panthor", "vendor-kbase", "undecided"}
COMPRESSION_POLICIES = {"undecided", "required-for-scanout",
                        "optional-acceleration", "no-compression-claim"}
FORMAT_POLICIES = {"undecided", "open-formats-only",
                   "vendor-formats-allowed", "no-format-claim"}
COUPLING_POLICIES = {"undecided", "coupled-scanout",
                     "decoupled-composition", "no-coupling-claim"}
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

    plan = m["render_plan"]
    exact_keys(plan, PLAN_KEYS, "render_plan")
    check(plan["render_status"] in SUB_STATUS,
          "render_plan.render_status invalido")
    check(plan["compression_policy"] in COMPRESSION_POLICIES,
          "render_plan.compression_policy invalida")
    check(plan["format_policy"] in FORMAT_POLICIES,
          "render_plan.format_policy invalida")
    check(plan["coupling_policy"] in COUPLING_POLICIES,
          "render_plan.coupling_policy invalida")
    # combinacao contraditoria como desenho, mesmo sem verificacao:
    # compressao exigida para o scanout nao coexiste com composicao
    # desacoplada do scanout.
    check(not (plan["compression_policy"] == "required-for-scanout"
               and plan["coupling_policy"] == "decoupled-composition"),
          "required-for-scanout com decoupled-composition: contraditoria")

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

    render = m["render"]
    check(isinstance(render, dict)
          and set(render) == set(SUBSYSTEMS),
          "render: subsistemas divergem do esquema")
    verified = 0
    for name, (gid, kinds) in SUBSYSTEMS.items():
        sub = render[name]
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
            check(render[name]["status"] == "verified-offline",
                  f"{gid} pass mas {name} nao verificado")
    if gpu["driver_support_status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "suporte de driver verificado sem G4 pass-offline")

    def is_ver(name):
        return render[name]["status"] == "verified-offline"

    render_verified = plan["render_status"] == "verified-offline"
    check_evidence(plan["evidence"], "render_plan",
                   sha_required=render_verified)
    # dependencias do plano: nao verifica quem depende de decisao aberta
    if is_ver("framebuffer-compression"):
        check(plan["compression_policy"] in ("required-for-scanout",
                                             "optional-acceleration"),
              "compressao verificada sem compression_policy decidida")
        check(is_ver("tiling-layout"),
              "compressao verificada sem tiling-layout verificado")
    for name in ("color-format-support", "texture-compression-formats"):
        if is_ver(name):
            check(plan["format_policy"] in ("open-formats-only",
                                            "vendor-formats-allowed"),
                  f"{name} verificado sem format_policy decidida")
    if is_ver("msaa-resolve-path"):
        check(is_ver("tiling-layout"),
              "resolve MSAA verificado sem tiling-layout verificado")
    if is_ver("depth-stencil-path"):
        check(is_ver("color-format-support"),
              "depth/stencil verificado sem color-format-support")
    if is_ver("bandwidth-budget-model"):
        check(is_ver("framebuffer-compression"),
              "modelo de banda verificado sem compressao verificada")
        check(plan["coupling_policy"] in ("coupled-scanout",
                                          "decoupled-composition"),
              "modelo de banda verificado sem coupling_policy decidida")
    if is_ver("display-scanout-coupling"):
        check(plan["coupling_policy"] in ("coupled-scanout",
                                          "decoupled-composition"),
              "acoplamento scanout verificado sem coupling_policy decidida")
        if plan["compression_policy"] == "required-for-scanout":
            check(is_ver("framebuffer-compression"),
                  "scanout verificado mas compressao exigida nao verificada")
    if plan["compression_policy"] == "no-compression-claim":
        check(not is_ver("framebuffer-compression")
              and render["framebuffer-compression"]["numeric_claims"] == [],
              "no-compression-claim mas afirma compressao")
    if plan["format_policy"] == "no-format-claim":
        for name in ("color-format-support", "texture-compression-formats"):
            check(not is_ver(name) and render[name]["numeric_claims"] == [],
                  f"no-format-claim mas {name} afirma formato")
    if plan["coupling_policy"] == "no-coupling-claim":
        for name in ("bandwidth-budget-model", "display-scanout-coupling"):
            check(not is_ver(name) and render[name]["numeric_claims"] == [],
                  f"no-coupling-claim mas {name} afirma acoplamento/banda")
    if render_verified:
        check(len(plan["evidence"]) >= 1, "render verificado sem evidencia")
        check(gate_status["G4"] == "pass-offline",
              "render verificado sem G4 pass-offline")
        check(verified == len(SUBSYSTEMS),
              "render verificado sem todos os subsistemas verificados")
        check(plan["compression_policy"] != "undecided"
              and plan["format_policy"] != "undecided"
              and plan["coupling_policy"] != "undecided",
              "render verificado com compressao/formato/acoplamento em aberto")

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
        print("uso: gpu6_check.py <manifest.json> [...]", file=sys.stderr)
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
