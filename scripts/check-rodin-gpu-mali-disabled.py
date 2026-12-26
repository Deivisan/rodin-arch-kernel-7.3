#!/usr/bin/env python3
"""Checker fail-closed do no GPU Mali MT6899 (rodin, kernel 7.3).

NAO-FLASHABLE / HW=0: valida apenas texto DTS offline. Nao autoriza
flash, reboot, troca de slot, escrita em UFS nem playback DL0.

Motivo: os checkers swarm w*-73-gpu validam manifestos JSON de desenho,
nao o DTS real. Nada impedia flipar `&gpu { status = "okay"; }` no
rodin.dts (ou no mt6899-gpu.dtsi) sem clocks/supply/power-domains/
iommus/OPPs -- providers que nao existem na arvore 7.3 (clock, tensao
e power do vendor vao via ged -> gpufreq_wrapper -> ghpm/GPUEB, nao
portados). Este checker le os arquivos reais e reprova:

  * status "okay" (em qualquer um dos dois arquivos) sem TODOS os
    providers: clocks+clock-names, mali-supply, power-domains,
    iommus, operating-points-v2 e interrupt-names;
  * provider presente com status "disabled" (meio-ligado: referencia
    a provider nao portado ou OPP/rate inventado);
  * deriva de compatible/reg/interrupts/l2-hash-values/
    system-coherency em relacao ao no vendor auditado;
  * status ausente, duplicado ou fora de {"disabled", "okay"}
    ("ok", "false", vazio etc. nao valem);
  * propriedade desconhecida no no, no gpu duplicado, provider como
    numero cru em vez de phandle <&label ...>, clock-names com
    contagem != clocks, interrupt-names com contagem != interrupts;
  * binding presente sem compatible/required dos providers, ou
    flip "okay" sem binding (o binding mediatek,mt6899-mali.yaml e
    gated: so entra com providers reais, nao sozinho; enquanto
    ausente e status disabled, nao e violacao);
  * arquivo vazio/ilegivel, caminho home/IP/segredo vazado no texto.

Comentarios /* */ e // sao removidos antes da analise: status ou
provider apenas comentado nao conta (nem para aprovar, nem reprova).

Uso:
  check-rodin-gpu-mali-disabled.py [--gpu-dtsi <mt6899-gpu.dtsi>
      --rodin-dts <mt6899-rodin.dts>] [--binding <yaml>]
  (defaults: paths do repo; binding default so se existir)
Exit: 0 = PASS, 1 = FAIL (violacao), 2 = uso/IO.
"""
import argparse
import re
import sys
from pathlib import Path

EXPECTED_COMPATIBLE = ["mediatek,mt6899-mali", "arm,mali-valhall-csf"]
EXPECTED_REG = [0, 0x13000000, 0, 0x480000]
# Ordem vendor: JOB, MMU, GPU, EVENT, PWR, GPUEB_MBOX1 (SPI, level-high).
EXPECTED_IRQS = [648, 647, 646, 649, 650, 654]
EXPECTED_L2_HASH = [0xB, 0xE, 0x0]
EXPECTED_COHERENCY = [0]

PROVIDERS = (
    "clocks", "clock-names", "mali-supply", "power-domains",
    "iommus", "operating-points-v2", "interrupt-names",
)
ALLOWED_PROPS = {
    "compatible", "reg", "interrupts", "l2-hash-values",
    "system-coherency", "status",
} | set(PROVIDERS)
# No override &gpu do board so status e providers fazem sentido.
ALLOWED_OVERRIDE_PROPS = {"status"} | set(PROVIDERS)

LEAK_RE = re.compile(
    r"(/home/|/Users/|\.env\b|token|secret|password|passwd|api[_-]?key"
    r"|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
PHANDLE_RE = re.compile(r"<\s*&[A-Za-z_][\w-]*(\s+[^<>]*)?>")
STRING_RE = re.compile(r'"([^"]*)"')


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"//[^\n]*", "", text)
    return text


def extract_block(text, header_re, what, errs):
    """Retorna o corpo do unico bloco casado, ou None (registra erro)."""
    matches = list(re.finditer(header_re, text))
    if not matches:
        errs.append(f"{what}: bloco nao encontrado")
        return None
    if len(matches) > 1:
        errs.append(f"{what}: bloco duplicado ({len(matches)}x)")
        return None
    start = text.index("{", matches[0].start())
    depth = 0
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1:i]
    errs.append(f"{what}: chave nao fechada")
    return None


