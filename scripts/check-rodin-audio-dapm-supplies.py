#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Checker fail-closed: superficie DAPM/widgets + supplies/clocks audio.

Lane reposicao-1640/07 (kernel 7.3, HEAD 60128d7, NAO-FLASHABLE,
HW=0/190, zero playback/DL0).  Angulo novo, sem repetir audio/AFE/
compatible/routing-graph: os checkers existentes banem registro
ASoC (snd_soc_register/devm_snd_soc/snd_card/dai_link) mas NENHUM
bania a superficie DAPM em si -- check-rodin-audio-mt6368-aw882xx.py
FORBIDDEN_DRIVER, check-rodin-audio-mt6363-machine.py FORBIDDEN e
check-rodin-audio-afe-driver.py FORBIDDEN nao tem dapm/kcontrol/
component_driver/widget.  Um array morto
  SND_SOC_DAPM_SUPPLY("VAUD18", ...) + snd_soc_dapm_route p/ o
  alto-falante + struct snd_soc_component_driver{.dapm_widgets,
  .dapm_routes, .controls}
nos 4 skeletons passava verde em todos os gates, a um
snd_soc_register de armar a rota.  Idem no DTS: audio-routing e
banido pelo routing-graph, mas widget/dapm nao eram tokens.

Segundo eixo, supplies/clocks DTS<->driver (assimetria pinada):
  * os 3 skeletons inspecionam dai-link/audio-routing so p/
    recusar (has_dai_link/has_audio_routing, existencia via
    device_property_present, nunca aquisicao/registro/rota);
  * 'dapm' so aparece como recusa: RODIN_AUDIO_OP_DAPM_POWER
    (gate que nunca sucede) + rotulo dapm=%d no dev_warn dos
    codec/machine, e enum/case no header compartilhado --
    contagens exatas por arquivo, residuo dapm (widget/rota/
    controle reais) reprova;
  * codec MT6368 inspeciona vaud18-supply, NAO clocks
    (rodin-mt6368-codec.c:38);
  * machine MT6363 inspeciona clocks, NAO supply nenhum
    (rodin-mt6899-mt6363.c:34) -- MT6363 e o PMIC principal e
    NAO tem rail vaud (mt6899-mt6363.dtsi: zero vaud);
  * amp AW882xx inspeciona vbat-supply, NAO clocks/reset;
  * AFE inspeciona clocks/power-domains/dmas/pinctrl-0, sem supply.
  Mudar qualquer lado (ex.: codec ganhar clocks, machine ganhar
  vaud18-supply) e lane revisada propria, nao edicao silenciosa:
  "fatos completos" de cada probe tem definicao exata aqui.
  * O rail e mt6368_vaud18 (mt6899.dtsi, second-pmic@5), unico,
    sem regulator-always-on, sem consumidor: zero &mt6368_vaud18
    e zero vaud*-supply em todo mt6899*.dts/.dtsi, e nenhum
    mt6363_vaud inventado.  A definicao do no vaud18 e unica em
    todos os mt6899*.dts/.dtsi: reabrir sem label
    (&mt6368 { regulators { vaud18 { regulator-always-on; }; }; })
    funde no mesmo no no dtc e ligaria o rail sem tocar o label,
    o bloco pinado nem &mt6368_vaud18 -- reprova.  Fiar o supply
    exige, numa mudanca revisada: constraint de board provada do
    vendor (hoje so vio28/vibr tem, mt6899-rodin.dts),
    binding, dai-link e
    reautorizacao nominal do DL0.  Nunca um flip.

