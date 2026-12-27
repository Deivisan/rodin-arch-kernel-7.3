#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Fail-closed: MT6363 nao pode ser reescrito por merge de caminho.

NAO-FLASHABLE, HW=0. Dedupe (HEAD efebf91): a definicao dos 36
rails e pinada no fragmento (check-rodin-mt6363-disabled.py:
node/compatible/min/max/ramp/modes/load verbatim), override por
label &mt6363/&mt6363_<rail> so pode reafirmar status disabled
(check-rodin-provider-override-props.py), supply/always-on e
status sao cobertos (consumers/rail-consumers/spmi-status), e a
topologia SPMI le mt6899.dtsi+fragmento. Nenhum deles ve o merge
por caminho de no, que o dtc funde sobre a definicao pinada sem
usar label nenhum, ex. em mt6899-rodin.dts:

  &spmi { main-pmic@4 { regulators@30 { vbuck1 {
      regulator-max-microvolt = <3500000>;   /* vendor: 1193750 */
      regulator-allowed-modes = <0 1 2 3>;   /* vendor: 0 1 2 */
      regulator-allow-set-load;              /* vendor: ausente */
  }; }; }; };

Sem status="okay" e sem always-on, isso passava em todos os
gates acima e um flip futuro herdaria rail adulterado (vbuck1 e
rail de CPU/APU; vemc/vio18 alimentam UFS/MMC). Idem as formas
&{/.../main-pmic@4/.../vbuck1}, fragment@N target/target-path
p/ a subarvore mt6363 e /delete-node|property/ nela.

Regra (censo medido no HEAD: main-pmic@4 e regulators@30 so
existem 1x, no fragmento; zero &{}/__overlay__/target-path no
DTS mediatek): em arch/arm64/boot/dts/mediatek/*.dts*,
  1. cabecalho main-pmic@4 == 1, no fragmento, label mt6363;
     cabecalho regulators@30 == 1, no fragmento;
  2. nenhuma referencia &{caminho} p/ main-pmic@4/regulators@30/
     mt6363/no de rail mt6363;
  3. nenhum target=<&mt6363*> nem target-path p/ essa subarvore;
  4. nenhum /delete-node|property/ nela;
  5. nenhum __overlay__ com regulator-name="mt6363_*".
Override legitimo novo exige lane propria com prova e OK do
Deivison, nao drive-by. Arquivo/fragmento ausente = FAIL.

Uso: check-rodin-mt6363-spmi-path-merge.py [raiz|--root raiz]
"""
import pathlib
import re
import sys

FRAGMENT = "mt6899-mt6363.dtsi"
RAIL_NODES = {
    "vs2", "vbuck1", "vbuck2", "vbuck3", "vbuck4", "vbuck5",
    "vbuck6", "vbuck7", "vs1", "vs3", "vsram-digrf",
    "vsram-mdfe", "vsram-modem", "vsram-cpub", "vsram-cpum",
    "vsram-cpul", "vsram-apu", "vemc", "vcn13", "vtref18",
    "vaux18", "vcn15", "vufs18", "vio18", "vm18", "va15",
    "vrf18", "vrf-io18", "vio0p75", "vufs12", "va12-1",
    "va12-2", "vrf12", "vrf13", "vrf0p9", "isink-load",
}
assert len(RAIL_NODES) == 36


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def path_hits_mt6363(path):
    parts = [p for p in path.strip().strip("/").split("/") if p]
    if not parts:
        return False
    if any(p in ("main-pmic@4", "regulators@30") or
           "mt6363" in p for p in parts):
        return True
    return parts[-1].split("@")[0] in RAIL_NODES


def check(root):
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    if not dts_dir.is_dir():
        return [f"dts-dir ausente: {dts_dir}"]
    files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                   for p in dts_dir.glob(pat))
    if not files:
        return [f"sem *.dts* em {dts_dir} (fail-open)"]
    if FRAGMENT not in {p.name for p in files}:
        return [f"fragmento ausente: {FRAGMENT}"]
    fails = []
    headers = {"main-pmic@4": [], "regulators@30": []}
    for f in files:
        try:
            code = strip_comments(f.read_text(errors="strict"))
        except (OSError, UnicodeDecodeError) as exc:
            fails.append(f"{f.name}: ilegivel (fail-closed): {exc}")
            continue
        for node in headers:
            for m in re.finditer(
                    rf"(?:(\w+):\s*)?{re.escape(node)}\s*\{{", code):
                headers[node].append((f.name, m.group(1)))
        for m in re.finditer(r"&\{([^}]*)\}", code):
            if path_hits_mt6363(m.group(1)):
                fails.append(
                    f"{f.name}: referencia por caminho "
                    f"&{{{m.group(1).strip()}}} p/ subarvore "
                    "mt6363 (merge sem label escapa dos gates "
                    "de override; lane propria com prova)")
        for m in re.finditer(r"target\s*=\s*<&(mt6363\w*)>", code):
            fails.append(
                f"{f.name}: overlay target=<&{m.group(1)}> "
                "(retarget da subarvore mt6363 sem lane)")
        for m in re.finditer(r'target-path\s*=\s*"([^"]*)"', code):
            if path_hits_mt6363(m.group(1)):
                fails.append(
                    f"{f.name}: overlay target-path="
                    f"{m.group(1)!r} p/ subarvore mt6363")
        for m in re.finditer(
                r"/delete-(node|property)/\s*([^;{]+)[;{]", code):
            tok = m.group(2).strip()
            if ("main-pmic@4" in tok or "regulators@30" in tok
                    or "mt6363" in tok
                    or tok.split("@")[0] in RAIL_NODES):
                fails.append(
                    f"{f.name}: /delete-{m.group(1)}/ {tok} na "
                    "subarvore mt6363 (apagar pin nao e lane)")
        for m in re.finditer(
                r'__overlay__\s*\{[^}]*regulator-name\s*=\s*'
                r'"(mt6363_\w+)"', code, re.S):
            fails.append(
                f"{f.name}: __overlay__ redefine rail "
                f"{m.group(1)} (merge sem label)")
    for node, want_label in (("main-pmic@4", "mt6363"),
                             ("regulators@30", None)):
        got = headers[node]
        if got != [(FRAGMENT, want_label)]:
            fails.append(
                f"censo {node}: {got} != [({FRAGMENT!r}, "
                f"{want_label!r})] (segunda ocorrencia = merge "
                "por caminho sobre a definicao pinada)")
    print(f"arquivos={len(files)} main-pmic@4="
          f"{len(headers['main-pmic@4'])} regulators@30="
          f"{len(headers['regulators@30'])}")
    return fails


def main(argv):
    args = [a for a in argv[1:] if a != "--root"]
    if len(args) > 1:
        print("usage: check-rodin-mt6363-spmi-path-merge.py "
              "[raiz|--root raiz]", file=sys.stderr)
        return 2
    root = (pathlib.Path(args[0]) if args else
            pathlib.Path(__file__).resolve().parent.parent)
    fails = check(root)
    for fail in fails:
        print(f"FAIL: {fail}")
    if fails:
        return 1
    print("PASS: mt6363 sem merge por caminho (main-pmic@4/"
          "regulators@30 so no fragmento, zero path-ref/overlay/"
          "delete na subarvore; NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
