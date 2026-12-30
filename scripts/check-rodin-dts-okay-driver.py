#!/usr/bin/env python3
"""Okay x driver / phandle / duplicado do DTS rodin (caca3 lane5).

NAO-FLASHABLE, HW=0, sem flip: nenhum status e alterado aqui.

Os gates existentes (providers-disabled, dts-integrity,
dtsi-includes, dts-disabled-coerente, dtb-status) provam que so
&uart0 esta okay na closure de mt6899-rodin.dts e que phandles
dessa closure resolvem. Nenhum deles prova as tres classes:

1. No disponivel (okay explicito OU implicito: compatible sem
   status e sem ancestral disabled) sem driver correspondente
   registrado: cada compatible disponivel precisa estar na tabela
   exata abaixo, com a evidencia no repo (defconfig que liga o
   driver upstream, TSV de compatible upstream/generico, ou
   binding local do container). Compatible novo disponivel =
   FAIL ate registrar driver+evidencia na mesma mudanca.
   Excecao pinada: mediatek,mt6899-idle-states e container sem
   driver proprio (filhos arm,idle-state disabled, CPU_IDLE off
   no defconfig); a evidencia exige os dois fatos.
2. Conflito de duplicado entre disponiveis: multiplicidade por
   compatible acima do teto exato (arm,armv8 x8 CPUs,
   fixed-clock x3, simple-bus x2 soc/odm, resto x1) ou mesmo
   reg em dois nos disponiveis = FAIL.
3. Shape .dts como unidade propria: os *-shape.dts ficam fora da
   closure (providers os exclui, integrity/includes so olham a
   closure, display-ports/panel-o10 so contam disabled). Aqui
   cada shape e parseado sozinho: label duplicado, phandle
   &label inexistente NAQUELA unidade, status okay/ok, no com
   compatible disponivel (stub ganhando compatible = okay
   implicito sem driver) ou compatible duplicado = FAIL.

Label em propriedade (s0445: status = "okay";) e DTS valido
e o dtc aplica o status, mas a chave virava "s0445: status" e
o no sumia do censo de disponiveis (idem c0445: compatible).
parse() remove o prefixo label: antes de classificar a
propriedade (lote 0445).

check_texts() e puro (dict nome->texto) p/ mutante em memoria.
"""
import collections
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DTS_DIR = ROOT / "arch/arm64/boot/dts/mediatek"
ENTRY = "mt6899-rodin.dts"
LABEL = r"[A-Za-z_][\w-]*"

# compatible -> (teto entre disponiveis, driver/contrato,
#                chave de evidencia, needle exata)
DRIVERS = {
    "xiaomi,rodin": (1, "root da placa (sem driver)",
                     "rodin_binding", "const: xiaomi,rodin"),
    "mediatek,mt6899": (1, "root do SoC (sem driver)",
                        "rodin_binding", "const: mediatek,mt6899"),
    "simple-bus": (2, "of_platform genérico (soc+odm)",
                   "sem_schema", "simple-bus\tgenerico"),
    "arm,armv8": (8, "CPU arm64 (8 cores)",
                  "upstream_schema", "arm,armv8\tarm/cpus.yaml\t"),
    "mediatek,mt6899-idle-states": (
        1, "container cpuidle, filhos disabled, CPU_IDLE off",
        "idle_binding", "mediatek,mt6899-idle-states"),
    "arm,psci-1.0": (1, "PSCI firmware",
                     "upstream_schema", "arm,psci-1.0\tarm/psci.yaml\t"),
    "arm,gic-v3": (1, "irqchip GICv3 upstream",
                   "upstream_schema",
                   "arm,gic-v3\tinterrupt-controller/arm,gic-v3.yaml\t"),
    "arm,armv8-timer": (1, "arch timer upstream",
                        "upstream_schema",
                   "arm,armv8-timer\ttimer/arm,arch_timer.yaml\t"),
    "fixed-clock": (3, "clk-fixed upstream (26m/13m/ulposc)",
                    "upstream_schema", "fixed-clock\tclock/fixed-clock.yaml\t"),
    "mediatek,mt6577-uart": (
        1, "8250_mtk upstream, unico okay (&uart0)",
        "defconfig", "CONFIG_SERIAL_8250_MT6577=y"),
}
EVIDENCE_FILES = {
    "defconfig": "arch/arm64/configs/rodin_defconfig",
    "sem_schema": "scripts/ci/rodin-compatible-sem-schema.tsv",
    "upstream_schema":
        "scripts/ci/rodin-compatible-upstream-schema.tsv",
    "idle_binding": "Documentation/devicetree/bindings/cpuidle/"
                    "mediatek,mt6899-idle-states.yaml",
    "rodin_binding": "Documentation/devicetree/bindings/arm/"
                     "xiaomi,rodin.yaml",
}
MIN_AVAILABLE = 19  # 18 implicitos estruturais + uart0


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/",
                  lambda m: "\n" * m.group(0).count("\n"),
                  text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


