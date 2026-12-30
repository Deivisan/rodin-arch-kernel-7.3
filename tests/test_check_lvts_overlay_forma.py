#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Teste/mutantes de check-lvts-overlay-forma.py (rodin 7.3).

NAO-FLASHABLE, HW=0: so arquivos sinteticos em tmp, nenhum acesso
HW, nenhum flip alem do &uart0 ja existente na forma pinada.
Cada mutante e uma forma DT inventada/fora do pin que ligaria o
LVTS sem tocar nos corpos que allowlist/exact conferem; todos
devem reprovar (rc=1). A forma pinada deve passar (rc=0) e
diretorio ausente deve ser ilegivel (rc=2, fail-closed).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / "scripts" / \
    "check-lvts-overlay-forma.py"

ZONES = "\n".join(
    f"\tzone{i} {{ status = \"disabled\"; "
    f"thermal-sensors = <&lvts {i}>; }};" for i in range(29))
DTSI = f"""
/ {{
\tsoc {{
\t\tlvts: thermal-sensor@10315000 {{
\t\t\tcompatible = "mediatek,mt6899-lvts";
\t\t\t#thermal-sensor-cells = <1>;
\t\t\tstatus = "disabled";
\t\t}};
\t}};
\tthermal-zones {{
{ZONES}
\t}};
}};
"""
BOARD = """
#include "mt6899.dtsi"
&uart0 { status = "okay"; };
&lvts { status = "disabled"; };
"""
FRAGMENT = "/* fragmento comum, sem termica */\n&i2c0 { status = \"disabled\"; };\n"


def run(files):
    with tempfile.TemporaryDirectory() as tmp:
        for name, body in files.items():
            Path(tmp, name).write_text(body, encoding="utf-8")
        proc = subprocess.run(
            [sys.executable, str(CHECKER), "--dts-dir", tmp],
            capture_output=True, text=True, timeout=30)
        return proc.returncode, json.loads(proc.stdout)


def base(**extra):
    files = {"mt6899.dtsi": DTSI, "mt6899-rodin.dts": BOARD,
             "mt6899-sensors.dtsi": FRAGMENT}
    files.update(extra)
    return files


def main():
    cases = []
    # Forma pinada (uart0 okay e o unico flip, como na main): PASS.
    cases.append(("pin", base(), 0))
    # Mutantes: forma inventada/fora do pin ligando o LVTS.
    cases.append(("overlay-fragment-target", base(**{
        "mt6899-rodin.dts": BOARD + """
/plugin/;
fragment@0 {
\ttarget = <&lvts>;
\t__overlay__ { status = "okay"; };
};
"""}), 1))
    cases.append(("path-ref", base(**{
        "mt6899-rodin.dts": BOARD +
        '&{/soc/thermal-sensor@10315000} { status = "okay"; };\n'}), 1))
    cases.append(("fragmento-incluido-flip", base(**{
        "mt6899-sensors.dtsi": FRAGMENT +
        '&lvts { status = "okay"; };\n'}), 1))
    cases.append(("segundo-no-compatible", base(**{
        "mt6899-sensors.dtsi": FRAGMENT + """
thermal-sensor@10315000 {
\tcompatible = "mediatek,mt6899-lvts";
\tstatus = "okay";
};
"""}), 1))
    cases.append(("thermal-zones-na-board", base(**{
        "mt6899-rodin.dts": BOARD +
        'thermal-zones { z { status = "okay"; }; };\n'}), 1))
    cases.append(("include-termico-inventado", base(**{
        "mt6899-rodin.dts": BOARD +
        '#include "mt6899-lvts-flip.dtsi"\n'}), 1))
    cases.append(("delete-property-status", base(**{
        "mt6899-rodin.dts": BOARD +
        '&lvts { /delete-property/ status; };\n'}), 1))
    cases.append(("target-path", base(**{
        "mt6899-sensors.dtsi": FRAGMENT + """
fragment@1 {
\ttarget-path = "/soc/thermal-sensor@10315000";
\t__overlay__ { status = "okay"; };
};
"""}), 1))
    # Comentario citando overlay nao e forma DT: continua PASS.
    cases.append(("comentario-overlay", base(**{
        "mt6899-sensors.dtsi": FRAGMENT +
        "/* sem __overlay__ nem /plugin/ aqui */\n"}), 0))

    failures = []
    for name, files, want_rc in cases:
        rc, out = run(files)
        ok = rc == want_rc and out.get("authorizes_flip") is False
        print(f"{'ok' if ok else 'FAIL'} {name}: rc={rc} "
              f"esperado={want_rc} errors={out.get('errors')}")
        if not ok:
            failures.append(name)
    # Diretorio ausente: ilegivel, nunca PASS silencioso.
    proc = subprocess.run(
        [sys.executable, str(CHECKER), "--dts-dir", "/nonexistent-lvts"],
        capture_output=True, text=True, timeout=30)
    print(f"{'ok' if proc.returncode == 2 else 'FAIL'} "
          f"dir-ausente: rc={proc.returncode} esperado=2")
    if proc.returncode != 2:
        failures.append("dir-ausente")
    print(f"{len(cases) + 1 - len(failures)}/{len(cases) + 1} casos ok")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
