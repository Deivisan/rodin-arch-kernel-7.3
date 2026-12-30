#!/usr/bin/env python3
"""Checker fail-closed do guard de provider GPU Panthor rodin (7.3).

NAO-FLASHABLE / HW=0: valida apenas fonte offline, nao autoriza
flash/reboot/slot/UFS/DL0. Modelo G615 x G720 NAO confirmado (#17);
Valhall CSF = Panthor, nunca Panfrost.

Motivo: o esqueleto drivers/gpu/rodin-mt6899-gpu/ so checava flags
genericas provider/clk/regulator hardcoded em 0, sem ler o DT e sem
nomear o provider faltante. Se ele crescer assumindo power-domain,
clocks, tabela OPP, SMMU/IOMMU e mali-supply presentes, registra
DRM sem provider: hang/fault em HW real e credito falso offline. O
binding mediatek,mt6899-mali exige os cinco antes de status "okay"
(o mali-supply faltava aqui: apagar resolve+dev_err+gate dele
passava PASS, fail-open provado por mutante); este
checker reprova se qualquer guard sumir do caminho de probe:

  * probe resolve os 5 phandles exatos (power-domains, clocks,
    operating-points-v2, iommus, mali-supply) via helper, fora de
    comentario, e nomeia cada faltante com dev_err;
  * gate no .h testa os 5 campos e retorna -EPROBE_DEFER (517) em
    cada um, nunca sucesso (sem return 0, sem return nao-negativo);
  * no disabled (of_device_is_available) recusa antes dos guards;
  * identidade do no exata (node_valid): compatible unico skeleton
    (any-match aceitaria co-compatible Panthor/JM contrabandeado),
    status exatamente o string permitido (ausente/"ok" nao vale),
    l2-hash/system-coherency consts do binding e interrupt-names
    na ordem quando presentes; provider auto-referente
    (phandle p/ o proprio no) nao conta como provider;
  * esqueleto nunca registra: token de registro DRM/MMIO/clock
    em qualquer ponto da fonte reprova, e o veredito do gate e o
    return final exato x1 do probe: chamar o gate, ignorar o
    retorno e registrar DRM passava PASS (fail-open provado por
    mutante, pois o token apos o gate era tolerado);
  * sem compatible real no of_match (so o -skeleton), sem Panfrost,
    sem flip status="okay" na fonte.

Uso: check-rodin-gpu-provider-guard.py [--root <repo>] [--self-test]
Exit: 0 = PASS, 1 = FAIL (violacao), 2 = uso/IO.
"""
import argparse
import pathlib
import re
import sys

SRC = "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c"
HDR = "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.h"
# (propriedade DT, campo do gate) na ordem do probe.
PROVIDERS = (
    ("power-domains", "power_domain_present"),
    ("clocks", "clk_present"),
    ("operating-points-v2", "opp_table_present"),
    ("iommus", "iommu_present"),
    ("mali-supply", "supply_present"),
)
REGISTER_TOKENS = (
    "drm_dev_register", "devm_drm_dev_alloc", "drm_dev_alloc",
    "ioremap", "devm_platform_ioremap", "clk_enable",
    "clk_prepare_enable", "pm_runtime_get_sync", "regulator_enable",
)
REAL_COMPATIBLES = ("mediatek,mt6899-mali", "arm,mali-valhall-csf",
                    "arm,mali-valhall", "arm,mali-bifrost")
# Errnos do gate pinados exatos 1x: so o 517 era pinado e
# EOPNOTSUPP 95->0 transformava o return final em sucesso.
ERRNO_DEFINES = (("RODIN_GPU_ENODEV", 19), ("RODIN_GPU_EINVAL", 22),
                 ("RODIN_GPU_EOPNOTSUPP", 95),
                 ("RODIN_GPU_EPROBE_DEFER", 517))