def parse_props(body, what, errs):
    """dict nome -> [valores crus]; reprova sub-no e sintaxe estranha."""
    if "{" in body or "}" in body:
        errs.append(f"{what}: sub-no nao esperado dentro do bloco")
    props = {}
    for stmt in body.split(";"):
        stmt = stmt.strip()
        if not stmt:
            continue
        if "=" not in stmt:
            errs.append(f"{what}: propriedade sem valor: {stmt[:40]!r}")
            continue
        name, _, value = stmt.partition("=")
        name, value = name.strip(), value.strip()
        if not re.fullmatch(r"[A-Za-z0-9,_#@-]+", name):
            errs.append(f"{what}: nome de propriedade invalido {name!r}")
            continue
        props.setdefault(name, []).append(value)
    return props


def cells(value):
    """Inteiros de <...>; None se houver token nao numerico."""
    inner = value.strip()
    if not (inner.startswith("<") and inner.endswith(">")):
        return None
    out = []
    for tok in inner[1:-1].replace(",", " ").split():
        try:
            out.append(int(tok, 0))
        except ValueError:
            return None
    return out


def single(props, name, what, errs):
    vals = props.get(name, [])
    if len(vals) != 1:
        errs.append(f"{what}.{name}: exatamente 1 ocorrencia (veio {len(vals)})")
        return None
    return vals[0]


def check_status(props, what, errs, required):
    vals = props.get("status", [])
    if not vals:
        if required:
            errs.append(f"{what}.status: ausente (fail-closed)")
        return None
    if len(vals) > 1:
        errs.append(f"{what}.status: duplicado ({len(vals)}x)")
        return None
    strings = STRING_RE.findall(vals[0])
    if len(strings) != 1 or vals[0].strip() != f'"{strings[0]}"':
        errs.append(f"{what}.status: deve ser uma string simples")
        return None
    if strings[0] not in ("disabled", "okay"):
        errs.append(f"{what}.status: {strings[0]!r} fora de disabled/okay")
        return None
    return strings[0]


def check_providers(merged, status, errs):
    present = [p for p in PROVIDERS if p in merged]
    if status == "disabled" and present:
        errs.append(
            "gpu disabled com provider meio-ligado/inventado: "
            + ", ".join(present)
            + " (provider so entra junto com o flip completo)")
    if status == "okay":
        missing = [p for p in PROVIDERS if p not in merged]
        if missing:
            errs.append(
                "gpu okay SEM providers (flip proibido): "
                + ", ".join(missing))
    for name in present:
        value = merged[name]
        if name in ("clock-names", "interrupt-names"):
            if not STRING_RE.findall(value):
                errs.append(f"gpu.{name}: lista de strings vazia/invalida")
        elif not PHANDLE_RE.search(value):
            errs.append(
                f"gpu.{name}: deve referenciar phandle <&label ...>, "
                "nao numero cru/valor inventado")
    if "clocks" in merged and "clock-names" in merged:
        n_clk = len(PHANDLE_RE.findall(merged["clocks"]))
        n_names = len(STRING_RE.findall(merged["clock-names"]))
        if n_clk != n_names:
            errs.append(
                f"gpu: clocks ({n_clk}) != clock-names ({n_names})")
    if "interrupt-names" in merged:
        n_names = len(STRING_RE.findall(merged["interrupt-names"]))
        if n_names != len(EXPECTED_IRQS):
            errs.append(
                f"gpu: interrupt-names ({n_names}) != interrupts "
                f"({len(EXPECTED_IRQS)}); nao inventar/remover IRQ vendor")


def check_binding(text, errs):
    for needle in EXPECTED_COMPATIBLE:
        if needle not in text:
            errs.append(f"binding: compatible {needle!r} ausente")
    m = re.search(r"^required:\s*\n((?:\s+-\s+.+\n?)+)", text, flags=re.M)
    if not m:
        errs.append("binding: bloco required: ausente")
        return
    required = set(re.findall(r"-\s+([A-Za-z0-9,_-]+)", m.group(1)))
    for name in ("compatible", "reg", "interrupts") + PROVIDERS:
        if name not in required:
            errs.append(f"binding: required sem {name!r}")
    # Sem regex aninhada (backtracking catastrofico em YAML indentado).
    if re.search(r"const:\s*okay\b", text):
        errs.append("binding: nao pode fixar status okay")


