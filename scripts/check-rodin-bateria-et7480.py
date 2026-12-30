#!/usr/bin/env python3
"""Checker fail-closed bateria/fuel-gauge + ET7480 (rodin).

Valida fonte real: gate chamado no probe com estado HW medido
(ET7480/psy ausentes), escrita de carga -EPERM por construcao,
SOC so diagnostico com sanidade, nenhum compatible inventado,
nenhum flip okay, nenhuma atuacao (barramento/psy/set_property).
Uso: check-rodin-bateria-et7480.py [raiz]

Endurecido (lote 0334): needles so contam em codigo (comentario
nao mascara), string nao mascara atuacao, corpo do gate/escritas
exato, sem include/define/undef fora da allowlist, DTSI parseado
por no (sem status = enabled por padrao reprova; sem
/delete-property/, merge por label/path ou compatible extra),
Kconfig default n e Makefile so via CONFIG.
Endurecido (lote 0375): defines do gate em allowlist exata
(redefinir RODIN_BAT_* p/ 0, inclusive via digrafo %:, reprova).
Endurecido (lote 0399): splice (barra+newline) e digrafos
%:/%:%: normalizados antes de qualquer checagem (driver com
%:undef/%:define ENODEV/EPERM/EOPNOTSUPP 0, ou o mesmo via
splice, fazia gate/escrita retornarem 0 com PASS); campos do
probe lidos sem strings e com espaco apos o ponto (inicializador
posicional otimista + designadores falsos em string reprova),
node_available exato de of_device_is_available().
Endurecido (lote 0427): corpo do probe exato e definicao
unica de probe/gate/escritas/SOC (chamar o gate ignorando
ret e retornando 0, ou corpo exato morto em #if 0 com
segunda definicao real, passava com PASS).
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
    pathlib.Path(__file__).resolve().parents[1]
GATE = "drivers/power/supply/rodin-battery-gate.h"
DRV = "drivers/power/supply/rodin-battery-diag.c"
KCFG = "drivers/power/supply/Kconfig.rodin-battery-diag"
MK = "drivers/power/supply/Makefile.rodin-battery-diag"
DOC = "docs/power/rodin-bateria-et7480-fuelgauge.md"
DTSI = "arch/arm64/boot/dts/mediatek/mt6899-charger-battery.dtsi"


def fail(msg):
    print(f"FAIL bateria-et7480: {msg}")
    sys.exit(1)


def read(rel):
    p = ROOT / rel
    if not p.is_file():
        fail(f"ausente {rel}")
    return p.read_text()


def strip_c(src, blank_strings=False):
    """Remove comentarios respeitando strings/chars (C e DTS).

    Sem isso, '/*' ou '//' dentro de string apagava o resto e
    escondia atuacao/flip; e needle em comentario contava.
    Fases 1-2 do pre-processador primeiro: splice barra+newline
    some (escondia #define e partia needles) e digrafos %:/# e
    %:%:/## viram a forma canonica p/ todas as checagens.
    """
    src = re.sub(r"\\[ \t]*\r?\n", "", src)
    out, i, n = [], 0, len(src)
    while i < n:
        c, nxt = src[i], src[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "*":
            j = src.find("*/", i + 2)
            if j < 0:
                fail("comentario /* sem fechar")
            out.append(" ")
            i = j + 2
        elif c == "/" and nxt == "/":
            j = src.find("\n", i)
            i = n if j < 0 else j
        elif c in "\"'":
            j = i + 1
            while j < n and src[j] != c:
                j += 2 if src[j] == "\\" else 1
            if j >= n:
                fail("string/char sem fechar")
            out.append('""' if blank_strings and c == '"' else src[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out).replace("%:%:", "##").replace("%:", "#")


def norm(src):
    return re.sub(r"\s+", "", src)


def fn_body(code, name):
    """Corpo balanceado de name(...) { ... } em codigo sem comentarios."""
    m = re.search(rf"\b{name}\s*\(([^)]*)\)\s*\{{", code)
    if not m:
        fail(f"funcao ausente: {name}")
    depth, i = 1, m.end()
    while i < len(code) and depth:
        depth += {"{": 1, "}": -1}.get(code[i], 0)
        i += 1
    if depth:
        fail(f"chaves desbalanceadas: {name}")
    return m.group(1), code[m.end():i - 1]


def dts_nodes(code):
    """[(nome, [(prop, valor), ...]), ...] so props diretas do no."""
    nodes, stack, buf = [], [], ""
    i = 0
    while i < len(code):
        c = code[i]
        if c == '"':  # string inteira, ';'/'{' dentro nao delimita
            j = code.find('"', i + 1)
            if j < 0:
                fail("string DTS sem fechar")
            buf += code[i:j + 1]
            i = j + 1
            continue
        if c == "{":
            node = (buf.strip(), [])
            nodes.append(node)
            stack.append(node)
            buf = ""
        elif c == "}":
            if not stack:
                fail("DTSI: } sem {")
            stack.pop()
            buf = ""
        elif c == ";":
            stmt = buf.strip()
            if stmt and "=" in stmt and stack:
                prop, _, val = stmt.partition("=")
                stack[-1][1].append((prop.strip(), val.strip()))
            elif stmt and stack:
                stack[-1][1].append((stmt, ""))
            buf = ""
        else:
            buf += c
        i += 1
    if stack:
        fail("DTSI: { sem fechar")
    return nodes


def main():
    gate, drv, kcfg, mk, doc = (read(GATE), read(DRV), read(KCFG),
                                read(MK), read(DOC))
    # Codigo de verdade: comentario nao conta nem mascara.
    gcode, dcode = strip_c(gate), strip_c(drv)
    dblank = strip_c(drv, True)
    code = strip_c(gate, True) + "\n" + dblank

    # Includes/defines: allowlist exata (include nao escaneado,
    # macro de compatible e #undef/redefine de errno reprovam).
    inc = re.findall(r'#\s*include\s*[<"]([^>"]+)[>"]', dcode)
    if inc != ["linux/err.h", "linux/module.h", "linux/of.h",
               "linux/platform_device.h", "rodin-battery-gate.h"]:
        fail(f"includes do driver fora da allowlist: {inc}")
    if re.search(r"#\s*(include|undef)\b", gcode) or \
            re.search(r"#\s*(define|undef)\b", dcode):
        fail("include/undef/define proibido no gate/driver")
    if "##" in code:
        fail("token-pasting ## proibido")
    # Defines do gate: allowlist exata (multiset). Contar so os
    # legitimos deixava passar redefinicao posterior p/ 0, que
    # faz gate/escrita retornarem 0; %: e digrafo de # em C.
    defines = sorted(re.sub(r"\s+", " ", d.strip()) for d in
                     re.findall(r"^\s*(?:#|%:)\s*define\s+(.+)$",
                                gcode, re.M))
    if defines != sorted([
            "RODIN_BATTERY_GATE_H",
            "RODIN_BAT_ENODEV 19", "RODIN_BAT_ENODEV ENODEV",
            "RODIN_BAT_EPERM 1", "RODIN_BAT_EPERM EPERM",
            "RODIN_BAT_EOPNOTSUPP 95", "RODIN_BAT_EOPNOTSUPP EOPNOTSUPP",
            "RODIN_BAT_ERANGE 34", "RODIN_BAT_ERANGE ERANGE",
            "RODIN_BAT_ENODATA 61", "RODIN_BAT_ENODATA ENODATA",
            "RODIN_BAT_EINVAL 22", "RODIN_BAT_EINVAL EINVAL",
            "RODIN_BAT_SOC_MIN_PCT 0", "RODIN_BAT_SOC_MAX_PCT 100",
            "RODIN_BAT_SOC_MAX_AGE_MS 60000"]):
        fail(f"defines do gate fora da allowlist exata: {defines}")
    for name, val in (("ENODEV", 19), ("EPERM", 1), ("EOPNOTSUPP", 95),
                      ("ERANGE", 34), ("ENODATA", 61), ("EINVAL", 22)):
        hits = re.findall(rf"#define RODIN_BAT_{name} (?:{val}|{name})\b",
                          gcode)
        if len(hits) != 2:
            fail(f"RODIN_BAT_{name} redefinido/alterado: {hits}")

    # Probe chama o gate com o estado medido, sem otimismo:
    # cada campo exatamente uma vez, = 0, struct const. Lido sem
    # strings (designador falso em string nao mascara inicializador
    # posicional otimista) e com espaco livre apos o ponto.
    if "rodin_battery_gate(&in)" not in dblank or \
            not re.search(r"const\s+struct\s+rodin_battery_gate_in\s+in\b",
                          dblank):
        fail("probe sem gate/const")
    node = re.findall(r"\.\s*node_available\s*=\s*([^,}}]+)", dblank)
    if [norm(v) for v in node] != \
            ["of_device_is_available(pdev->dev.of_node)"]:
        fail(f"probe .node_available divergente: {node}")
    for field in ("et7480_present", "fuel_gauge_psy_present",
                  "limits_validated"):
        vals = re.findall(rf"\.\s*{field}\s*=\s*([^,}}]+)", dblank)
        if [v.strip() for v in vals] != ["0"]:
            fail(f"probe .{field} != [0]: {vals}")
    if re.search(r"\bin\s*\.\s*\w+\s*=", dblank):
        fail("probe reatribui campo do gate")

    # Corpo do probe exato: chamar o gate nao basta -- ignorar
    # ret e retornar 0 ligava o driver com PASS. Definicao
    # unica: corpo exato morto em #if 0 + segunda definicao
    # real enganava o fn_body (primeira ocorrencia).
    for name, src in (("rodin_battery_probe", dblank),
                      ("rodin_battery_gate", gcode),
                      ("rodin_battery_write_charge_current_ua", gcode),
                      ("rodin_battery_write_charge_voltage_uv", gcode),
                      ("rodin_battery_write_charge_enable", gcode),
                      ("rodin_battery_soc_diag", gcode)):
        if len(re.findall(rf"\b{name}\s*\([^)]*\)\s*\{{", src)) != 1:
            fail(f"definicao nao-unica: {name}")
    _, pbody = fn_body(dblank, "rodin_battery_probe")
    if norm(pbody) != ("conststructrodin_battery_gate_inin={"
                       ".node_available=of_device_is_available"
                       "(pdev->dev.of_node),.et7480_present=0,"
                       ".fuel_gauge_psy_present=0,"
                       ".limits_validated=0,};"
                       "intret=rodin_battery_gate(&in);"
                       "if(ret){dev_err(&pdev->dev,\"\",ret);"
                       "returnret;}return-EOPNOTSUPP;"):
        fail("corpo do probe divergente do fail-closed")

    # Gate: corpo exato, sem return 0 antecipado nem condicao morta.
    _, body = fn_body(gcode, "rodin_battery_gate")
    if norm(body) != ("if(!in||!in->node_available)"
                      "return-RODIN_BAT_ENODEV;"
                      "if(!in->et7480_present)return-RODIN_BAT_ENODEV;"
                      "if(!in->fuel_gauge_psy_present)"
                      "return-RODIN_BAT_ENODEV;"
                      "if(!in->limits_validated)"
                      "return-RODIN_BAT_EOPNOTSUPP;return0;"):
        fail("corpo do gate divergente do fail-closed")

    # Escrita de carga: -EPERM por construcao, corpo exato
    # (return 0x0 / condicional / sucesso disfarcado reprova).
    for fn in ("rodin_battery_write_charge_current_ua",
               "rodin_battery_write_charge_voltage_uv",
               "rodin_battery_write_charge_enable"):
        params, body = fn_body(gcode, fn)
        param = params.strip().split()[-1].lstrip("*")
        if norm(body) != f"(void){param};return-RODIN_BAT_EPERM;":
            fail(f"{fn} corpo divergente de -EPERM exato")

    # SOC diagnostico: limites exatos (1000 nao passa por prefixo)
    # e checagens de faixa/frescor presentes no codigo.
    for name, val in (("RODIN_BAT_SOC_MIN_PCT", 0),
                      ("RODIN_BAT_SOC_MAX_PCT", 100),
                      ("RODIN_BAT_SOC_MAX_AGE_MS", 60000)):
        if not re.search(rf"^#define {name} {val}$", gcode, re.M):
            fail(f"{name} != {val}")
    gnorm = norm(gcode)
    for needle in ("age_ms<0||age_ms>RODIN_BAT_SOC_MAX_AGE_MS",
                   "soc_pct<RODIN_BAT_SOC_MIN_PCT",
                   "soc_pct>RODIN_BAT_SOC_MAX_PCT",
                   "return-RODIN_BAT_ERANGE", "return-RODIN_BAT_ENODATA"):
        if needle not in gnorm:
            fail(f"SOC sem {needle!r}")

    # Nenhuma atuacao no driver/gate (strings apagadas, lista
    # inclui barramento/regmap/gpio/regulator alem do basico).
    for bad in ("power_supply_register", "power_supply_changed",
                "set_property", "regmap_write", "regmap_update_bits",
                "regmap_read", "i2c_transfer", "i2c_smbus_write",
                "i2c_master_send", "gpio_set_value", "gpiod_set_value",
                "regulator_enable", "regulator_set_voltage",
                "monitored-battery", "constant-charge-current",
                "constant-charge-voltage", "MODULE_ALIAS"):
        if bad in code:
            fail(f"atuacao proibida: {bad}")

    # Compatible: so o existente, literal (macro reprova);
    # nenhum ET7480 inventado.
    compats = re.findall(r'\.\s*compatible\s*=\s*"([^"]+)"', dcode)
    if compats != ["mediatek,mt6375-gauge"]:
        fail(f"compatibles inesperados: {compats}")
    if re.search(r"\.\s*compatible\s*=\s*[^\"\s]", dcode):
        fail("compatible nao-literal (macro)")
    if re.search(r'\.compatible\s*=\s*"[^"]*et7480[^"]*"', dcode, re.I):
        fail("compatible ET7480 inventado")

    # Flip em codigo: "ok" e "okay" habilitam no DT; espacamento livre.
    if re.search(r'status\s*=\s*"(?:ok|okay)"', gcode + dcode):
        fail("flip status ok/okay no driver/gate")

    # DTSI real parseado por no: gauge/charger/pumps seguem
    # disabled (sem status = enabled por padrao, reprova), sem
    # delete-*, sem merge por label/path, sem include, sem prop
    # duplicada e sem compatible fora da allowlist.
    dtsi = strip_c(read(DTSI))
    for bad in ("/delete-property/", "/delete-node/", "/include/",
                "#include", "&{"):
        if bad in dtsi:
            fail(f"DTSI com {bad}")
    refs = re.findall(r"&(\w+)\s*\{", dtsi)
    if refs != ["i2c5", "i2c10"]:
        fail(f"DTSI merges por label fora de i2c5/i2c10: {refs}")
    allow = ["mediatek,mt6375", "mediatek,mt6375-chg",
             "mediatek,mt6375-gauge", "sc,sc858x-standalone",
             "ti,bq25985", "ti,bq28z610"]
    seen = []
    for name, props in dts_nodes(dtsi):
        names = [p for p, _ in props]
        if len(names) != len(set(names)):
            fail(f"DTSI prop duplicada em {name!r}: {names}")
        status = [v for p, v in props if p == "status"]
        if name in ("&i2c5", "&i2c10"):
            if status not in ([], ['"disabled"']):
                fail(f"DTSI barramento {name} status={status}")
        elif status != ['"disabled"']:
            fail(f"DTSI no {name!r} sem status disabled unico: {status}")
        for p, v in props:
            if p == "compatible":
                seen += re.findall(r'"([^"]+)"', v)
    if sorted(seen) != allow:
        fail(f"DTSI compatibles fora da allowlist: {sorted(seen)}")

    # Kconfig/Makefile fragmentos coerentes, simbolo desligado:
    # default n exato (sem select/imply) e obj so via CONFIG.
    kcode = "\n".join(l for l in kcfg.splitlines()
                      if not l.lstrip().startswith("#"))
    if "config BATTERY_RODIN_DIAG" not in kcode or \
            len(re.findall(r"^\s*default n$", kcode, re.M)) != 1 or \
            re.search(r"^\s*(default [ym]|select|imply|def_bool|"
                      r"def_tristate)\b", kcode, re.M):
        fail("Kconfig sem default n exato / com select")
    mlines = [re.sub(r"\s+", " ", l.strip()) for l in mk.splitlines()
              if l.strip() and not l.lstrip().startswith("#")]
    if mlines != ["obj-$(CONFIG_BATTERY_RODIN_DIAG) += "
                  "rodin-battery-diag.o"]:
        fail(f"Makefile divergente: {mlines}")

    # Doc registra diagnostico HW e travas.
    for needle in ("can't find et7480 charger", "NAO-FLASHABLE",
                   "-EPERM", "ti,bq28z610"):
        if needle not in doc:
            fail(f"doc sem {needle!r}")
    print("PASS bateria-et7480 fail-closed NAO-FLASHABLE")


if __name__ == "__main__":
    main()