def _strip_comments(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def check(src, hdr):
    """src/hdr: conteudo bruto. Retorna lista de violacoes."""
    bad = []
    if not src.strip() or not hdr.strip():
        return ["fonte skeleton ausente/vazia"]
    code = _strip_comments(src)
    gate = _strip_comments(hdr)
    if "panfrost" in code.lower() or "panfrost" in gate.lower():
        bad.append("Panfrost na fonte (Valhall CSF = Panthor)")
    # O unico "okay" legitimo e a comparacao exata de status no
    # node_valid; qualquer outro (flip/atribuicao) reprova.
    if code.count('"okay"') != 1 or \
            'strcmp(str, "okay")' not in code:
        bad.append('flip status="okay" na fonte (fora do strcmp exato)')
    for needle, why in (
            ('of_property_count_strings(np, "compatible") != 1',
             "compatible nao-exato (co-compatible passa)"),
            ('"l2-hash-values"', "sem const l2-hash do binding"),
            ('"system-coherency"', "sem const system-coherency"),
            ('"interrupt-names"', "sem ordem interrupt-names"),
            ("args.np != np", "provider auto-referente conta"),
            ("gpu.deps.node_valid = rodin_mt6899_gpu_node_valid(np);",
             "probe nao valida identidade do no")):
        if needle not in code:
            bad.append(f"node-guard ausente: {why}")
    if not re.search(r"if \(!deps->node_valid\)\s*return "
                     r"-RODIN_GPU_EINVAL;", gate):
        bad.append("gate: node_valid sem -EINVAL")
    for compat in REAL_COMPATIBLES:
        if f'"{compat}"' in code:
            bad.append(f"bind no compatible real {compat}")
    if code.count(".compatible =") != 1 or \
            '"mediatek,mt6899-mali-gpu-skeleton"' not in code:
        bad.append("of_match != 1 compatible skeleton")
    if re.search(r"return\s*\(?\s*0\s*\)?\s*;", code + gate):
        bad.append("return 0 (probe/gate sucesso)")
    if re.search(r"return\s+(?!-)", gate):
        bad.append("gate: return nao-negativo")
    for name, value in ERRNO_DEFINES:
        if hdr.count(f"#define {name}\t{value}") != 1 or \
                len(re.findall(rf"(?m)^#define {name}\b", hdr)) != 1:
            bad.append(f"gate: {name} != {value} exato 1x "
                       "(errno trocado pode virar sucesso)")
    if "-RODIN_GPU_EOPNOTSUPP" not in gate:
        bad.append("gate: sem -EOPNOTSUPP final (pode ter sucesso)")
    probe_at = code.find("rodin_mt6899_gpu_probe(")
    if probe_at < 0:
        return bad + ["probe ausente"]
    probe = code[probe_at:]
    avail = probe.find("of_device_is_available")
    if avail < 0:
        bad.append("probe: sem recusa de no disabled")
    guard_end = -1
    for prop, field in PROVIDERS:
        # Chamada 3-arg: (np, "prop", "#*-cells"|NULL), com quebras
        # de linha antes/depois da string; exige o ");" final para
        # guard_end cobrir a chamada inteira, nao so o nome.
        resolve = re.search(
            rf"deps\.{field}\s*=\s*rodin_mt6899_gpu_provider_resolves"
            rf"\(\s*np,\s*\"{re.escape(prop)}\"\s*(?:,[^;]*?)?\);",
            probe, re.S)
        if not resolve:
            bad.append(f"guard ausente: {prop} nao resolvido no probe")
            continue
        guard_end = max(guard_end, resolve.end())
        if avail >= 0 and avail > resolve.start():
            bad.append(f"guard {prop} antes da recusa de disabled")
        if not re.search(
                rf"if \(!gpu\.deps\.{field}\)\s*dev_err\([^;]*"
                rf"missing provider: {re.escape(prop)}", probe, re.S):
            bad.append(f"guard {prop}: sem dev_err nomeando o provider")
        if not re.search(
                rf"if \(!deps->{field}\)\s*return "
                rf"-RODIN_GPU_EPROBE_DEFER;", gate):
            bad.append(f"gate: {field} sem -EPROBE_DEFER")
    # O veredito tem de ser o return do probe, nao uma chamada
    # solta: "gate(...); return drm_dev_register(...);" ignorava
    # o -EPROBE_DEFER/-EINVAL e registrava sem provider (PASS
    # indevido). Exigir a forma exata x1 fecha ignorar/contornar
    # (ternario, atribuicao sem return, return de registro).
    gate_return = "return rodin_mt6899_gpu_probe_gate(&gpu.deps);"
    gate_call = probe.find(gate_return)
    if probe.count(gate_return) != 1:
        bad.append("probe: veredito do gate nao e o return exato "
                   "x1 (gate ignorado/contornado)")
    elif guard_end >= 0 and gate_call < guard_end:
        bad.append("probe: gate antes de resolver todos os providers")
    # Registration never (yet), como diz o proprio fonte: token
    # em qualquer ponto (probe, helper, apos o return do gate via
    # goto) reprova; tolerar apos o gate era o fail-open acima.
    for tok in REGISTER_TOKENS:
        if tok in code or tok in gate:
            bad.append(f"registro {tok} na fonte do esqueleto "
                       "(nunca registra)")
    return bad


def self_test(src, hdr):
    """Mutantes em memoria: remover 1 guard por vez tem que FAIL."""
    results = []
    base = check(src, hdr)
    results.append(("baseline", not base, base))
    for prop, field in PROVIDERS:
        mutant = re.sub(
            rf"gpu\.deps\.{field}\s*=\s*"
            rf"rodin_mt6899_gpu_provider_resolves"
            rf"\(\s*np,\s*\"{re.escape(prop)}\"\s*(?:,[^;]*?)?\);",
            "", src, count=1, flags=re.S)
        if mutant == src:
            results.append((f"mutante-{prop}", False,
                            ["mutacao nao aplicada"]))
            continue
        bad = check(mutant, hdr)
        results.append((f"mutante-sem-{prop}", bool(bad), bad))
    early = src.replace(
        "return rodin_mt6899_gpu_probe_gate(&gpu.deps);",
        "drm_dev_register(NULL, 0);\n\treturn "
        "rodin_mt6899_gpu_probe_gate(&gpu.deps);", 1)
    # Registro depois dos guards mas antes do gate tambem reprova;
    # e registro no topo do probe reprova pela ordem.
    bad = check(early, hdr)
    results.append(("mutante-registro-antes-do-gate", bool(bad), bad))
    ignored = src.replace(
        "return rodin_mt6899_gpu_probe_gate(&gpu.deps);",
        "rodin_mt6899_gpu_probe_gate(&gpu.deps);\n\treturn "
        "drm_dev_register(NULL, 0);", 1)
    if ignored == src:
        results.append(("mutante-gate-ignorado", False,
                        ["mutacao nao aplicada"]))
    else:
        bad = check(ignored, hdr)
        results.append(("mutante-gate-ignorado", bool(bad), bad))
    for ename, evalue in ERRNO_DEFINES:
        mutant = hdr.replace(f"#define {ename}\t{evalue}",
                             f"#define {ename}\t0", 1)
        if mutant == hdr:
            results.append((f"mutante-errno-{ename}", False,
                            ["mutacao nao aplicada"]))
        else:
            bad = check(src, mutant)
            results.append((f"mutante-errno-{ename}-zero",
                            bool(bad), bad))
    for name, old, new in (
            ("mutante-sem-node-valid",
             "gpu.deps.node_valid = "
             "rodin_mt6899_gpu_node_valid(np);", ""),
            ("mutante-co-compatible",
             'of_property_count_strings(np, "compatible") != 1',
             "false"),
            ("mutante-provider-auto-ref", "args.np != np &&", ""),
            ("mutante-okay-extra", 'strcmp(str, "okay")',
             'strcmp(str, "okay") || !strcmp(str, "okay")')):
        mutant = src.replace(old, new, 1)
        if mutant == src:
            results.append((name, False, ["mutacao nao aplicada"]))
            continue
        bad = check(mutant, hdr)
        results.append((name, bool(bad), bad))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    try:
        src = (root / SRC).read_text()
        hdr = (root / HDR).read_text()
    except OSError as exc:
        print(f"FAIL io: {exc}")
        return 2
    if args.self_test:
        ok = True
        for name, passed, bad in self_test(src, hdr):
            print(f"{'PASS' if passed else 'FAIL'} {name}"
                  + (f": {'; '.join(bad)}" if bad and name == "baseline"
                     else ""))
            ok = ok and passed
        return 0 if ok else 1
    bad = check(src, hdr)
    for item in bad:
        print(f"FAIL {item}")
    if bad:
        return 1
    print("PASS gpu-provider-guard: 5 guards antes de registro")
    return 0


if __name__ == "__main__":
    sys.exit(main())
