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
  * binding presente sem o gate estrutural (YAML parseado, nao
    substring: compatible const, unevaluatedProperties false,
    allOf okay->todos os providers / disabled->nenhum provider,
    superficie exata: status enum disabled/okay, consts vendor de
    l2-hash/coerencia/interrupt-names, reg/interrupts/provider
    min-maxItems pinados, sem additionalProperties/patternProperties
    nem propriedade extra, sem opp-hz/rate inventado, exemplo
    disabled), ou flip "okay"
    sem binding;
  * flip escondido fora dos dois arquivos: qualquer outro .dts/.dtsi
    da pasta com &gpu, gpu@13000000 ou o compatible, redefinicao do
    no no rodin.dts, /delete-node/ ou /delete-property/ sobre gpu/
    status, include-chain quebrada/duplicada (mt6899.dtsi inclui
    mt6899-gpu.dtsi 1x, rodin inclui mt6899.dtsi 1x);
  * provider misto phandle+numero cru, mali-supply/OPP com mais de
    um phandle, interrupt-names fora da ordem vendor/duplicado,
    clock-names vazio/duplicado, IRQ extra cru alem dos 6 vendor;
  * arquivo vazio/ilegivel, caminho home/IP/segredo vazado no texto;
  * flip via include fora do scan: todo #include//include/ de
    gpu/rodin/soc/extras deve ser "mt6899-*.dtsi" da mesma pasta
    (varrido como extra) ou o unico angle allowlistado
    <dt-bindings/pinctrl/mt6899-pinfunc.h>; .h local, subdir/../,
    angle novo ou /include/ do dtc reprova (cpp/dtc incluiria o
    arquivo com &gpu okay sem o checker ver); continuacao com
    barra e normalizada (splice do cpp) antes do scan e diretiva
    de inclusao nao-direta reprova: #include computado (macro),
    #import/#include_next e digrafo %:/trigrapho ??= no lugar do
    # escapavam do scan e incluiriam arquivo nao varrido;
  * deriva de defconfig da decisao Panthor/IOMMU (onda5): modelo
    G615 x G720 NAO confirmado (#17); Valhall CSF, driver e Panthor (Panfrost e JM, geracao errada);
    pin CONFIG_DRM_PANTHOR=m (modulo, nunca =y com no disabled),
    PANFROST desligado e IOMMU_SUPPORT/MTK_IOMMU desligados -- a
    Mali tem MMU propria (IRQ MMU) e o no vendor nao tem iommus;
    ligar IOMMU/SMI aqui inventaria provider que o no nao declara;
  * simbolo GPU (PANTHOR/PANFROST/LIMA/RODIN_MT6899_GPU) fora do
    pin em QUALQUER fragmento arch/arm64/configs/*.config: as 3
    superficies pinadas (defconfig/fragmento-gpu/seed) nao bastam,
    fragmento vizinho com PANFROST=y/PANTHOR=y merged depois
    sobrescreveria o pin sem este checker ver (display-touch ja
    carrega os pins, pinado pelo checker dele; aqui e a varredura
    completa da pasta, como a do dts-dir p/ flip escondido).

Comentarios /* */ e // sao removidos antes da analise: status ou
provider apenas comentado nao conta (nem para aprovar, nem reprova).

Uso:
  check-rodin-gpu-mali-disabled.py [--gpu-dtsi <mt6899-gpu.dtsi>
      --rodin-dts <mt6899-rodin.dts>] [--binding <yaml>]
      [--soc-dtsi <mt6899.dtsi>] [--dts-dir <pasta mediatek>]
      [--defconfig <rodin_defconfig>]
  (defaults: paths do repo; binding/defconfig default so se
  existirem; a pasta DTS inteira e varrida atras de flip escondido)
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
# Nomes na ordem vendor dos IRQs acima; renomear/reordenar reprova.
EXPECTED_IRQ_NAMES = ["job", "mmu", "gpu", "event", "pwr", "gpueb-mbox1"]
BASE_REQUIRED = ("compatible", "reg", "interrupts", "l2-hash-values",
                 "system-coherency", "status")
# Supply e tabela OPP sao um phandle so; lista = meio-ligado/inventado.
SINGLE_PHANDLE = ("mali-supply", "operating-points-v2")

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
# Decisao onda5 Panthor/IOMMU: simbolo -> valor exato no defconfig
# (None = "# CONFIG_X is not set").  G615 x G720 nao confirmado
# (#17); Valhall CSF = Panthor, nao
# Panfrost (JM); =m porque o no esta disabled (probe builtin sem
# provider/GPUEB e proibido); IOMMU desligado porque a Mali usa a
# MMU propria e o no vendor nao declara iommus/SMI.
EXPECTED_DEFCONFIG = {
    "CONFIG_DRM_PANTHOR": "m",
    "CONFIG_DRM_PANFROST": None,
    "CONFIG_DRM_LIMA": None,
    "CONFIG_RODIN_MT6899_GPU": None,
    "CONFIG_IOMMU_SUPPORT": None,
    "CONFIG_MTK_IOMMU": None,
}
# Fragmento gpu nao repete IOMMU: dono unico e o fragmento
# rodin-73-iommu-ext.config (gate iommu-estrangeiro reprova pin
# fora dele); defconfig/seed seguem com o pin completo acima.
EXPECTED_FRAGMENT = {k: v for k, v in EXPECTED_DEFCONFIG.items()
                     if "IOMMU" not in k}

LEAK_RE = re.compile(
    r"(/home/|/Users/|\.env\b|token|secret|password|passwd|api[_-]?key"
    r"|\.pyc\b|BEGIN [A-Z ]*PRIVATE KEY)", re.IGNORECASE)
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
STRING_RE = re.compile(r'"([^"]*)"')


def _splice(text):
    # Fase 2 do cpp: barra+newline some antes de qualquer analise
    # (vale dentro de diretiva, string e comentario de linha).
    # Sem normalizar, "#inc\\<newline>lude \"evil.h\"" ou
    # "#include \\<newline> \"evil.h\"" incluia arquivo fora do
    # scan. Barra+espacos+newline tambem e splice (com warning).
    return re.sub(r"\\[ \t]*\r?\n", "", text)


def strip_comments(text):
    text = _splice(text)
    # String-aware: "//" ou "/*" dentro de string DTS nao e comentario
    # p/ o dtc; remover via regex escondia o resto da linha/bloco --
    # ex.: note = "a // b"; }; &gpu { status = "okay"; }; passava
    # sem o checker ver o flip. Comentario so fora de string.
    out = []
    i, in_str, esc = 0, False, False
    while i < len(text):
        c = text[i]
        nxt = text[i + 1] if i + 1 < len(text) else ""
        if in_str:
            out.append(c)
            if esc:
                esc = False
            elif c == "\\":
                esc = True
            elif c == '"':
                in_str = False
            i += 1
        elif c == '"':
            in_str = True
            out.append(c)
            i += 1
        elif c == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end == -1:  # nao fechado: mantem visivel (fail-closed)
                out.append(text[i:])
                break
            i = end + 2
        elif c == "/" and nxt == "/":
            end = text.find("\n", i)
            i = len(text) if end == -1 else end
        else:
            out.append(c)
            i += 1
    return "".join(out)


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


PHANDLE_GROUP_RE = re.compile(
    r"<\s*&[A-Za-z_][\w-]*((?:\s+(?:0[xX][0-9a-fA-F]+|\d+))*)\s*>")


def phandle_groups(value):
    """Grupos <&label cells...> se o valor for SO isso, senao None.

    Reprova misto phandle+numero cru (`<&clk>, <12345>`), que um
    search simples deixaria passar.
    """
    parts = [p.strip() for p in value.split(",")]
    if not parts or any(not PHANDLE_GROUP_RE.fullmatch(p) for p in parts):
        return None
    return parts


def string_list(value):
    """Lista de strings DTS estrita, ou None."""
    parts = [p.strip() for p in value.split(",")]
    out = []
    for part in parts:
        m = re.fullmatch(r'"([^"]*)"', part)
        if not m:
            return None
        out.append(m.group(1))
    return out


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
            names = string_list(value)
            if not names or any(not n for n in names):
                errs.append(f"gpu.{name}: lista de strings vazia/invalida")
            elif len(set(names)) != len(names):
                errs.append(f"gpu.{name}: nome duplicado {names}")
        else:
            groups = phandle_groups(value)
            if groups is None:
                errs.append(
                    f"gpu.{name}: deve ser so phandle(s) <&label ...>, "
                    "sem numero cru/misto/valor inventado")
            elif name in SINGLE_PHANDLE and len(groups) != 1:
                errs.append(f"gpu.{name}: exatamente 1 phandle")
    if "clocks" in merged and "clock-names" in merged:
        groups = phandle_groups(merged["clocks"]) or []
        names = string_list(merged["clock-names"]) or []
        if len(groups) != len(names):
            errs.append(
                f"gpu: clocks ({len(groups)}) != clock-names ({len(names)})")
    if "interrupt-names" in merged:
        names = string_list(merged["interrupt-names"])
        if names != EXPECTED_IRQ_NAMES:
            errs.append(
                f"gpu.interrupt-names: esperado {EXPECTED_IRQ_NAMES} "
                f"(ordem vendor), veio {names}")


def check_binding(text, errs):
    """Binding parseado como YAML; substring/comentario nao satisfaz."""
    if re.search(r"opp-hz|operating-points(?!-v2)|assigned-clock-rates",
                 text):
        errs.append("binding: rate/OPP inventado proibido (zero OPP)")
    try:
        import yaml
    except ImportError:
        errs.append("binding: PyYAML ausente (fail-closed, nao aprova "
                    "binding sem parse)")
        return
    try:
        doc = yaml.safe_load(text)
    except yaml.YAMLError:
        errs.append("binding: YAML invalido")
        return
    if not isinstance(doc, dict):
        errs.append("binding: documento nao e um mapa YAML")
        return
    if not str(doc.get("$id", "")).endswith(
            "gpu/mediatek,mt6899-mali.yaml#"):
        errs.append("binding: $id deve terminar em "
                    "gpu/mediatek,mt6899-mali.yaml#")
    if doc.get("unevaluatedProperties") is not False:
        errs.append("binding: unevaluatedProperties deve ser false")
    props = doc.get("properties") or {}
    if not isinstance(props, dict):
        errs.append("binding: properties deve ser um mapa YAML")
        props = {}
    compat = ((props.get("compatible") or {}).get("items") or [])
    consts = [i.get("const") for i in compat if isinstance(i, dict)]
    if consts != EXPECTED_COMPATIBLE:
        errs.append(f"binding: compatible const esperado "
                    f"{EXPECTED_COMPATIBLE}, veio {consts}")
    for name in PROVIDERS:
        if name not in props or props[name] is False:
            errs.append(f"binding: properties.{name} ausente/false")
    # Superficie exata do schema: sem isto, remover o enum de status,
    # inventar l2-hash/coerencia, afrouxar reg/interrupts, reordenar
    # interrupt-names ou ligar additionalProperties (que avalia as
    # propriedades extras e esvazia o unevaluatedProperties: false)
    # passava no checker com o DTS intacto -- binding enfraquecido
    # aceitaria status/propriedade fora do gate fail-closed.
    if "additionalProperties" in doc or "patternProperties" in doc:
        errs.append("binding: additionalProperties/patternProperties "
                    "proibido (esvazia unevaluatedProperties: false)")
    expected_props = (set(BASE_REQUIRED) | set(PROVIDERS)
                      | {"interrupt-names"})
    if set(props) != expected_props:
        errs.append(f"binding: properties esperado "
                    f"{sorted(expected_props)}, veio {sorted(props)}")

    def const_items(name):
        items = ((props.get(name) or {}).get("items")
                 if isinstance(props.get(name), dict) else None) or []
        return [i.get("const") for i in items if isinstance(i, dict)]

    if const_items("interrupt-names") != EXPECTED_IRQ_NAMES:
        errs.append("binding: interrupt-names const deve ser a ordem "
                    f"vendor {EXPECTED_IRQ_NAMES}")
    if const_items("l2-hash-values") != EXPECTED_L2_HASH:
        errs.append(f"binding: l2-hash-values const esperado "
                    f"{EXPECTED_L2_HASH} (vendor, nao inventado)")
    coherency = props.get("system-coherency")
    if not isinstance(coherency, dict) or coherency.get("const") != 0:
        errs.append("binding: system-coherency const deve ser 0")
    reg = props.get("reg")
    if not isinstance(reg, dict) or reg.get("maxItems") != 1:
        errs.append("binding: reg maxItems deve ser 1")
    irqs = props.get("interrupts")
    if (not isinstance(irqs, dict) or irqs.get("minItems") != 6
            or irqs.get("maxItems") != 6):
        errs.append("binding: interrupts minItems/maxItems devem ser 6")
    for name in ("clocks", "clock-names", "power-domains", "iommus"):
        shape = props.get(name)
        if not isinstance(shape, dict) or shape.get("minItems") != 1:
            errs.append(f"binding: {name} minItems deve ser 1")
    opp = props.get("operating-points-v2")
    if not isinstance(opp, dict) or opp.get("maxItems") != 1:
        errs.append("binding: operating-points-v2 maxItems deve ser 1")
    if props.get("mali-supply") is not True:
        errs.append("binding: mali-supply deve ser true")
    status = props.get("status")
    if (not isinstance(status, dict) or "const" in status
            or set(status.get("enum") or []) != {"disabled", "okay"}):
        errs.append("binding: status enum deve ser exatamente "
                    "disabled/okay (sem enum = qualquer valor vale)")
    required = set(doc.get("required") or [])
    for name in BASE_REQUIRED:
        if name not in required:
            errs.append(f"binding: required sem {name!r}")
    if required & set(PROVIDERS):
        errs.append("binding: provider em required plano quebra o no "
                    "disabled; gate e via allOf if/then")
    # Gate: okay -> todos os providers; disabled -> nenhum.
    gates = {}
    for rule in doc.get("allOf") or []:
        if not isinstance(rule, dict):
            continue
        cond = ((rule.get("if") or {}).get("properties") or {})
        const = (cond.get("status") or {}).get("const")
        if const in ("okay", "disabled"):
            gates[const] = rule.get("then") or {}
    if set((gates.get("okay") or {}).get("required") or []) != set(PROVIDERS):
        errs.append("binding: allOf status=okay deve exigir todos os "
                    "providers " + ", ".join(PROVIDERS))
    forbidden = set()
    for sub in ((gates.get("disabled") or {}).get("not") or {}).get(
            "anyOf") or []:
        forbidden |= set((sub or {}).get("required") or [])
    if forbidden != set(PROVIDERS):
        errs.append("binding: allOf status=disabled deve proibir todos "
                    "os providers (meio-ligado)")
    for example in doc.get("examples") or []:
        ex = strip_comments(str(example))
        if 'status = "okay"' in ex or any(
                re.search(rf"\b{re.escape(p)}\s*=", ex)
                for p in PROVIDERS):
            errs.append("binding: exemplo deve ser disabled sem provider")


def check_defconfig(text, errs, label="defconfig",
                    expected_map=None):
    """Pin fail-closed da decisao Panthor/IOMMU no rodin_defconfig.

    Cada simbolo exatamente 1x, no valor esperado; duplicado,
    ausente ou valor divergente reprova (flip silencioso de
    PANTHOR=y/PANFROST/IOMMU nao passa so com o DTS disabled).
    """
    if not text.strip():
        errs.append(f"{label}: arquivo vazio")
        return
    if LEAK_RE.search(text) or IP_RE.search(text):
        errs.append(f"{label}: vazamento (home/segredo/IP) proibido")
    found = {}
    for line in text.splitlines():
        line = line.strip()
        m = re.fullmatch(r"(CONFIG_[A-Z0-9_]+)=(\S+)", line)
        if m:
            found.setdefault(m.group(1), []).append(m.group(2))
            continue
        m = re.fullmatch(r"# (CONFIG_[A-Z0-9_]+) is not set", line)
        if m:
            found.setdefault(m.group(1), []).append(None)
    for symbol, expected in (expected_map
                             or EXPECTED_DEFCONFIG).items():
        vals = found.get(symbol, [])
        if len(vals) != 1:
            errs.append(f"{label}.{symbol}: exatamente 1 ocorrencia "
                        f"(veio {len(vals)}; pin Panthor/IOMMU onda5)")
        elif vals[0] != expected:
            want = ("is not set" if expected is None
                    else f"={expected}")
            errs.append(f"{label}.{symbol}: esperado {want}, veio "
                        f"{vals[0]!r} (Valhall CSF=Panthor=m, sem "
                        "Panfrost JM, sem IOMMU/SMI inventado)")


# Simbolos GPU varridos em TODOS os fragmentos *.config: presenca
# opcional (fragmento vizinho nao precisa repetir o pin), mas se
# presente e exatamente 1x no valor fail-closed.  IOMMU fora daqui:
# dono unico e o fragmento iommu-ext (gate proprio).
EXPECTED_ANY_FRAGMENT = {k: v for k, v in EXPECTED_DEFCONFIG.items()
                         if "IOMMU" not in k}


def check_config_fragments(texts, errs):
    """texts: {nome: texto} de arch/arm64/configs/*.config."""
    for name, text in sorted(texts.items()):
        if not text.strip():
            errs.append(f"configs/{name}: arquivo vazio")
            continue
        found = {}
        for line in text.splitlines():
            line = line.strip()
            m = re.fullmatch(r"(CONFIG_[A-Z0-9_]+)=(\S+)", line)
            if not m:
                m = re.fullmatch(r"# (CONFIG_[A-Z0-9_]+) is not set",
                                 line)
                if m:
                    found.setdefault(m.group(1), []).append(None)
                    continue
                # Linha com simbolo GPU fora do formato estrito
                # (espaco, aspas, comentario colado) nao e pin
                # legivel: reprova em vez de ignorar.
                for symbol in EXPECTED_ANY_FRAGMENT:
                    if symbol in line and not line.startswith("#"):
                        errs.append(
                            f"configs/{name}: linha GPU fora do "
                            f"formato estrito: {line[:60]!r}")
                continue
            found.setdefault(m.group(1), []).append(m.group(2))
        for symbol, expected in EXPECTED_ANY_FRAGMENT.items():
            vals = found.get(symbol, [])
            if len(vals) > 1:
                errs.append(f"configs/{name}.{symbol}: duplicado "
                            f"({len(vals)}x)")
            elif vals and vals[0] != expected:
                want = ("is not set" if expected is None
                        else f"={expected}")
                errs.append(
                    f"configs/{name}.{symbol}: esperado {want}, veio "
                    f"{vals[0]!r} (fragmento vizinho nao sobrescreve "
                    "o pin GPU fail-closed)")


GPU_REF_RE = re.compile(r"&gpu\b|gpu@13000000|mediatek,mt6899-mali")
DELETE_RE = re.compile(
    r"/delete-(?:node|property)/\s*(?:&?gpu\b|gpu@13000000|status\b)")
INVENTED_RE = re.compile(
    r"\bopp-hz\b|\boperating-points(?!-v2)|\bassigned-clock-rates\b")
# Diretiva de inclusao no inicio da linha (apos comentarios, que
# viram espaco): #include/#import/#include_next, tambem via
# digrafo %: ou trigrapho ??= (tokens alternativos do # no cpp).
INCLUDE_DIRECTIVE_RE = re.compile(
    r"[ \t\f\v]*(#|%:|\?\?=)[ \t\f\v]*"
    r"(include_next|include|import)\b(.*)$")
DTC_INCLUDE_RE = re.compile(r'/include/\s*"([^"]*)"')
# Unico angle real da pasta; angle novo = arquivo fora do scan.
ALLOWED_ANGLE_INCLUDES = {"dt-bindings/pinctrl/mt6899-pinfunc.h"}
ALLOWED_QUOTED_INCLUDE_RE = re.compile(
    r"mt6899(?:-[a-z0-9-]+)?\.dtsi")


def check_includes(what, text, errs):
    """Include fora do scan = flip invisivel (cpp/dtc resolve).

    So vale a forma direta allowlistada, ja com continuacao
    normalizada por strip_comments/_splice: #include "mt6899-*.dtsi"
    da mesma pasta ou o unico angle allowlistado, sem token extra.
    Computado (macro), #import/#include_next e digrafo/trigrapho
    reprovam mesmo apontando p/ arquivo allowlistado.
    """
    clean = strip_comments(text)
    for line in clean.splitlines():
        m = INCLUDE_DIRECTIVE_RE.match(line)
        if not m:
            continue
        marker, directive, rest = m.groups()
        rest = rest.strip()
        if marker != "#":
            errs.append(f"{what}: {marker}{directive} proibido "
                        "(digrafo/trigrapho escapa do scan; so "
                        "#include direto allowlistado)")
            continue
        if directive != "include":
            errs.append(f"{what}: #{directive} proibido (so "
                        "#include direto allowlistado)")
            continue
        quoted = re.fullmatch(r'"([^"]*)"', rest)
        angle = re.fullmatch(r"<([^>]*)>", rest)
        if quoted:
            if not ALLOWED_QUOTED_INCLUDE_RE.fullmatch(quoted.group(1)):
                errs.append(
                    f'{what}: #include "{quoted.group(1)}" deve ser '
                    "mt6899-*.dtsi da mesma pasta (varrido); "
                    ".h/subdir/../ escapa do scan")
        elif angle:
            if angle.group(1) not in ALLOWED_ANGLE_INCLUDES:
                errs.append(f"{what}: #include <{angle.group(1)}> "
                            "fora da allowlist (arquivo fora do scan)")
        else:
            errs.append(f"{what}: #include nao-direto {rest[:40]!r} "
                        "proibido (computado/macro/token extra "
                        "escapa do scan)")
    for m in DTC_INCLUDE_RE.finditer(clean):
        errs.append(f'{what}: /include/ "{m.group(1)}" proibido '
                    "(so #include varrido)")


def validate(gpu_text, rodin_text, binding_text=None, soc_text=None,
             extra_texts=None):
    """extra_texts: {nome: texto} dos demais .dts/.dtsi da pasta.

    Qualquer referencia ao no GPU fora de mt6899-gpu.dtsi (definicao)
    e do override &gpu do rodin reprova: flip escondido em terceiro
    arquivo nao passa.  soc_text liga a checagem de include-chain.
    """
    errs = []
    items = [("gpu-dtsi", gpu_text), ("rodin-dts", rodin_text)]
    if binding_text is not None:
        items.append(("binding", binding_text))
    # soc/extras: so referencia GPU/include, sem varredura de leak
    # (arquivos de outras lanes nao sao escopo deste checker).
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

    # Flip escondido / delecao / OPP inventado fora do bloco auditado.
    for what, text in (("gpu-dtsi", gpu_text), ("rodin-dts", rodin_text)):
        clean = strip_comments(text)
        if DELETE_RE.search(clean):
            errs.append(f"{what}: /delete-node|property/ sobre gpu/status "
                        "proibido (status ausente = enabled no DT)")
        if INVENTED_RE.search(clean):
            errs.append(f"{what}: opp-hz/operating-points v1/"
                        "assigned-clock-rates inventado proibido")
    if re.search(r"&gpu\s*\{", strip_comments(gpu_text)):
        errs.append("gpu-dtsi: override &gpu dentro da definicao proibido")
    # Redefinicao sem label (gpu@13000000 irmao, que o dtc funde com a
    # definicao rotulada) e override por path-ref (&{/soc/gpu@...} ou
    # &{/soc} { gpu@... }) escapavam: so &gpu e o rodin eram varridos,
    # entao um segundo status="okay" no proprio dtsi passava sem
    # providers. A definicao rotulada e a unica mencao permitida.
    clean_gpu = strip_comments(gpu_text)
    if clean_gpu.count("gpu@13000000") != 1:
        errs.append("gpu-dtsi: gpu@13000000 deve aparecer so na "
                    "definicao rotulada (redefinicao/path-ref proibido)")
    if re.search(r"&\s*\{", clean_gpu):
        errs.append("gpu-dtsi: override por path-ref &{...} proibido")
    if "gpu@13000000" in strip_comments(rodin_text):
        errs.append("rodin-dts: redefinicao gpu@13000000 proibida "
                    "(so override &gpu)")
    for name, text in (extra_texts or {}).items():
        clean = strip_comments(text)
        if GPU_REF_RE.search(clean) or DELETE_RE.search(clean):
            errs.append(f"{name}: referencia ao no GPU fora de "
                        "mt6899-gpu.dtsi/rodin (flip escondido?)")
    if soc_text is not None:
        clean_soc = strip_comments(soc_text)
        if GPU_REF_RE.search(clean_soc) or DELETE_RE.search(clean_soc):
            errs.append("soc-dtsi: referencia direta ao no GPU proibida "
                        "(so o #include de mt6899-gpu.dtsi)")
        for what, text, inc in (
                ("soc-dtsi", soc_text, "mt6899-gpu.dtsi"),
                ("rodin-dts", rodin_text, "mt6899.dtsi")):
            n = len(re.findall(rf'#include\s+"{re.escape(inc)}"',
                               strip_comments(text)))
            if n != 1:
                errs.append(f"{what}: #include \"{inc}\" exatamente 1x "
                            f"(veio {n}; include-chain quebrada)")

    for what, text in (("gpu-dtsi", gpu_text),
                       ("rodin-dts", rodin_text)):
        check_includes(what, text, errs)
    if soc_text is not None:
        check_includes("soc-dtsi", soc_text, errs)
    for name, text in (extra_texts or {}).items():
        check_includes(name, text, errs)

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
        # Estrito: so os 6 grupos vendor, sem entrada crua extra.
        groups = [g.strip() for g in irqs.split(",")]
        found, types = [], []
        for group in groups:
            m = re.fullmatch(
                r"<\s*GIC_SPI\s+(\d+)\s+(\w+)\s*>", group)
            if not m:
                errs.append(f"gpu.interrupts: grupo invalido {group!r} "
                            "(so <GIC_SPI n IRQ_TYPE_LEVEL_HIGH>)")
                continue
            found.append(int(m.group(1)))
            types.append(m.group(2))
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
    ap.add_argument("--soc-dtsi", default=str(dts / "mt6899.dtsi"))
    ap.add_argument("--dts-dir", default=str(dts),
                    help="pasta varrida atras de flip escondido")
    ap.add_argument("--defconfig", default=None,
                    help="default: rodin_defconfig do repo (ausente = FAIL)")
    ap.add_argument("--fragment", default=None,
                    help="default: rodin-73-gpu-panthor.config (ausente = FAIL)")
    ap.add_argument("--seed", default=None,
                    help="default: seed-off.config do repo (ausente = FAIL)")
    ap.add_argument("--configs-dir", default=None,
                    help="default: arch/arm64/configs do repo "
                         "(ausente = FAIL); varre *.config")
    args = ap.parse_args(argv[1:])
    if args.binding is None:
        cand = (root / "Documentation/devicetree/bindings/gpu"
                / "mediatek,mt6899-mali.yaml")
        args.binding = str(cand) if cand.is_file() else None
    # Fail-closed: defconfig/fragmento/seed sao superficies pinadas
    # do repo; ausente nao e skip (pin Panthor/IOMMU sem prova).
    for attr, rel in (("defconfig", "arch/arm64/configs/rodin_defconfig"),
                      ("fragment", "arch/arm64/configs/"
                       "rodin-73-gpu-panthor.config"),
                      ("seed", "arch/arm64/configs/seed-off.config")):
        if getattr(args, attr) is None:
            cand = root / rel
            if not cand.is_file():
                print(f"FAIL {attr}: {rel} ausente (fail-closed, "
                      "nao skip)")
                return 2
            setattr(args, attr, str(cand))

    if args.configs_dir is None:
        cand = root / "arch/arm64/configs"
        if not cand.is_dir():
            print("FAIL configs-dir: arch/arm64/configs ausente "
                  "(fail-closed, nao skip)")
            return 2
        args.configs_dir = str(cand)

    def read(path):
        return Path(path).read_text(encoding="utf-8")

    try:
        gpu_text = read(args.gpu_dtsi)
        rodin_text = read(args.rodin_dts)
        binding_text = read(args.binding) if args.binding else None
        defconfig_text = (read(args.defconfig)
                          if args.defconfig else None)
        fragment_text = (read(args.fragment)
                         if args.fragment else None)
        seed_text = read(args.seed) if args.seed else None
        soc_text = read(args.soc_dtsi)
        known = {Path(p).resolve() for p in
                 (args.gpu_dtsi, args.rodin_dts, args.soc_dtsi)}
        fragments = {path.name: read(path) for path in
                     sorted(Path(args.configs_dir).glob("*.config"))}
        if not fragments:
            print("FAIL configs-dir: nenhum *.config (fail-closed)")
            return 2
        extras = {}
        for path in sorted(Path(args.dts_dir).glob("*.dts*")):
            if path.suffix not in (".dts", ".dtsi"):
                continue
            if path.resolve() in known:
                continue
            extras[path.name] = read(path)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL ilegivel ({exc.__class__.__name__})")
        return 2
    errs = validate(gpu_text, rodin_text, binding_text,
                    soc_text=soc_text, extra_texts=extras)
    if defconfig_text is not None:
        check_defconfig(defconfig_text, errs)
    if fragment_text is not None:
        check_defconfig(fragment_text, errs, label="fragment",
                        expected_map=EXPECTED_FRAGMENT)
    if seed_text is not None:
        check_defconfig(seed_text, errs, label="seed")
    check_config_fragments(fragments, errs)
    if errs:
        print("FAIL gpu-mali-mt6899 (NAO-FLASHABLE)")
        for e in errs:
            print(f"  - {e}")
        return 1
    print("PASS gpu-mali-mt6899 disabled/sem-provider (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
