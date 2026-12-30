#!/usr/bin/env python3
# Gate clocksource/timer-arch rodin (MT6899), NAO-FLASHABLE/HW=0.
# Uso: check-rodin-clocksource-timer.py [mt6899.dtsi] [rodin_defconfig]
# Sem args: paths do repo a partir do cwd. Exit 1 = RED, 0 = GREEN.
import re, sys, pathlib

dtsi = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else
                    "arch/arm64/boot/dts/mediatek/mt6899.dtsi")
defc = pathlib.Path(sys.argv[2] if len(sys.argv) > 2 else
                    "arch/arm64/configs/rodin_defconfig")
dt, cfg = dtsi.read_text(), defc.read_text()
fails = []
def chk(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond: fails.append(msg)

m = re.search(r"\n\ttimer \{(.*?)\n\t\};", dt, re.S)
chk(m is not None, "no timer { } presente em mt6899.dtsi")
# Fail-closed: no timer duplicado faz merge no dtc e o ultimo status
# vence -- um 2o `timer { status = "disabled"; };` desligava o
# clocksource com o checker lendo so o 1o no (GREEN). Exige exatamente
# uma definicao de no timer (com/sem label ou unit-address) e nenhum
# /delete-node/ timer; comentarios fora p/ nao reprovar texto inerte.
dt_nc = re.sub(r"/\*.*?\*/|//[^\n]*", "", dt, flags=re.S)
timer_defs = re.findall(r"(?m)^[ \t]*(?:[\w-]+[ \t]*:[ \t]*)?timer(?:@[\w-]+)?[ \t]*\{",
                        dt_nc)
chk(len(timer_defs) == 1 and not re.search(r"/delete-node/\s*timer\s*;", dt_nc),
    f"exatamente um no timer, sem /delete-node/ (visto {len(timer_defs)} definicao(oes))")
node = m.group(1) if m else ""
# Comentarios fora ja aqui: prop comentada nao existe p/ o dtc/kernel;
# sem isto compatible/interrupts/clock comentados passavam GREEN.
node = re.sub(r"/\*.*?\*/|//[^\n]*", "", node, flags=re.S)
chk('compatible = "arm,armv8-timer";' in node, "compatible arm,armv8-timer")
chk("interrupt-parent = <&gic>;" in node, "interrupt-parent = <&gic>")
ppis = [int(x) for x in re.findall(r"GIC_PPI (\d+)", node)]
chk(ppis == [13, 14, 11, 10],
    f"PPIs sec-phys/phys/virt/hyp-phys == [13,14,11,10] (visto {ppis})")
# Fail-closed: so os numeros PPI nao bastam -- a 3a celula (flags) era
# ignorada, entao IRQ_TYPE_EDGE_RISING passava GREEN. O timer arquitetado
# e level-sensitive; edge/polaridade trocada perde interrupcao de
# clockevent em silencio. Exige as triplas exatas da propriedade
# interrupts (celula extra ou flag numerica/expressao tambem reprova).
ints = re.search(r"\binterrupts\s*=\s*([^;]+);", node)
triples = [(int(n), f.strip()) for n, f in re.findall(
    r"<\s*GIC_PPI\s+(\d+)\s+([A-Za-z0-9_| ]+?)\s*>",
    ints.group(1))] if ints else []
chk(triples == [(13, "IRQ_TYPE_LEVEL_HIGH"), (14, "IRQ_TYPE_LEVEL_HIGH"),
                (11, "IRQ_TYPE_LEVEL_HIGH"), (10, "IRQ_TYPE_LEVEL_HIGH")],
    f"interrupts == GIC_PPI 13/14/11/10 IRQ_TYPE_LEVEL_HIGH "
    f"(visto {triples or 'AUSENTE'})")
names = re.search(r'interrupt-names\s*=\s*([^;]+);', node)
got = re.findall(r'"([^"]+)"', names.group(1)) if names else []
chk(got == ["sec-phys", "phys", "virt", "hyp-phys"],
    f"interrupt-names == sec-phys,phys,virt,hyp-phys (visto {got or 'AUSENTE'})")
chk("clock-frequency = <13000000>;" in node,
    "clock-frequency = <13000000> (CNTFRQ 13 MHz, = clk13m)")
# Fail-closed: props certas com status="disabled" = timer nao probe e o
# clocksource morre em silencio; sem esta checagem o mutante passava GREEN.
# Comentarios fora (status comentado nao reprova) e qualquer valor que nao
# seja okay/ok -- ou status duplicado/sem string -- reprova.
node_nc = re.sub(r"/\*.*?\*/|//[^\n]*", "", node, flags=re.S)
statuses = re.findall(r"\bstatus\s*=\s*([^;]+);", node_nc)
status_vals = [v for st in statuses for v in re.findall(r'"([^"]*)"', st)]
chk(len(statuses) <= 1 and bool(status_vals) == bool(statuses)
    and all(v in ("okay", "ok") for v in status_vals),
    f"status do timer ausente ou okay/ok, nunca disabled "
    f"(visto {status_vals or 'AUSENTE'})")
# local-timer-stop nas CPUs => timer para em idle => always-on seria mentira.
if "local-timer-stop;" in dt:
    chk("always-on;" not in node,
        "sem always-on (consistente com local-timer-stop nas CPUs)")
chk(re.search(r"^CONFIG_ARM_ARCH_TIMER=y$", cfg, re.M) is not None,
    "CONFIG_ARM_ARCH_TIMER=y explicito em rodin_defconfig "
    "(savedefconfig omite default; sem linha nao ha gate)")
chk("# CONFIG_ARM_ARCH_TIMER is not set" not in cfg,
    "CONFIG_ARM_ARCH_TIMER nao desligado")

print(f"\n{'GREEN' if not fails else 'RED'}: {len(fails)} falha(s)")
sys.exit(1 if fails else 0)
