#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Mutantes do pin status-enum: flip so-DTS nunca passa.

NAO-FLASHABLE, HW=0.  Fixture minima limpa PASSA; cada mutante
(flip gpu/xsphy/mtu3/xhci, angle-include, delete-node, enum
novo/ampliado, gate allOf removido, exemplo okay, status ok/
macro/multi-string) tem que FAILAR no checker de fonte.
"""
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-dts-status-enum.py"

BOARD = """\
/dts-v1/;
#include "mt6899-gpu.dtsi"
#include "mt6899-usb.dtsi"
&uart0 { status = "okay"; };
&gpu { status = "disabled"; };
&ssusb { status = "disabled"; };
&usb_host { status = "disabled"; };
&u3phy { status = "disabled"; };
"""
GPU = """\
uart0: serial@11001000 {
\tcompatible = "mediatek,mt6577-uart";
\tstatus = "disabled";
};
gpu: gpu@13000000 {
	compatible = "mediatek,mt6899-mali";
	status = "disabled";
};
"""
USB = """\
ssusb: usb0@11201000 {
	compatible = "mediatek,mt6899-mtu3";
	status = "disabled";
	usb_host: xhci0@11200000 {
		compatible = "mediatek,mtk-xhci";
		status = "disabled";
	};
};
u3phy: xs-phy@11c93000 {
	compatible = "mediatek,xsphy";
	status = "disabled";
};
"""


def binding(providers):
    req = "\n".join(f"        - {p}" for p in providers)
    forbid = "\n".join(
        f"        - required: [{p}]" for p in providers)
    return f"""\
properties:
  status:
    enum: [disabled, okay]
allOf:
  - if:
      properties:
        status: {{const: okay}}
      required: [status]
    then:
      required:
{req}
  - if:
      properties:
        status: {{const: disabled}}
      required: [status]
    then:
      not:
        anyOf:
{forbid}
examples:
  - |
    node {{ status = "disabled"; }};