class Node:
    __slots__ = ("name", "path", "parent", "children", "props",
                 "labels")

    def __init__(self, name, path, parent):
        self.name, self.path, self.parent = name, path, parent
        self.children, self.props, self.labels = {}, {}, set()

    def status(self):
        vals = re.findall(r'"([^"]*)"', self.props.get("status", ""))
        return vals[0] if vals else None

    def compats(self):
        return re.findall(r'"([^"]+)"',
                          self.props.get("compatible", ""))

    def walk(self):
        yield self
        for child in self.children.values():
            yield from child.walk()

    def disabled_ancestor(self):
        node = self.parent
        while node is not None:
            if node.status() == "disabled":
                return True
            node = node.parent
        return False

    def available(self):
        if self.status() in ("okay", "ok"):
            return True
        return (bool(self.compats()) and self.status() is None
                and not self.disabled_ancestor())


def expand(files, entry, errors):
    """Inline quoted includes; fail-closed em ciclo/ausente/shape."""
    seen = []

    def rec(name, stack):
        if name in stack:
            errors.append(f"include ciclico: {' -> '.join(stack + [name])}")
            return ""
        if name not in files:
            errors.append(f"include ausente: {name}")
            return ""
        if name.endswith("-shape.dts") and name != entry:
            errors.append(f"shape incluido na closure: {name}")
            return ""
        seen.append(name)
        out = []
        for line in strip_comments(files[name]).splitlines():
            m = re.match(r'\s*#\s*include\s*"([^"]+)"', line)
            if m:
                out.append(rec(m.group(1), stack + [name]))
            elif "/include/" in line:
                errors.append(f"{name}: /include/ bypass")
            elif re.match(r"\s*#", line):
                continue  # dt-bindings angle include / diretiva
            else:
                out.append(line)
        return "\n".join(out)

    return rec(entry, []), seen


def parse(text, errors, where):
    """Merge por path + &label override (semantica dtc p/ status)."""
    root = Node("/", "/", None)
    nodes = {"/": root}
    labels = {}
    refs = []

    def register(node):
        for lab in node.labels:
            if lab in labels and labels[lab] is not node:
                errors.append(f"{where}: label duplicado {lab} "
                              f"({labels[lab].path} e {node.path})")
                # Nao sobrescrever: &lab continua resolvendo p/
                # a 1a definicao (como o dtc, que reprova a 2a);
                # sobrescrever mascarava qual no o phandle usa.
                continue
            labels[lab] = node

    # Tokeniza por { } ; mantendo strings intactas.
    stack = [root]
    buf = ""
    in_str = False
    for ch in text:
        if ch == '"':
            in_str = not in_str
            buf += ch
            continue
        if in_str:
            buf += ch
            continue
        if ch == "{":
            header = " ".join(buf.split())
            buf = ""
            labs = re.findall(rf"({LABEL})\s*:(?!=)", header)
            tail = re.sub(rf"({LABEL}\s*:\s*)+", "", header).strip()
            ref = re.fullmatch(rf"&({LABEL})", tail)
            parent = stack[-1]
            if ref:
                target = labels.get(ref.group(1))
                if target is None:
                    errors.append(
                        f"{where}: override &{ref.group(1)} sem alvo")
                    target = Node(tail, parent.path + "/" + tail,
                                  parent)
                target.labels.update(labs)
                register(target)
                stack.append(target)
                continue
            name = tail or "/"
            if name == "/":
                node = root
            else:
                path = (parent.path.rstrip("/") + "/" + name)
                node = nodes.get(path)
                if node is None:
                    node = Node(name, path, parent)
                    nodes[path] = node
                    parent.children[name] = node
            node.labels.update(labs)
            register(node)
            stack.append(node)
        elif ch == "}":
            buf = ""
            if len(stack) > 1:
                stack.pop()
        elif ch == ";":
            stmt = " ".join(buf.split())
            buf = ""
            # Label(s) de propriedade: "lbl: status = ..." --
            # sem remover, a chave nao casa status/compatible e
            # um okay real some do censo (fail-open, lote 0445).
            stmt = re.sub(rf"^(?:{LABEL}\s*:\s*)+", "", stmt)
            delete = re.fullmatch(r"/delete-property/\s*(\S+)", stmt)
            if delete:
                # Semantica dtc: apagar status="disabled" torna o
                # no disponivel implicito (okay sem a palavra okay).
                # Ignorar a diretiva era fail-open: o checker via
                # disabled onde o DTB final nao tem status nenhum.
                stack[-1].props.pop(delete.group(1), None)
            elif stmt.startswith("/delete-"):
                # /delete-node/ e variantes nao sao modeladas:
                # reprovar em vez de fingir que nao existem.
                errors.append(f"{where}: diretiva nao modelada "
                              f"{stmt!r} em {stack[-1].path} "
                              f"(fail-closed)")
            elif stmt and "=" in stmt:
                key, _, val = stmt.partition("=")
                key, val = key.strip(), val.strip()
                if key in ("status", "compatible") and not re.fullmatch(
                        r'"[^"]*"(\s*,\s*"[^"]*")*', val):
                    # Macro cpp (compatible = EVIL_COMPAT), byte
                    # array ([6f 6b ...]) ou misto escapam do regex
                    # de strings: compats()/status() veem vazio e o
                    # no some do censo, mas cpp/dtc geram a string
                    # real no DTB. So literal entre aspas e auditavel.
                    errors.append(
                        f"{where}: {key} nao-literal em "
                        f"{stack[-1].path}: {val!r} (fail-closed, "
                        f"macro/bytes escondem okay/compatible)")
                stack[-1].props[key] = val
                refs.extend(re.findall(rf"&({LABEL})", val))
            elif stmt:
                stack[-1].props.setdefault(stmt, "")
        else:
            buf += ch
    for ref in sorted(set(refs)):
        if ref not in labels:
            errors.append(f"{where}: phandle &{ref} inexistente "
                          f"nesta unidade")
    return root, labels, refs


