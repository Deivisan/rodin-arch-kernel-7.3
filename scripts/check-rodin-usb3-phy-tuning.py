#!/usr/bin/env python3
"""Checker lane reposicao-1640/05: tuning PHY USB3 MT6899 fechado.

NAO-FLASHABLE, HW=0/190. Angulo: parametros de tuning do xsphy
(tx/rx swing, de-emphasis/pre-emphasis, eye-*, efuse-*-imp, slew
src-*) e clock da PHY, cruzando DTS x binding x driver.

Furo que fecha (HEAD 60128d7):
- mediatek,mt6899-xsphy.yaml:46-50 clocks/clock-names so
  minItems:1, sem nome nem teto: clock-names="bogus" (xN) valida
  no gate "okay", embora o clock de referencia xsphy upstream
  seja unico e chamado "ref".
- phy-mtk-xsphy-mt6899.c:76-81 probe so testa presenca de
  clocks/clock-names/power-domains, nunca o nome "ref": fiacao
  errada passa ate a recusa de tuning e mascara o provider.
- Nenhum checker cruzava os nomes de tuning: um
  mediatek,pre-emphasis/eye-*/efuse-* no DTS so cairia no
  dt-validate (se rodado), nao nos scripts check-rodin-usb-*.

Exige, fail-closed e sem inventar valor de tuning:
1. Binding: clocks maxItems:1; clock-names items const: ref
   (+maxItems:1); unevaluatedProperties: false (tuning fora).
2. Driver: of_property_match_string(np,"clock-names","ref")>=0
   alimentando o decide; presenca sozinha nao basta.
3. DTS+binding+driver(codigo): nenhum nome de tuning
   (eye-src/eye-vrt/eye-term/discth/squelch/pre-emphasis/
   efuse-intr/efuse-tx-imp/efuse-rx-imp/src-ref-clk-mhz/
   src-coef) enquanto nao houver fonte citada no repo.
4. DTS: tudo disabled e maximum-speed="high-speed" (caminho
   SuperSpeed/tuning nao provado; subir exige revisao).

Uso: check-rodin-usb3-phy-tuning.py [--root DIR]
     [--dts F --binding F --driver F]  (fixtures/mutantes)
Exit 0 PASS, 1 FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

TUNING = (
    "mediatek,eye-src", "mediatek,eye-vrt", "mediatek,eye-term",
    "mediatek,discth", "mediatek,squelch", "mediatek,pre-emphasis",
    "mediatek,efuse-intr", "mediatek,efuse-tx-imp",
    "mediatek,efuse-rx-imp", "mediatek,src-ref-clk-mhz",
    "mediatek,src-coef",
)


def strip_c_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def prop_block(yaml_text, name):
    """Bloco de uma propriedade de topo (indent 2) no binding."""
    m = re.search(rf"^  {re.escape(name)}:\n((?:^    .*\n?)+)",
                  yaml_text, re.M)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root",
                    default=str(Path(__file__).resolve().parent.parent))
    ap.add_argument("--dts", default=None)
    ap.add_argument("--binding", default=None)
    ap.add_argument("--driver", default=None)
    a = ap.parse_args()
    root = Path(a.root)
    dts_p = Path(a.dts) if a.dts else root / \
        "arch/arm64/boot/dts/mediatek/mt6899-usb.dtsi"
    bind_p = Path(a.binding) if a.binding else root / \
        "Documentation/devicetree/bindings/phy/mediatek,mt6899-xsphy.yaml"
    drv_p = Path(a.driver) if a.driver else root / \
        "drivers/phy/mediatek/phy-mtk-xsphy-mt6899.c"
    errs = []
    texts = {}
    for label, p in (("dts", dts_p), ("binding", bind_p),
                     ("driver", drv_p)):
        if not p.is_file():
            print(f"FAIL: sem {label} {p}")
            return 1
        texts[label] = p.read_text()
    dts, bind, drv = texts["dts"], texts["binding"], texts["driver"]
    drv_code = strip_c_comments(drv)

    # 1. Binding: clock unico chamado "ref", tuning fechado.
    clocks = prop_block(bind, "clocks")
    if clocks is None or "maxItems: 1" not in clocks:
        errs.append("binding clocks sem maxItems: 1 (clock PHY "
                    "de referencia e unico)")
    names = prop_block(bind, "clock-names")
    if names is None or "const: ref" not in names:
        errs.append('binding clock-names sem items const: ref '
                    '(aceita nome bogus no gate okay)')
    if names is not None and ("maxItems" in names
                              or "minItems" in names):
        errs.append("binding clock-names com maxItems/minItems "
                    "(items lista exata dispensa; dt-validate)")
    if clocks is not None and "minItems" in clocks:
        errs.append("binding clocks com minItems (so maxItems: 1)")
    if "unevaluatedProperties: false" not in bind:
        errs.append("binding sem unevaluatedProperties: false "
                    "(tuning entraria silencioso)")

    # 2. Driver: nome do clock conferido, nao so presenca.
    if not re.search(r'of_property_match_string\(\s*np,\s*'
                     r'"clock-names",\s*"ref"\)\s*>=\s*0', drv_code):
        errs.append('driver sem of_property_match_string(np,'
                    '"clock-names","ref")>=0 (so presenca mascara '
                    'fiacao errada)')
    for tok in ('"clocks"', '"power-domains"'):
        if tok not in drv_code:
            errs.append(f"driver sem gate {tok}")

    # 3. Tuning: nenhum nome nas tres camadas (codigo, sem
    #    comentario explicativo no driver; DTS/binding crus).
    for name in TUNING:
        if name in dts:
            errs.append(f"DTS com tuning sem fonte: {name}")
        if name in bind:
            errs.append(f"binding define tuning sem fonte: {name}")
        if name in drv_code:
            errs.append(f"driver le tuning sem fonte: {name}")

    # 4. DTS continua fechado: disabled + teto high-speed.
    if 'status = "okay"' in dts:
        errs.append('DTS com status = "okay" (flip proibido)')
    if 'maximum-speed = "high-speed";' not in dts:
        errs.append('DTS sem maximum-speed = "high-speed" '
                    "(SuperSpeed exige tuning provado)")

    if errs:
        print("FAIL usb3-phy-tuning:")
        for e in errs:
            print(" -", e)
        return 1
    print('PASS usb3-phy-tuning (clock ref unico nomeado, '
          'tuning fechado DTS/binding/driver, disabled+HS)')
    return 0


if __name__ == "__main__":
    sys.exit(main())
