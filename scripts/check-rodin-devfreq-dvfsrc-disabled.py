#!/usr/bin/env python3
"""Lane07 noite-0650: devfreq/DVFSRC/EMI MT6899 fail-closed (HW=0).

Lacuna fechada: PM_DEVFREQ=y + DEVFREQ_GOV_SIMPLE_ONDEMAND=m +
DEVFREQ_GOV_PASSIVE=y ja estao armados no defconfig (select de
DRM_PANTHOR=m), mas nao havia no DTS devfreq/DVFSRC, binding, nem
checker ligando DTS a provider: check-rodin-interconnect-disabled.py
so pina CONFIG_INTERCONNECT* e nao le DTS nenhum. Um no devfreq
status="okay" sem clock/regulator provider passava em tudo e o core
armado tentaria probe sem prova.

Regra: nos dvfsrc/emi-devfreq existem, disabled, sem reg/clocks/
supply/opp inventados; nenhum DTS mediatek tem interconnects= nem
no devfreq/dvfsrc/emi okay; pins off exatos em defconfig, seed-off
e fragmento; binding com status const disabled. Flip okay exige,
no minimo, clocks + regulator supply no no E provider
INTERCONNECT_MTK_DVFSRC_EMI ligado com fonte primaria + prova HW +
OK do Deivison -- este checker reprova qualquer okay hoje.
NAO-FLASHABLE: nada aqui autoriza flash/probe.

Lane07 noite-0912: reabertura por label (&dvfsrc/&emi_devfreq
{ ... }) em qualquer DTS mediatek escapava -- reg/clocks/
vcore-supply inventados via overlay passavam neste checker E no
binding (props permitidas p/ o flip futuro, status segue
disabled), pre-armando provider sem fonte primaria; governor/
polling-ms/operating-points(v1)/opp-table filho idem no checker
(so o dtbs-upstream pegaria). Agora: qualquer &label, essas
props e opp-table filho reprovam aqui, e o binding ganha allOf
(status disabled => sem reg/clocks/clock-names/vcore-supply).

Vigia-1833 lane4: a guarda so lia os 3 CONFIGS pinados, entao
CONFIG_DEVFREQ_*=[ym] (governor performance/userspace, provider
ARM_MEDIATEK_CCI_DEVFREQ, DTPM_DEVFREQ) em qualquer OUTRO fragmento
de arch/arm64/configs/ -- que o merge_config funde igual -- escapava
deste checker e do de interconnect (que so censa INTERCONNECT*).
validate() agora censa toda chave extra de configs (mesmo padrao do
censo ICC reposicao-1412/06), main() alimenta todos os fragmentos e
glob vazio e FAIL, nunca skip. Core armado legitimo em fragmento
extra (GOV_PASSIVE/PM_DEVFREQ_EVENT no power-failclosed) segue
ALLOWED_ON; linha com espaco a esquerda tambem casa (strip).

Lane 0214: reabertura por caminho &{/soc/dvfsrc} { status="okay"; }
-- sintaxe DTS valida que nao usa &label -- escapava da guarda de
label e fundia o flip/provider no DTB (so o binding pegaria, e
checker fail-open nao e gate). Agora qualquer referencia &{...}
a dvfsrc/emi-devfreq em DTS mediatek reprova aqui.

Lane 0270b: /delete-property/ status; dentro do no validado
apagava o status="disabled" no DTB (sem status = okay) e o
checker, que so lia a string, passava. Agora qualquer
/delete-property/ ou /delete-node/ dentro do bloco do no
dvfsrc/emi_devfreq reprova aqui.

Lane 0372: redefinicao por nome de no -- / { soc { dvfsrc {
status="okay"; }; }; } na board (ou em qualquer DTS mediatek)
funde com o no validado no DTB sem &label, sem &{caminho} e sem
compatible duplicado, e o checker passava com o DTB okay
(provado com dtc). Agora censo de definicoes de no dvfsrc/
emi-devfreq (com ou sem @unit, fora a trava &label da board):
exatamente 1x no fragmento, 0x em qualquer outro DTS; idem o
compatible citado (inclusive como 2a string da lista) e
target-path de overlay apontando p/ esses nos reprova.

Lane 0391: include p/ fora do censo -- #include "sub/flip.dtsi"
(ou "../flip.dtsi", absoluto, <...> ou macro) no fim da board
incluia fragmento que o glob mediatek/*.dts* nunca le, e o
&dvfsrc { status="okay"; } dele, expandido pelo cpp depois da
trava disabled, passava aqui (provado rc=0 + expansao cpp).
Agora todo #include//include/ em DTS mediatek so pode apontar
p/ arquivo .dts/.dtsi raso do mesmo diretorio (que o censo le)
ou header <dt-bindings/...h> sem ".."; qualquer outra forma
reprova.
"""
import argparse
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-devfreq-dvfsrc.dtsi"
BOARD = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
DTS_DIR = "arch/arm64/boot/dts/mediatek"
BINDING = ("Documentation/devicetree/bindings/devfreq/"
           "mediatek,mt6899-dvfsrc.yaml")