def check_texts(files, evidence):
    errors = []
    for key, needle_owner in EVIDENCE_FILES.items():
        if key not in evidence:
            errors.append(f"evidencia ausente: {needle_owner}")
    for compat, (_cap, _drv, key, needle) in DRIVERS.items():
        if needle not in evidence.get(key, ""):
            errors.append(f"okay sem driver provado: {compat} "
                          f"exige {needle!r} em {EVIDENCE_FILES[key]}")
    if "# CONFIG_CPU_IDLE is not set" not in evidence.get(
            "defconfig", ""):
        errors.append("idle-states disponivel mas CPU_IDLE nao "
                      "esta off no defconfig (container sem "
                      "driver viraria cpuidle armado)")

    text, _closure = expand(files, ENTRY, errors)
    root, _labels, _refs = parse(text, errors, ENTRY)
    available = [n for n in root.walk() if n.available()]
    if len(available) < MIN_AVAILABLE:
        errors.append(f"censo: {len(available)} disponiveis "
                      f"(<{MIN_AVAILABLE}, arvore truncada?)")
    explicit = [n for n in available if n.status() in ("okay", "ok")]
    if [sorted(n.labels) for n in explicit] != [["uart0"]]:
        errors.append("okay explicito deve ser so &uart0, veio "
                      f"{[(n.path, sorted(n.labels)) for n in explicit]}")
    counts = collections.Counter()
    regs = {}
    for node in available:
        for compat in node.compats():
            counts[compat] += 1
            if compat not in DRIVERS:
                errors.append(
                    f"disponivel sem driver registrado: {node.path} "
                    f"compatible={compat} (registrar driver+"
                    f"evidencia ou voltar a disabled)")
        reg = node.props.get("reg")
        if reg:
            key = " ".join(reg.split())
            if key in regs and regs[key] is not node:
                errors.append(f"reg duplicado entre disponiveis: "
                              f"{key} em {regs[key].path} e "
                              f"{node.path}")
            regs[key] = node
    for compat, n in sorted(counts.items()):
        if compat in DRIVERS and n > DRIVERS[compat][0]:
            errors.append(f"compatible duplicado entre "
                          f"disponiveis: {compat} x{n} "
                          f"(teto {DRIVERS[compat][0]}: "
                          f"{DRIVERS[compat][1]})")

    shapes = sorted(f for f in files if f.endswith("-shape.dts"))
    if not shapes:
        errors.append("nenhum *-shape.dts no conjunto (censo)")
    for shape in shapes:
        sroot, _sl, _sr = parse(strip_comments(files[shape]),
                                errors, shape)
        scompat = collections.Counter()
        for node in sroot.walk():
            if node.status() in ("okay", "ok"):
                errors.append(f"{shape}: status okay em "
                              f"{node.path} (shape e so disabled)")
            if node.available() and node.path != "/":
                errors.append(
                    f"{shape}: no disponivel {node.path} "
                    f"compatible={node.compats()} (stub com "
                    f"compatible = okay implicito sem driver)")
            for compat in node.compats():
                scompat[compat] += 1
        for compat, n in sorted(scompat.items()):
            if n > 1:
                errors.append(f"{shape}: compatible duplicado "
                              f"{compat} x{n}")
    census = {
        "available": len(available),
        "explicit_okay": [n.path for n in explicit],
        "compats": dict(sorted(counts.items())),
        "shapes": shapes,
    }
    return errors, census


def main():
    files = {p.name: p.read_text()
             for p in sorted(DTS_DIR.glob("*.dts*"))}
    evidence = {}
    for key, rel in EVIDENCE_FILES.items():
        path = ROOT / rel
        if path.is_file():
            evidence[key] = path.read_text()
    errors, census = check_texts(files, evidence)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"PASS: dts-okay-driver ({census['available']} "
          f"disponiveis com driver/evidencia, okay explicito so "
          f"uart0, tetos de duplicado ok, shapes "
          f"{census['shapes']} sem phandle pendurado/label "
          f"duplicado/disponivel)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