Lexico fail-closed (lote 0401): splice de linha (barra+newline,
fase 2 do cpp, C e DTS) e removido ANTES de varrer, e comentario
so e comentario fora de string/char literal -- "/*" ... "*/" em
strings nao esconde widget DAPM real entre elas, nem "//" em
string apaga o resto da linha.  Override/consumidor por caminho
tambem reprova: &{/.../vaud18} { regulator-always-on; } e
vdd-supply = <&{/.../vaud18}> nao tocam o label, nao definem
vaud18 { e nao usam vaud*-supply, mas fundem/ligam o mesmo rail;
idem path em string (alias) e /delete-node|property/ sobre vaud.

Usage: check-rodin-audio-dapm-supplies.py [--root <repo>] |
       --self-test (fixtures+mutantes em memoria, sem escrever)
Arquivos ausentes/vazios sao falha, nunca skip.
"""
import argparse
import re
import sys
from pathlib import Path

SOC = "sound/soc/mediatek/mt6899"
DRIVERS = {
    f"{SOC}/rodin-mt6368-codec.c": (
        ["reg", "vaud18-supply", "dai-link", "audio-routing"],
        "mediatek,afe-provider"),
    f"{SOC}/rodin-aw882xx-amp.c": (
        ["reg", "vbat-supply", "dai-link", "audio-routing"],
        "mediatek,codec-provider"),
    f"{SOC}/rodin-mt6899-mt6363.c": (
        ["reg", "clocks", "dai-link", "audio-routing"],
        "mediatek,audio-provider"),
}
AFE = f"{SOC}/mt6899-afe.c"
HEADERS = [f"{SOC}/rodin-mt6368-aw882xx.h",
           f"{SOC}/rodin-mt6899-mt6363.h", f"{SOC}/mt6899-afe.h"]
DTS_MAIN = "mt6899.dtsi"
DTS_MT6363 = "mt6899-mt6363.dtsi"
# Superficie DAPM/mixer/componente real: zero nos skeletons.
# snd_soc_ cobre register/component/dai de uma vez (fail-closed).
# 'dapm' nu NAO e token: a recusa nomeada (gate OP_DAPM_POWER +
# rotulo no warn) e inspecao/recusa, nao widget/rota. Ela e
# pinada por contagem exata por arquivo (ALLOWED_DAPM); qualquer
# outro 'dapm' (case-insensitive) no residuo reprova -- widget,
# rota, controle ou variavel de estado DAPM nao escapam.
DAPM_TOKENS = ("kcontrol", "component_driver",
               "snd_soc_", "SND_SOC_", "widget", ".controls",
               "mixer", "dapm_widget", "dapm_route", ".dapm")
ALLOWED_DAPM = {
    f"{SOC}/rodin-mt6368-codec.c":
        {"RODIN_AUDIO_OP_DAPM_POWER": 1, "dapm=%d": 1},
    f"{SOC}/rodin-aw882xx-amp.c": {},
    f"{SOC}/rodin-mt6899-mt6363.c":
        {"RODIN_AUDIO_OP_DAPM_POWER": 1, "dapm=%d": 1},
    f"{SOC}/mt6899-afe.c": {},
    f"{SOC}/rodin-mt6368-aw882xx.h":
        {"RODIN_AUDIO_OP_DAPM_POWER": 2},  # enum + case do gate
    f"{SOC}/rodin-mt6899-mt6363.h": {},
    f"{SOC}/mt6899-afe.h": {},
}
DTS_TOKENS = ("dapm", "widget", "audio-routing")


def strip_comments(text):
    # Splice (barra imediatamente antes do newline) some na fase 2
    # da traducao, antes de comentarios/tokens: da\<newline>pm e
    # dapm p/ o compilador/dtc, entao tem que ser dapm aqui tambem.
    text = re.sub(r"\\(?:\r\n|\n|\r)", "", text)
    # Comentario so fora de string/char literal.  Regex ingenua
    # tratava "/*" em string como abertura e apagava codigo real
    # (widget/rota) ate o proximo "*/", e "//" em string apagava
    # o resto da linha: fail-open.  Varredura com estado, conteudo
    # de literal preservado (props/provider/nomes sao pinados).
    out, i, n = [], 0, len(text)
    while i < n:
        c, nxt = text[i], text[i + 1:i + 2]
        if c == "/" and nxt == "*":
            end = text.find("*/", i + 2)
            if end < 0:  # nao terminou: nao esconder o resto
                out.append(text[i:])
                break
            out.append("".join(ch if ch == "\n" else " "
                               for ch in text[i:end + 2]))
            i = end + 2
        elif c == "/" and nxt == "/":
            end = text.find("\n", i)
            if end < 0:
                break
            out.append(" " * (end - i))
            i = end
        elif c in "\"'":
            j = i + 1
            while j < n and text[j] != c and text[j] != "\n":
                j += 2 if text[j] == "\\" else 1
            j = min(j + 1, n)
            out.append(text[i:j])
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


def check_texts(texts, dts):
    """texts: {rel: conteudo} drivers/headers; dts: {nome: conteudo}
    de TODOS os mt6899*.dts/.dtsi. -> [falhas]"""
    fails = []
    want = list(DRIVERS) + [AFE] + HEADERS
    for rel in want:
        if not texts.get(rel, "").strip():
            fails.append(f"{rel}: ausente ou vazio")
    for name in (DTS_MAIN, DTS_MT6363):
        if not dts.get(name, "").strip():
            fails.append(f"{name}: ausente ou vazio")
    if fails:
        return fails
    clean = {rel: strip_comments(texts[rel]) for rel in want}
    dclean = {n: strip_comments(t) for n, t in dts.items()}

    # 1. Zero superficie DAPM/widget/kcontrol/componente real.
    #    So a recusa nomeada (contagem exata) pode citar dapm;
    #    removida ela, residuo dapm qualquer reprova. Sumir a
    #    recusa tambem reprova (gate nao pode sair em silencio).
    for rel, text in clean.items():
        for tok in DAPM_TOKENS:
            if tok in text:
                fails.append(
                    f"{rel}: superficie DAPM/mixer proibida {tok!r} "
                    "(skeleton so inspeciona e recusa, HW=0; widget/"
                    "rota pronta e meio caminho p/ playback)")
        resid = text
        for tok, want_n in ALLOWED_DAPM.get(rel, {}).items():
            if text.count(tok) != want_n:
                fails.append(
                    f"{rel}: recusa DAPM {tok!r} x{text.count(tok)} "
                    f"!= {want_n} (inspecao/recusa pinada, HW=0)")
            resid = resid.replace(tok, " ")
        if "dapm" in resid.lower():
            fails.append(
                f"{rel}: 'dapm' fora da recusa nomeada "
                "(widget/rota/controle/estado DAPM proibidos, "
                "skeleton so inspeciona e recusa, HW=0)")

    # 2. Fatos supply/clock exatos por driver (assimetria pinada).
    for rel, (props, provider) in DRIVERS.items():
        got = re.findall(r'device_property_present\(dev, "([^"]+)"\)',
                         clean[rel])
        if got != props:
            fails.append(f"{rel}: props inspecionadas {got} != "
                         f"{props} (supply/clock fora da definicao "
                         "revisada de fatos completos)")
        if clean[rel].count(f'"{provider}"') != 1:
            fails.append(f"{rel}: provider {provider!r} != 1x")
    afe_props = re.findall(
        r'of_property_present\(dev->of_node, "([^"]+)"\)', clean[AFE])
    if afe_props != ["clocks", "power-domains", "dmas", "pinctrl-0"]:
        fails.append(f"{AFE}: props {afe_props} != clocks/power-"
                     "domains/dmas/pinctrl-0 (sem supply na AFE)")

    # 3. DTS: zero token DAPM/widget/audio-routing fora de comentario.
    for name, text in dclean.items():
        low = text.lower()
        for tok in DTS_TOKENS:
            if tok in low:
                fails.append(f"{name}: token {tok!r} proibido "
                             "(zero rota/widget de audio no DTS)")

    # 4. Rail VAUD: unico, do MT6368, sem always-on, sem consumidor.
    main = dclean[DTS_MAIN]
    if len(re.findall(r"\bmt6368_vaud18\s*:\s*vaud18\s*\{", main)) != 1:
        fails.append(f"{DTS_MAIN}: label mt6368_vaud18 != 1x exato")
    # No vaud18 unico em TODOS os DTS: uma segunda definicao sem
    # label sob o mesmo pai funde no no rotulado (semantica dtc) e
    # pode injetar regulator-always-on fora do bloco pinado acima,
    # sem &mt6368_vaud18 e sem vaud*-supply.  Fail-closed: != 1.
    vaud_nodes = sum(len(re.findall(r"\bvaud18(?:@[\w-]+)?\s*\{", t))
                     for t in dclean.values())
    if vaud_nodes != 1:
        fails.append(f"vaud18: definicoes do no x{vaud_nodes} != 1 "
                     "em mt6899*.dts/.dtsi (reabertura sem label "
                     "funde no rail e pode ligar always-on fora "
                     "do bloco pinado)")
    m = re.search(r"\bmt6368_vaud18\s*:\s*vaud18\s*\{([^{}]*)\}", main)
    if not m:
        fails.append(f"{DTS_MAIN}: bloco vaud18 nao parseavel")
    else:
        blk = m.group(1)
        for need in ('regulator-compatible = "VAUD18"',
                     'regulator-name = "mt6368_vaud18"'):
            if need not in blk:
                fails.append(f"{DTS_MAIN}: vaud18 sem {need}")
        if "regulator-always-on" in blk or "regulator-boot-on" in blk:
            fails.append(f"{DTS_MAIN}: vaud18 always/boot-on "
                         "(rail de audio ligado sem consumidor "
                         "revisado = proibido)")
    for name, text in dclean.items():
        if re.search(r"&mt6368_vaud18\b", text):
            fails.append(f"{name}: consumidor &mt6368_vaud18 fiado "
                         "(supply de codec sem binding/constraint/"
                         "reautorizacao DL0)")
        if re.search(r"\bvaud\w*-supply\b", text):
            fails.append(f"{name}: vaud*-supply fiado no DTS "
                         "(idem, zero consumidor hoje)")
        if "mt6363_vaud" in text:
            fails.append(f"{name}: mt6363_vaud inventado (vaud e do "
                         "MT6368 second-pmic, nao do MT6363)")
        # Override/consumidor por caminho: &{/.../vaud18} funde no
        # mesmo no sem tocar &mt6368_vaud18, sem definir vaud18 {
        # e sem vaud*-supply (ex.: regulator-always-on solto, ou
        # vdd-supply = <&{/.../vaud18}>).  Idem path em string
        # (alias p/ o rail) e /delete-*/ sobre vaud.
        if re.search(r"&\{[^}]*vaud", text, flags=re.I):
            fails.append(f"{name}: referencia por caminho a vaud "
                         "(&{/.../vaud18} funde/liga o rail fora do "
                         "label e do bloco pinado)")
        if re.search(r'"[^"\n]*/vaud[^"\n]*"', text, flags=re.I):
            fails.append(f"{name}: caminho em string p/ vaud "
                         "(alias/path p/ o rail fora do label)")
        if re.search(r"/delete-(?:node|property)/[^;{]*vaud",
                     text, flags=re.I):
            fails.append(f"{name}: /delete-*/ sobre vaud "
                         "(remocao/redefinicao fora do bloco pinado)")
    if "vaud" in dclean[DTS_MT6363].lower():
        fails.append(f"{DTS_MT6363}: vaud no PMIC principal "
                     "(rail de audio e mt6368_vaud18, nao MT6363)")
    return fails


def check(root):
    base = root / "tree" if (root / "tree" / SOC).is_dir() else root
    texts = {}
    for rel in list(DRIVERS) + [AFE] + HEADERS:
        p = base / rel
        texts[rel] = p.read_text(errors="strict") if p.is_file() else ""
    dtsdir = base / "arch/arm64/boot/dts/mediatek"
    dts = {}
    if dtsdir.is_dir():
        for f in sorted(dtsdir.glob("mt6899*.dts")) + \
                sorted(dtsdir.glob("mt6899*.dtsi")):
            dts[f.name] = f.read_text(errors="strict")
    return check_texts(texts, dts)


# --- self-test: fixtures minimas fieis ao HEAD + mutantes ----------
def _fixtures():
    texts = {}
    for rel, (props, provider) in DRIVERS.items():
        body = "".join(
            f'\tfacts.x = device_property_present(dev, "{p}");\n'
            for p in props)
        refusal = ""
        if rel.endswith(("rodin-mt6368-codec.c",
                         "rodin-mt6899-mt6363.c")):
            refusal = ('\tgate(RODIN_AUDIO_OP_DAPM_POWER, &facts);'
                       '\n\tdev_warn(dev, "dapm=%d\\n", ret);\n')
        texts[rel] = (f'/* skeleton */\nprovider = of_parse_phandle'
                      f'(n, "{provider}", 0);\n{body}{refusal}')
    texts[AFE] = "".join(
        f'\t.has = of_property_present(dev->of_node, "{p}"),\n'
        for p in ("clocks", "power-domains", "dmas", "pinctrl-0"))
    for rel in HEADERS:
        texts[rel] = "/* fail-closed policy, sem sucesso */\n"
    texts[f"{SOC}/rodin-mt6368-aw882xx.h"] += (
        "enum { RODIN_AUDIO_OP_DAPM_POWER };\n"
        "case RODIN_AUDIO_OP_DAPM_POWER: return -EOPNOTSUPP;\n")
    dts = {
        DTS_MAIN: ('mt6368_vaud18: vaud18 {\n'
                   '\tregulator-compatible = "VAUD18";\n'
                   '\tregulator-name = "mt6368_vaud18";\n'
                   '\tregulator-min-microvolt = <600000>;\n'
                   '\tregulator-max-microvolt = <2100000>;\n};\n'),
        DTS_MT6363: "mt6363: main-pmic@4 { status = \"disabled\"; };\n",
        "mt6899-audio-codec-amp.dtsi":
            'rodin_mt6368_codec: audio-codec-mt6368 {\n'
            '\tcompatible = "mediatek,mt6368-codec-rodin";\n'
            '\tstatus = "disabled";\n};\n',
        "mt6899-rodin.dts": '&sound { status = "disabled"; };\n',
    }
    return texts, dts


def self_test():
    texts, dts = _fixtures()
    cases = [("limpo", texts, dts, True)]

    def mut(name, fn):
        import copy
        t, d = copy.deepcopy(texts), copy.deepcopy(dts)
        fn(t, d)
        cases.append((name, t, d, False))

    codec = f"{SOC}/rodin-mt6368-codec.c"
    machine = f"{SOC}/rodin-mt6899-mt6363.c"
    mut("dapm-supply-widget-codec", lambda t, d: t.__setitem__(
        codec, t[codec] + 'static const struct snd_soc_dapm_widget '
        'w[] = { SND_SOC_DAPM_SUPPLY("VAUD18", 0, 0, 0, 0, 0) };\n'))
    mut("component-driver-rota-machine", lambda t, d: t.__setitem__(
        machine, t[machine] + 'static const struct '
        'snd_soc_component_driver c = { .dapm_routes = r };\n'))
    mut("kcontrol-afe", lambda t, d: t.__setitem__(
        AFE, t[AFE] + "static const struct snd_kcontrol_new k[];\n"))
    mut("codec-ganha-clocks", lambda t, d: t.__setitem__(
        codec, t[codec] + '\tfacts.c = device_property_present'
        '(dev, "clocks");\n'))
    mut("machine-ganha-vaud-supply", lambda t, d: t.__setitem__(
        machine, t[machine].replace('"clocks"', '"vaud18-supply"')))
    mut("vaud-supply-fiada-dtsi", lambda t, d: d.__setitem__(
        "mt6899-audio-codec-amp.dtsi",
        d["mt6899-audio-codec-amp.dtsi"].replace(
            'status = "disabled";',
            'vaud18-supply = <&mt6368_vaud18>;\n\tstatus = "disabled";')))
    mut("vaud-always-on", lambda t, d: d.__setitem__(
        DTS_MAIN, d[DTS_MAIN].replace(
            'regulator-name = "mt6368_vaud18";',
            'regulator-name = "mt6368_vaud18";\n\tregulator-always-on;')))
    mut("vaud18-reaberto-sem-label", lambda t, d: d.__setitem__(
        "mt6899-rodin.dts",
        d["mt6899-rodin.dts"] + "&mt6368 {\n\tregulators {\n\t\t"
        "vaud18 {\n\t\t\tregulator-always-on;\n\t\t};\n\t};\n};\n"))
    mut("mt6363-vaud-inventado", lambda t, d: d.__setitem__(
        DTS_MT6363, d[DTS_MT6363] + "mt6363_vaud18: vaud18 {};\n"))
    mut("audio-routing-sound", lambda t, d: d.__setitem__(
        "mt6899-rodin.dts",
        d["mt6899-rodin.dts"] + '&sound { audio-routing = "Spk", '
        '"VAUD18"; };\n'))
    mut("rota-dapm-codec", lambda t, d: t.__setitem__(
        codec, t[codec] + "static const struct snd_soc_dapm_route "
        "r[] = {};\n"))
    mut("dapm-estado-solto", lambda t, d: t.__setitem__(
        codec, t[codec] + "static int dapm_ready;\n"))
    mut("recusa-dapm-removida", lambda t, d: t.__setitem__(
        codec, t[codec].replace("RODIN_AUDIO_OP_DAPM_POWER",
                                "RODIN_AUDIO_OP_PLAYBACK")))
    mut("dai-link-inspecao-removida", lambda t, d: t.__setitem__(
        codec, t[codec].replace(
            '\tfacts.x = device_property_present(dev, "dai-link");\n',
            "")))
    mut("audio-routing-inspecao-removida", lambda t, d: t.__setitem__(
        machine, t[machine].replace(
            '\tfacts.x = device_property_present(dev, '
            '"audio-routing");\n', "")))
    mut("string-comentario-esconde-widget", lambda t, d:
        t.__setitem__(codec, t[codec] + 'const char *a = "/*";\n'
                      'static const struct snd_soc_dapm_widget w[] '
                      '= { SND_SOC_DAPM_SUPPLY("VAUD18", 0, 0, 0, '
                      '0, 0) };\nconst char *b = "*/";\n'))
    mut("string-barra-barra-esconde-dapm", lambda t, d:
        t.__setitem__(codec, t[codec] + 'const char *a = "//"; '
                      'static int dapm_ready;\n'))
    mut("splice-dapm", lambda t, d: t.__setitem__(
        codec, t[codec] + "static int da\\\npm_ready;\n"))
    mut("vaud18-override-por-caminho", lambda t, d: d.__setitem__(
        "mt6899-rodin.dts", d["mt6899-rodin.dts"] +
        "&{/soc/second-pmic@5/regulators/vaud18} "
        "{ regulator-always-on; };\n"))
    mut("vaud18-consumidor-por-caminho", lambda t, d: d.__setitem__(
        "mt6899-rodin.dts", d["mt6899-rodin.dts"] +
        "&sound { vdd-supply = "
        "<&{/soc/second-pmic@5/regulators/vaud18}>; };\n"))
    mut("arquivo-ausente", lambda t, d: t.__setitem__(codec, ""))

    bad = 0
    for name, t, d, ok in cases:
        fails = check_texts(t, d)
        passed = not fails
        status = "OK " if passed == ok else "ERRO"
        if passed != ok:
            bad += 1
        print(f"{status} {name}: esperado={'PASS' if ok else 'FAIL'} "
              f"obtido={'PASS' if passed else 'FAIL'}"
              + (f" ({fails[0]})" if fails else ""))
    print(f"self-test: {len(cases) - bad}/{len(cases)} casos corretos")
    return 1 if bad else 0


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    if args.self_test:
        return self_test()
    try:
        fails = check(Path(args.root))
    except Exception as exc:  # fail-closed
        print(f"FAIL: audio-dapm-supplies check error: {exc}",
              file=sys.stderr)
        return 1
    for f in fails:
        print(f"FAIL: {f}", file=sys.stderr)
    if fails:
        return 1
    print("OK: audio DAPM so recusa nomeada, widgets/rotas zero, "
          "supplies/clocks/dai-link/audio-routing exatos, "
          "vaud18 MT6368 sem consumidor (HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