NODES = {  # label: compatible exato
    "dvfsrc": "mediatek,mt6899-dvfsrc",
    "emi_devfreq": "mediatek,mt6899-emi-devfreq",
}
OFF_PINS = (
    "ARM_MEDIATEK_CCI_DEVFREQ", "DEVFREQ_GOV_USERSPACE",
    "DEVFREQ_GOV_PERFORMANCE", "DEVFREQ_GOV_POWERSAVE",
    "DEVFREQ_THERMAL", "DTPM_DEVFREQ",
    "INTERCONNECT", "INTERCONNECT_MTK",
    "INTERCONNECT_MTK_DVFSRC_EMI",
)
# Core armado por select (panthor=m): estado exato documentado, nao
# pin off -- fingir off aqui esconderia o select. Sem no okay, core
# armado nao tem device para probe.
ARMED = ("CONFIG_PM_DEVFREQ=y", "CONFIG_DEVFREQ_GOV_SIMPLE_ONDEMAND=m",
         "CONFIG_DEVFREQ_GOV_PASSIVE=y")
CONFIGS = (
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-devfreq-dvfsrc.config",
)
ON = re.compile(r"^CONFIG_([A-Z0-9_]*(?:DEVFREQ|INTERCONNECT)"
                r"[A-Z0-9_]*)=[ym]$")
ALLOWED_ON = {"PM_DEVFREQ", "DEVFREQ_GOV_SIMPLE_ONDEMAND",
              "DEVFREQ_GOV_PASSIVE", "PM_DEVFREQ_EVENT"}
# Props de provider/governor/OPP proibidas no no disabled: sem
# fonte primaria, qualquer uma pre-arma o flip (governor/
# polling-ms sao a politica devfreq; operating-points v1 e
# required-opps sao a tabela OPP fora do operating-points-v2).
FORBIDDEN_PROPS = (
    "reg", "clocks", "clock-names", "operating-points",
    "operating-points-v2", "opp-table", "required-opps",
    "opp-supported-hw", "suspend-opp", "governor", "polling-ms",
    "upthreshold", "downdifferential", "interrupts",
    "power-domains", "resets", "iommus",
)


def strip_comments(text):
    # Lane0439: strip cego a string -- a = "//"; na mesma linha de
    # &dvfsrc { status = "okay"; }; apagava a reabertura do texto
    # censado e o checker passava com o DTB okay (provado dtc);
    # idem "/*" ... "*/" em strings. Comentario so fora de string;
    # string (com escape) e preservada p/ os pins de compatible/
    # status. String nao terminada consome o resto: os pins somem
    # e o checker reprova (fail-closed), como o dtc reprovaria.
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
        elif text.startswith("//", i):
            end = text.find("\n", i)
            i = n if end < 0 else end
        elif text[i] == '"':
            j = i + 1
            while j < n:
                if text[j] == "\\":
                    j += 2
                    continue
                j += 1
                if text[j - 1] == '"':
                    break
            out.append(text[i:j])
            i = j
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def node_block(text, label):
    """Bloco { ... } do no com esse label, ou None."""
    m = re.search(rf"\b{re.escape(label)}\s*:\s*[a-z0-9_-]+\s*\{{", text)
    if not m:
        return None
    depth, i = 0, m.end() - 1
    while i < len(text):
        if text[i] == "{":
            depth += 1
        elif text[i] == "}":
            depth -= 1
            if depth == 0:
                return text[m.end():i]
        i += 1
    return None


