#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Charger MT6363: forma DT exata no probe (fail-closed, HW=0).

Binding mediatek,mt6363-charger.yaml pina properties=
{compatible,status}, required os dois, consts e
unevaluatedProperties: false. O probe tem de espelhar isso
com ALLOWLIST (iterar todas as props), nao denylist: nome
inventado fora da lista antiga (rodin,charge-enable, gpios,
pinctrl-0, clocks, charge-current-max-*) passava com
has_unaudited_props=0. Status fora de "disabled" (flip),
compatible com fallback, filho ou prop extra = recusa.
Zero escrita I2C/charge/current, sem registro power_supply.
NAO-FLASHABLE. Uso: check-...py [--root DIR] (default: repo).
"""
import pathlib, re, sys

DRIVER = "drivers/power/supply/mt6363-charger-rodin.c"
GATE = "drivers/power/supply/mt6363-charger-gate.h"
BINDING = ("Documentation/devicetree/bindings/power/supply/"
           "mediatek,mt6363-charger.yaml")
CI = ".github/workflows/ci-guardas.yml"
REQUIRED_DRIVER = (
    "for_each_property_of_node(np, prop)",
    "for_each_child_of_node(np, child)",
    'strcmp(prop->name, "compatible")',
    'strcmp(prop->name, "status")',
    'strcmp(prop->name, "phandle")',
    'strcmp(prop->name, "linux,phandle")',
    'of_property_count_strings(np, "compatible") != 1',
    'strcmp(compat, "mediatek,mt6363-charger")',
    'strcmp(status, "disabled")',
    "!mt6363_charger_dt_shape_ok(dev->of_node)",
    ".limits_validated = 0",
    "return -ENODATA;",
    "return -EOPNOTSUPP;",
)
# Denylist antiga nao pode voltar como mecanismo de forma.
FORBIDDEN_DRIVER = (
    "of_property_present", "regmap_write", "regmap_update_bits",
    "regmap_bulk_write", "i2c_smbus_write", "i2c_master_send",
    "spmi_ext_register_write", "power_supply_register",
    ".set_property =", "return 0;",
)


def strip_comments(text):
    # Splice primeiro (fase 2 do C): "ret\<newline>urn 0;" e
    # "regmap_\<newline>write" sao return/regmap_write p/ o
    # compilador, mas invisiveis p/ busca textual = fail-open.
    # Remover antes do strip tambem acerta "// cmt \<newline>
    # codigo", que segue comentario na linha splicada.
    text = re.sub(r"\\(?:\r\n|\n|\r)", "", text)
    # String-aware: // ou /* dentro de string/char NAO abre comentario
    # (senao "x//y"; regmap_write(...) sumia do checker = fail-open).
    out, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            q = c; out.append(c); i += 1
            while i < n:
                out.append(text[i])
                if text[i] == "\\" and i + 1 < n:
                    out.append(text[i + 1]); i += 2; continue
                i += 1
                if text[i - 1] == q:
                    break
        elif text.startswith("//", i):
            while i < n and text[i] != "\n":
                i += 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        else:
            out.append(c); i += 1
    return "".join(out)


def binding_props(text):
    props, inside = [], False
    for ln in text.splitlines():
        if re.match(r"properties:\s*$", ln):
            inside = True; continue
        if inside:
            # Chave YAML pode vir entre aspas ("rodin,charge-enable":)
            # ou com valor inline (evil: {type: boolean}): sem tratar
            # os dois, a prop extra ficava invisivel = fail-open.
            m = re.match(r"""  ["']?([A-Za-z0-9_,#+-]+)["']?:\s*$""", ln)
            if m:
                props.append(m.group(1)); continue
            if re.match(r"  \S", ln) and not ln.lstrip().startswith("#"):
                props.append(f"?nao-parseado:{ln.strip()}")
                continue
            if ln.strip() and not ln.startswith(" "):
                break
    return props


def required_items(text):
    items, inside = [], False
    for ln in text.splitlines():
        if re.match(r"required:\s*$", ln):
            inside = True; continue
        if inside:
            m = re.match(r"""\s+-\s+["']?([A-Za-z0-9_,#+-]+)["']?\s*$""", ln)
            if m:
                items.append(m.group(1)); continue
            if re.match(r"\s+-\s+\S", ln):
                items.append(f"?nao-parseado:{ln.strip()}")
                continue
            if ln.strip():
                break
    return items


def check(root):
    bad = []
    texts = {}
    for rel in (DRIVER, GATE, BINDING, CI):
        p = root / rel
        if not p.is_file() or not p.stat().st_size:
            bad.append(f"ausente-ou-vazio:{rel}")
            texts[rel] = ""
        else:
            texts[rel] = p.read_text(errors="ignore")
    drv = strip_comments(texts[DRIVER])
    for tok in REQUIRED_DRIVER:
        if tok not in drv:
            bad.append(f"driver-sem:{tok}")
    for tok in FORBIDDEN_DRIVER:
        if tok in drv:
            bad.append(f"driver-com-proibido:{tok}")
    # Allowlist fechada: nenhum outro nome de prop comparado.
    compared = set(re.findall(r'strcmp\(prop->name, "([^"]+)"\)', drv))
    if compared != {"compatible", "status", "phandle", "linux,phandle"}:
        bad.append(f"allowlist-divergente:{sorted(compared)}")
    # Tokens nao bastam: trocar o else da allowlist (prop fora
    # da lista) de "return false" p/ "continue" mantinha todos
    # os tokens e qualquer prop inventada passava na forma.
    # Pinar a sequencia exata de retornos da funcao de forma:
    # 8 recusas e um unico true, no fim.
    m = re.search(r"static bool mt6363_charger_dt_shape_ok\b[^{]*\{",
                  drv)
    if not m:
        bad.append("forma-sem-funcao")
    else:
        depth, end = 1, m.end()
        while end < len(drv) and depth:
            depth += {"{": 1, "}": -1}.get(drv[end], 0)
            end += 1
        returns = re.findall(r"return\s+([^;]+);", drv[m.end():end])
        if returns != ["false"] * 8 + ["true"]:
            bad.append(f"forma-retornos:{returns}")
    # Token strcmp(...) tambem casa dentro de !strcmp(...):
    # inverter a condicao fazia status="okay" passar na forma
    # e "disabled" recusar, com todos os tokens presentes.
    # Pinar as condicoes exatas de recusa (espaco normalizado).
    flat = re.sub(r"\s+", " ", drv)
    for cond in (
        'if (of_property_count_strings(np, "compatible") != 1 || '
        'of_property_read_string_index(np, "compatible", 0, &compat) || '
        'strcmp(compat, "mediatek,mt6363-charger")) return false;',
        'if (of_property_read_string(np, "status", &status) || '
        'strcmp(status, "disabled")) return false;',
    ):
        if cond not in flat:
            bad.append(f"forma-condicao-divergente:{cond[:48]}")
    gate = strip_comments(texts[GATE])
    if not re.search(r"if \(in->has_unaudited_props\)\s*\n\s*"
                     r"return -MT6363_ENODEV;", gate):
        bad.append("gate-sem-recusa-forma")
    if not re.search(r"if \(!in->limits_validated\)\s*\n\s*"
                     r"return -MT6363_EOPNOTSUPP;", gate):
        bad.append("gate-sem-recusa-limites")
    bind = texts[BINDING]
    if binding_props(bind) != ["compatible", "status"]:
        bad.append(f"binding-props:{binding_props(bind)}")
    if required_items(bind) != ["compatible", "status"]:
        bad.append(f"binding-required:{required_items(bind)}")
    for tok in ("const: mediatek,mt6363-charger", "const: disabled",
                "unevaluatedProperties: false"):
        if bind.count(tok) != 1:
            bad.append(f"binding-sem-pin-unico:{tok}")
    ci = texts[CI]
    for tok in ("python3 scripts/check-rodin-charger-probe-shape.py",
                "python3 tests/test_rodin_charger_probe_shape.py"):
        if tok not in ci:
            bad.append(f"ci-sem-wiring:{tok}")
    return bad


def main(argv):
    root = pathlib.Path(__file__).resolve().parent.parent
    if "--root" in argv:
        root = pathlib.Path(argv[argv.index("--root") + 1])
    bad = check(root)
    for b in bad:
        print(f"FAIL charger-probe-shape: {b}")
    if bad:
        return 1
    print("OK charger-probe-shape: allowlist exata do binding no "
          "probe, sem escrita, HW=0 NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