"""


BINDINGS = {
    "gpu/mediatek,mt6899-mali.yaml": binding(
        ["clocks", "mali-supply", "power-domains"]),
    "phy/mediatek,mt6899-xsphy.yaml": binding(
        ["clocks", "power-domains"]),
    "usb/mediatek,mt6899-mtu3.yaml": binding(
        ["clocks", "phys", "power-domains"]),
    "usb/mediatek,mt6899-xhci.yaml": binding(
        ["clocks", "phys", "power-domains"]),
    "spi/mediatek,mt6899-spi.yaml":
        "properties:\n  status:\n    const: disabled\n",
}


def build(root, board=BOARD, gpu=GPU, usb=USB, bindings=None, extra=None):
    dts = root / "arch/arm64/boot/dts/mediatek"
    dts.mkdir(parents=True)
    (dts / "mt6899-rodin.dts").write_text(board)
    (dts / "mt6899-gpu.dtsi").write_text(gpu)
    (dts / "mt6899-usb.dtsi").write_text(usb)
    for rel, text in (extra or {}).items():
        path = dts / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    base = root / "Documentation/devicetree/bindings"
    for rel, text in (bindings or BINDINGS).items():
        path = base / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)


def run(root):
    return subprocess.run(
        [sys.executable, str(CHECKER), "--root", str(root),
         "--min-disabled", "0", "--min-bindings", "0"],
        capture_output=True, text=True)


def main():
    cases = []

    def case(name, want_pass, **kw):
        cases.append((name, want_pass, kw))

    case("limpo", True)
    # Flip so-DTS em cada no do tema (dtsi e pin do board).
    case("flip-gpu-dtsi", False,
         gpu=GPU.replace('"disabled"', '"okay"'))
    case("flip-gpu-board", False,
         board=BOARD.replace('&gpu { status = "disabled"',
                             '&gpu { status = "okay"'))
    case("flip-mtu3", False,
         usb=USB.replace('mt6899-mtu3";\n\tstatus = "disabled"',
                         'mt6899-mtu3";\n\tstatus = "okay"'))
    case("flip-xhci", False,
         usb=USB.replace('mtk-xhci";\n\t\tstatus = "disabled"',
                         'mtk-xhci";\n\t\tstatus = "okay"'))
    case("flip-xsphy", False,
         usb=USB.replace('mediatek,xsphy";\n\tstatus = "disabled"',
                         'mediatek,xsphy";\n\tstatus = "okay"'))
    # Bypass de expansao: flip fora do texto que os expanders leem.
    case("angle-include-flip", False,
         board=BOARD + '#include <rodin-flip.h>\n')
    case("delete-node-redefine", False,
         board=BOARD + '/delete-node/ &gpu;\n')
    case("delete-property", False,
         board=BOARD + '&gpu { /delete-property/ status; };\n')
    case("include-dtc", False,
         board=BOARD + '/include/ "flip.dtsi"\n')
    # Formas ocultas de habilitar.
    case("status-ok-legado", False,
         gpu=GPU.replace('"disabled"', '"ok"'))
    case("status-macro", False,
         gpu=GPU.replace('status = "disabled";', 'status = ST;'))
    case("status-multi-string", False,
         gpu=GPU.replace('status = "disabled";',
                         'status = "disabled", "okay";'))
    case("status-booleano", False,
         gpu=GPU.replace('status = "disabled";', 'status;'))
    # L1 coord3: swap/subdir/dtso furavam esta camada isolada.
    case("swap-uart0-off-gpu-okay", False,
         board=BOARD.replace('&uart0 { status = "okay"',
                             '&uart0 { status = "disabled"').replace(
                             '&gpu { status = "disabled"',
                             '&gpu { status = "okay"'))
    case("okay-subdir-dtsi", False,
         extra={"sub/evil.dtsi": 'evil { status = "okay"; };\n'})
    case("okay-dtso", False,
         extra={"evil.dtso": '/plugin/;\n&gpu { status = "okay"; };\n'})
    # D3/D4 lane10: decoy cpp/string/comentario e last-wins.
    case("macro-paste-flip", False,
         board=BOARD + '#define S(x) sta##tus = x;\n'
                       '&gpu { S("okay") };\n')
    case("define-novo", False,
         board=BOARD + '#define RODIN_FLIP 1\n')
    case("if0-uart0-decoy", False,
         board=BOARD.replace('&uart0 { status = "okay"; };',
                             '#if 0\n&uart0 { status = "okay"; };'
                             '\n#endif'))
    case("ifdef-uart0-decoy", False,
         board=BOARD.replace('&uart0 { status = "okay"; };',
                             '#ifdef RODIN_UART0\n'
                             '&uart0 { status = "okay"; };\n#endif'))
    case("uart0-override-posterior", False,
         board=BOARD + '&uart0 { status = "disabled"; };\n')
    case("uart0-path-override", False,
         board=BOARD + '&{/soc/serial@11001000} '
                       '{ status = "disabled"; };\n')
    case("serial0-redefinicao", False,
         board=BOARD + '/soc { serial@11001000 '
                       '{ status = "disabled"; }; };\n')
    case("comentario-sem-fechar", False,
         board=BOARD + '/* nunca fecha &gpu { status = "okay"; };\n')
    case("string-e-comentario-decoy-passa", True,
         board=BOARD + '/ { note = "status = \\"okay\\"; '
                       '&gpu { status = \\"okay\\"; };"; };\n'
                       '/* &gpu { status = "okay"; }; */\n'
                       '// status = "okay";\n')
    case("define-pinada-passa", True,
         extra={"mt6899-pin.dtsi":
                '#ifndef GIC_SPI\n#define GIC_SPI 0\n#endif\n'
                '#define IRQ_TYPE_LEVEL_HIGH 4\n'})
    case("sem-okay-uart0", False,
         board=BOARD.replace('&uart0 { status = "okay"; };', ''))
    # Binding: enum novo/ampliado, gate removido, exemplo okay.
    widened = dict(BINDINGS)
    widened["spi/mediatek,mt6899-spi.yaml"] = (
        "properties:\n  status:\n    enum: [disabled, okay]\n")
    case("enum-okay-novo-binding", False, bindings=widened)
    ampliado = dict(BINDINGS)
    ampliado["gpu/mediatek,mt6899-mali.yaml"] = BINDINGS[
        "gpu/mediatek,mt6899-mali.yaml"].replace(
            "[disabled, okay]", "[disabled, okay, ok]")
    case("enum-ampliado", False, bindings=ampliado)
    sem_gate = dict(BINDINGS)
    sem_gate["usb/mediatek,mt6899-mtu3.yaml"] = (
        "properties:\n  status:\n    enum: [disabled, okay]\n")
    case("gate-allof-removido", False, bindings=sem_gate)
    gate_parcial = dict(BINDINGS)
    gate_parcial["phy/mediatek,mt6899-xsphy.yaml"] = BINDINGS[
        "phy/mediatek,mt6899-xsphy.yaml"].replace(
            "        - required: [power-domains]\n", "")
    case("gate-allof-parcial", False, bindings=gate_parcial)
    exemplo = dict(BINDINGS)
    exemplo["gpu/mediatek,mt6899-mali.yaml"] = BINDINGS[
        "gpu/mediatek,mt6899-mali.yaml"].replace(
            'status = "disabled"; };', 'status = "okay"; };')
    case("exemplo-okay", False, bindings=exemplo)
    const_okay = dict(BINDINGS)
    const_okay["spi/mediatek,mt6899-spi.yaml"] = (
        "properties:\n  status:\n    const: okay\n")
    case("const-okay", False, bindings=const_okay)

    fails = 0
    for name, want_pass, kw in cases:
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp), **kw)
            res = run(Path(tmp))
            got_pass = res.returncode == 0
            ok = got_pass == want_pass
            fails += not ok
            print(f"{'OK ' if ok else 'FAIL'} {name}: "
                  f"rc={res.returncode} esperado="
                  f"{'PASS' if want_pass else 'FAIL'}")
            if not ok:
                print(res.stdout + res.stderr)
    print(f"{len(cases) - fails}/{len(cases)} mutantes status-enum "
          "(NAO-FLASHABLE, HW=0)")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