def validate(texts, dts_texts):
    """texts/dts_texts: caminho->texto (None=ausente). Lista de erros."""
    erros = []

    frag = texts.get(DTSI)
    if frag is None:
        erros.append(f"{DTSI}: ausente")
    else:
        clean = strip_comments(frag)
        for label, compat in NODES.items():
            block = node_block(clean, label)
            if block is None:
                erros.append(f"{DTSI}: no {label} ausente")
                continue
            if f'compatible = "{compat}"' not in block:
                erros.append(f"{DTSI}: {label} compatible != {compat}")
            st = re.search(r'status\s*=\s*"([^"]+)"', block)
            if not st:
                erros.append(f"{DTSI}: {label} sem status explicito")
            elif st.group(1) != "disabled":
                # Mutacao-alvo: okay sem provider reprova nomeando o
                # que falta; com clocks+supply ainda reprova, pois
                # provider DVFSRC/EMI nao esta ligado/provado.
                falta = []
                if not re.search(r"\bclocks\s*=", block):
                    falta.append("clocks (clock provider)")
                if not re.search(r"[a-z0-9-]+-supply\s*=", block):
                    falta.append("*-supply (regulator provider)")
                detalhe = ("sem " + " e ".join(falta)) if falta else (
                    "com clocks/supply mas sem provider "
                    "INTERCONNECT_MTK_DVFSRC_EMI provado")
                erros.append(
                    f"{DTSI}: {label} status={st.group(1)} {detalhe}: "
                    "flip exige provider+prova HW+OK do Deivison")
            if re.search(r"/delete-(?:property|node)/\s*\S", block):
                erros.append(
                    f"{DTSI}: {label} /delete-*/ no bloco apaga "
                    "status/compatible do DTB (sem status = okay) "
                    "sem provider provado")
            for prop in FORBIDDEN_PROPS:
                if re.search(rf"\b{re.escape(prop)}\s*=", block):
                    erros.append(
                        f"{DTSI}: {label} {prop}= inventado sem fonte "
                        "primaria (no disabled nao descreve provider)")
            if re.search(r"[a-z0-9-]+-supply\s*=", block):
                erros.append(f"{DTSI}: {label} *-supply inventado")
            if re.search(r"\bopp-table\s*\{", block) or \
                    '"operating-points-v2"' in block:
                erros.append(
                    f"{DTSI}: {label} opp-table filho inventado "
                    "sem fonte primaria")

    board = texts.get(BOARD)
    if board is None:
        erros.append(f"{BOARD}: ausente")
    elif board.count('#include "mt6899-devfreq-dvfsrc.dtsi"') != 1:
        erros.append(f"{BOARD}: include devfreq-dvfsrc != 1x "
                     "(fragmento fora do DTB nao e validado)")

    for caminho, texto in sorted(dts_texts.items()):
        if texto is None:
            continue
        clean = strip_comments(texto)
        # Lane 0391: include p/ fora do censo (sub/, ../, absoluto,
        # <...> ou macro) traz fragmento que o glob nao le e que o
        # cpp expande depois da trava. So .dts/.dtsi raso do mesmo
        # diretorio (censado) ou <dt-bindings/...h> sem "..".
        for inc in re.finditer(
                r"^\s*(?:#\s*include|/include/)\s*(.+?)\s*$",
                clean, flags=re.M):
            alvo = inc.group(1)
            if re.fullmatch(
                    r'"[A-Za-z0-9_][A-Za-z0-9_.-]*\.dtsi?"', alvo):
                continue
            if ".." not in alvo and re.fullmatch(
                    r"<dt-bindings/[A-Za-z0-9_./-]+\.h>", alvo):
                continue
            erros.append(
                f"{caminho}: include fora do censo {alvo} "
                "(fragmento nao lido pode flipar dvfsrc/"
                "emi-devfreq apos a trava)")
        if re.search(r"\binterconnects\s*=", clean):
            erros.append(f"{caminho}: interconnects= sem provider "
                         "ICC MT6899 (path impossivel)")
        # Reabertura por label: &dvfsrc { reg/clocks/status... }
        # fora (ou dentro) do fragmento fundiria no DTB sem passar
        # pelo bloco validado acima. Nenhum consumidor legitimo
        # referencia esses labels hoje (interconnects ja reprova).
        # Excecao estreita lanes-1856 lane05: na board, exatamente
        # 1x por label o re-disable redundante e nada mais:
        # &label { status = "disabled"; }; Qualquer outra forma
        # (okay, prop extra, duplicado, outro arquivo) reprova,
        # e a trava passa a ser obrigatoria (remover reprova).
        for label in NODES:
            resto = clean
            if caminho == BOARD:
                trava = (rf"&{re.escape(label)}\s*\{{\s*"
                         r'status\s*=\s*"disabled"\s*;\s*\}\s*;')
                achados = re.findall(trava, clean)
                if len(achados) != 1:
                    erros.append(
                        f"{caminho}: trava &{label} disabled "
                        f"x{len(achados)} (exige exatamente 1x "
                        "lanes-1856 lane05)")
                resto = re.sub(trava, "", clean)
            if re.search(rf"&{re.escape(label)}\b", resto):
                erros.append(
                    f"{caminho}: referencia &{label} (overlay/"
                    "reabertura) sem provider provado")
        # Reabertura por caminho (lane 0214): &{/soc/dvfsrc} {...}
        # nao casa a guarda &label acima. Nenhum consumidor
        # legitimo referencia esses nos por caminho hoje.
        if re.search(r"&\s*\{[^}]*\b(?:dvfsrc|emi[-_]devfreq)\b",
                     clean):
            erros.append(
                f"{caminho}: referencia por caminho &{{...}} a "
                "dvfsrc/emi-devfreq (reabertura) sem provider "
                "provado")
        # Censo lane 0372: redefinicao por nome de no funde com
        # o no validado sem &label/&{caminho}/compatible. So a
        # definicao rotulada do fragmento pode existir (1x por
        # no, com ou sem @unit); a trava &label da board nao e
        # definicao (precedida de &) e ja e censada acima.
        for nome in ("dvfsrc", "emi-devfreq"):
            defs = len(re.findall(
                rf"(?<![&\w-]){re.escape(nome)}"
                r"(?:@[0-9a-fA-F,]+)?\s*\{", clean))
            esperado = 1 if caminho == DTSI else 0
            if defs != esperado:
                erros.append(
                    f"{caminho}: definicoes do no {nome} x{defs} "
                    f"(esperado x{esperado}; redefinicao por nome "
                    "funde status/provider no DTB)")
        # Compatible citado em qualquer posicao da lista (nao so
        # logo apos compatible =): 1x por no no fragmento, 0x
        # fora dele -- no @unit duplicado dentro do fragmento
        # tambem reprova.
        for compat in NODES.values():
            citacoes = clean.count(f'"{compat}"')
            esperado = 1 if caminho == DTSI else 0
            if citacoes != esperado:
                erros.append(
                    f"{caminho}: compatible {compat} x{citacoes} "
                    f"(esperado x{esperado})")
        # Overlay por target-path tambem reabre sem &label.
        if re.search(r'target-path\s*=\s*"[^"]*'
                     r'\b(?:dvfsrc|emi-devfreq)\b', clean):
            erros.append(
                f"{caminho}: target-path p/ dvfsrc/emi-devfreq "
                "(overlay) sem provider provado")

    binding = texts.get(BINDING)
    if binding is None:
        erros.append(f"{BINDING}: ausente")
    else:
        for needle in ("mediatek,mt6899-dvfsrc",
                       "mediatek,mt6899-emi-devfreq",
                       "const: disabled", "clocks:", "vcore-supply:",
                       "allOf:"):
            if needle not in binding:
                erros.append(f"{BINDING}: falta {needle!r}")

    for caminho in CONFIGS:
        texto = texts.get(caminho)
        if texto is None:
            erros.append(f"{caminho}: ausente")
            continue
        linhas = texto.splitlines()
        for sym in OFF_PINS:
            pin = f"# CONFIG_{sym} is not set"
            if linhas.count(pin) != 1:
                erros.append(f"{caminho}: pin exato {pin!r} "
                             f"x{linhas.count(pin)}")
        for linha in linhas:
            m = ON.match(linha.strip())
            if m and m.group(1) not in ALLOWED_ON:
                erros.append(f"{caminho}: ligado sem prova {linha.strip()}")
    # Censo vigia-1833 lane4: fragmento extra fundido pelo
    # merge_config nao religa devfreq/interconnect em silencio.
    for caminho, texto in sorted(texts.items()):
        if not caminho.startswith("arch/arm64/configs/") \
                or caminho in CONFIGS:
            continue
        if texto is None:
            erros.append(f"{caminho}: ausente")
            continue
        for linha in texto.splitlines():
            m = ON.match(linha.strip())
            if m and m.group(1) not in ALLOWED_ON:
                erros.append(f"{caminho}: ligado sem prova "
                             f"{linha.strip()} (fragmento extra)")
    for caminho in CONFIGS[:2]:  # defconfig + seed: core armado exato
        texto = texts.get(caminho)
        if texto is None:
            continue
        linhas = texto.splitlines()
        for linha in ARMED:
            if linhas.count(linha) != 1:
                erros.append(f"{caminho}: core armado {linha!r} "
                             f"x{linhas.count(linha)} (select panthor)")
    return erros


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    texts = {}
    for caminho in (DTSI, BOARD, BINDING) + CONFIGS:
        p = root / caminho
        texts[caminho] = p.read_text() if p.is_file() else None
    dts_texts = {}
    dts_dir = root / DTS_DIR
    if dts_dir.is_dir():
        for p in sorted(dts_dir.glob("*.dts*")):
            dts_texts[f"{DTS_DIR}/{p.name}"] = p.read_text()
    extras = sorted(p for p in (root / "arch/arm64/configs").glob("*")
                    if p.is_file()
                    and f"arch/arm64/configs/{p.name}" not in CONFIGS)
    erros = []
    if not extras:
        erros.append("nenhum fragmento extra em arch/arm64/configs "
                     "(censo vazio nao e PASS)")
    for p in extras:
        texts[f"arch/arm64/configs/{p.name}"] = p.read_text()
    erros += validate(texts, dts_texts)
    for e in erros:
        print(f"FAIL devfreq-dvfsrc: {e}", file=sys.stderr)
    if erros:
        return 1
    print(f"PASS devfreq-dvfsrc disabled nos={len(NODES)} "
          f"pins={len(OFF_PINS)} configs={len(CONFIGS)} "
          f"extras={len(extras)} HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