def validate(gpu_text, rodin_text, binding_text=None):
    errs = []
    items = [("gpu-dtsi", gpu_text), ("rodin-dts", rodin_text)]
    if binding_text is not None:
        items.append(("binding", binding_text))
    for what, text in items:
        if not text.strip():
            errs.append(f"{what}: arquivo vazio")
            continue
        if LEAK_RE.search(text):
            errs.append(f"{what}: vazamento (home/segredo/.pyc) proibido")
        if IP_RE.search(text):
            errs.append(f"{what}: IP literal proibido")
    if errs:
        return errs

    gpu_body = extract_block(
        strip_comments(gpu_text),
        r"\bgpu\s*:\s*gpu@13000000\s*\{", "gpu@13000000", errs)
    rodin_body = extract_block(
        strip_comments(rodin_text), r"&gpu\s*\{", "&gpu (rodin)", errs)
    if gpu_body is None or rodin_body is None:
        return errs
    gpu = parse_props(gpu_body, "gpu", errs)
    rodin = parse_props(rodin_body, "&gpu", errs)

    for name in gpu:
        if name not in ALLOWED_PROPS:
            errs.append(f"gpu.{name}: propriedade desconhecida (allowlist)")
    for name in rodin:
        if name not in ALLOWED_OVERRIDE_PROPS:
            errs.append(f"&gpu.{name}: override nao permitido no board")

    compat = single(gpu, "compatible", "gpu", errs)
    if compat is not None and STRING_RE.findall(compat) != EXPECTED_COMPATIBLE:
        errs.append(f"gpu.compatible: esperado {EXPECTED_COMPATIBLE}")
    reg = single(gpu, "reg", "gpu", errs)
    if reg is not None and cells(reg) != EXPECTED_REG:
        errs.append(f"gpu.reg: esperado {EXPECTED_REG} (0x13000000/0x480000)")
    irqs = single(gpu, "interrupts", "gpu", errs)
    if irqs is not None:
        found = [int(n) for n in re.findall(r"GIC_SPI\s+(\d+)", irqs)]
        types = re.findall(r"GIC_SPI\s+\d+\s+(\w+)", irqs)
        if found != EXPECTED_IRQS:
            errs.append(f"gpu.interrupts: SPI esperado {EXPECTED_IRQS}, veio {found}")
        if types != ["IRQ_TYPE_LEVEL_HIGH"] * len(EXPECTED_IRQS):
            errs.append("gpu.interrupts: todos IRQ_TYPE_LEVEL_HIGH")
    for name, expected in (("l2-hash-values", EXPECTED_L2_HASH),
                           ("system-coherency", EXPECTED_COHERENCY)):
        val = single(gpu, name, "gpu", errs)
        if val is not None and cells(val) != expected:
            errs.append(f"gpu.{name}: esperado {expected}")

    status_gpu = check_status(gpu, "gpu", errs, required=True)
    status_rodin = check_status(rodin, "&gpu", errs, required=True)
    # Efetivo = override do board; divergencia entre arquivos reprova
    # (flip escondido num arquivo so nao passa).
    if status_gpu and status_rodin and status_gpu != status_rodin:
        errs.append(
            f"status divergente: dtsi={status_gpu} rodin={status_rodin} "
            "(flip num arquivo so e proibido)")
    status = status_rodin or status_gpu

    merged = {}
    for props in (gpu, rodin):
        for name in PROVIDERS:
            if name in props:
                if len(props[name]) > 1:
                    errs.append(f"gpu.{name}: duplicado")
                merged[name] = props[name][-1]
    if status:
        check_providers(merged, status, errs)

    if binding_text is not None:
        check_binding(binding_text, errs)
    elif status == "okay":
        errs.append("binding: ausente (gated) -- flip okay exige "
                    "binding + providers reais na mesma mudanca")
    return errs


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    root = Path(__file__).resolve().parent.parent
    dts = root / "arch/arm64/boot/dts/mediatek"
    ap.add_argument("--gpu-dtsi", default=str(dts / "mt6899-gpu.dtsi"))
    ap.add_argument("--rodin-dts", default=str(dts / "mt6899-rodin.dts"))
    ap.add_argument("--binding", default=None,
                    help="default: binding do repo se existir (gated)")
    args = ap.parse_args(argv[1:])
    if args.binding is None:
        cand = (root / "Documentation/devicetree/bindings/gpu"
                / "mediatek,mt6899-mali.yaml")
        args.binding = str(cand) if cand.is_file() else None
    paths = [args.gpu_dtsi, args.rodin_dts]
    if args.binding:
        paths.append(args.binding)
    texts = []
    for path in paths:
        try:
            texts.append(Path(path).read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            print(f"FAIL {path}: ilegivel ({exc.__class__.__name__})")
            return 2
    errs = validate(texts[0], texts[1],
                    texts[2] if len(texts) > 2 else None)
    if errs:
        print("FAIL gpu-mali-mt6899 (NAO-FLASHABLE)")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("PASS gpu-mali-mt6899 disabled/sem-provider (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
