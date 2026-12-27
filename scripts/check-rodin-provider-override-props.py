#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: override de provider scpsys/mt6363 so pode reafirmar
status = "disabled"; qualquer outra propriedade reprova.

NAO-FLASHABLE, HW=0. Gap (noite-0842/08, HEAD ed17143): os checkers
existentes pinam a definicao (check-rodin-mt6363-disabled.py: 36
rails verbatim no fragmento; check-rodin-scpsys-hfrp-domains.py:
dominios/binding/consumidores) e o flip de status em override
(check-rodin-mt6363-consumers.py: status okay/always-on/boot-on;
scpsys-hfrp: status/delete/wakeup/clocks), mas nenhum reprova
override que MUTA propriedade sem flip, ex.:

  &mt6363_vbuck2 { regulator-max-microvolt = <5000000>; };
  &mt6363 { regulators@30 { vbuck2 { vin-supply = <&x>; }; }; };
  &scpsys { #power-domain-cells = <2>; };
  &hfrpsys { power-domain@2 { reg = <3>; }; };

dtc funde o override sobre a definicao pinada, entao o valor final
no DTB diverge do vendor/tabela sem nenhum checker ver (todos leem
o fragmento/definicao ou so o status do override). Um flip futuro
com prova herdaria rail/dominio adulterado.

Regra: em arch/arm64/boot/dts/mediatek/*.dts*, todo override
&mt6363/&mt6363_<rail>/&scpsys/&hfrpsys (e a forma por path
&{/.../power-controller@<base>} dos dois controladores) so pode
conter, no corpo inteiro (incl. nos aninhados), zero ou mais
`status = "disabled";` e nada mais: propriedade, no filho,
/delete-property/ ou /delete-node/ = FAIL. Override legitimo novo
(clocks, supply, tensao de placa) exige lane propria com prova e
OK do Deivison, nao drive-by. Arquivo/fragmento ausente = FAIL.

Uso: check-rodin-provider-override-props.py [raiz]  (default: repo)
"""
import pathlib
import re
import sys

LABELS = r"(?:mt6363(?:_\w+)?|scpsys|hfrpsys)"
BASES = {"1c001000": "scpsys", "1163e000": "hfrpsys"}
REQUIRED = ("mt6899-mt6363.dtsi", "mt6899-scpsys.dtsi")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def override_bodies(code):
    """(rotulo, corpo) de &label { ... } e &{/path@base} { ... }."""
    pats = [(rf"&({LABELS})\s*\{{", None),
            (r"&\{[^}]*power-controller@([0-9a-fA-F]+)\s*\}\s*\{",
             BASES)]
    for pat, mapping in pats:
        for m in re.finditer(pat, code):
            label = m.group(1)
            if mapping is not None:
                label = mapping.get(label.lower())
                if label is None:
                    continue
            depth, i = 1, m.end()
            while i < len(code) and depth:
                depth += {"{": 1, "}": -1}.get(code[i], 0)
                i += 1
            if depth:
                yield label, None
            else:
                yield label, code[m.end():i - 1]


def check(root):
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    fails = []
    if not dts_dir.is_dir():
        return [f"dts-dir ausente: {dts_dir}"]
    for name in REQUIRED:
        if not (dts_dir / name).is_file():
            fails.append(f"fragmento ausente: {name}")
    files = sorted(dts_dir.glob("*.dts*"))
    if not files:
        fails.append(f"sem *.dts* em {dts_dir}")
    seen = 0
    for f in files:
        code = strip_comments(f.read_text(errors="strict"))
        for label, body in override_bodies(code):
            seen += 1
            if body is None:
                fails.append(f"{f.name}: override &{label} sem "
                             "fechar chaves (fail-closed)")
                continue
            rest = re.sub(r'status\s*=\s*"disabled"\s*;', "", body)
            rest = rest.strip(" \t\r\n;")
            if rest:
                fails.append(
                    f"{f.name}: override &{label} muta provider "
                    f"alem de status disabled: {rest[:80]!r} "
                    "(definicao pinada nao pode ser reescrita "
                    "por override; lane propria com prova)")
    print(f"overrides scpsys/mt6363 auditados={seen} "
          f"arquivos={len(files)}")
    return fails


def main(argv=None):
    argv = sys.argv if argv is None else argv
    root = (pathlib.Path(argv[1]) if len(argv) > 1
            else pathlib.Path(__file__).resolve().parent.parent)
    fails = check(root)
    for f in fails:
        print(f"FAIL: {f}")
    if fails:
        print(f"provider-override-props: FAIL ({len(fails)})")
        return 1
    print("provider-override-props: OK (override so reafirma "
          "disabled; NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
