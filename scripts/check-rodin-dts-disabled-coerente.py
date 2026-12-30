#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Coerencia disabled/okay da arvore mesclada mt6899-rodin.dts.

NAO-FLASHABLE, HW=0: validacao host offline; nao autoriza flash,
reboot, slot ou escrita em UFS.

Os checkers existentes olham cada arquivo (providers-disabled) ou
o status isolado de cada no (dtb-status/status-coverage). Nenhum
cruza hierarquia + phandle na arvore FINAL (includes expandidos,
&label overrides mesclados, ultimo status vence -- semantica dtc):

  R1 filho explicitamente "okay"/"ok" sob ancestral "disabled":
     o pai desligado nunca sonda, mas o filho armado vira flip
     silencioso no dia em que o pai for religado, e hoje ja
     contradiz o "explicitamente off" do board DTS.
  R2 no disponivel (okay explicito OU implicito: sem status e sem
     ancestral disabled -- DT trata ausencia como okay) referenciando
     provider efetivamente disabled (status proprio ou de ancestral)
     via clocks/resets/power-domains: probe deferido para sempre
     (provider nunca sonda) ou, pior, relogio/reset/dominio que
     ninguem liga. Correcao e sempre rebaixar o consumidor para
     "disabled", nunca promover o provider a "okay" (sem flip).
  R3 fail-closed estrutural: include ausente/ciclico/fora do dir
     (nas grafias #include "...", # include "..." -- cpp aceita
     espaco apos o #, e descartar a linha escondia o arquivo
     inteiro do merge --, #include <...dtsi> e /include/ "...";
     include computado e #define nao-numerico (corpo
     estrutural { } ; & =/string OU alias de identificador,
     ex. "#define ST status" + 'ST = "okay";' escondia o
     status do merge) idem: nao-provavel reprova; splice cpp
     (barra+newline) e colado antes de tudo, senao
     "sta\\<nl>tus" escondia o status do merge), &label
     override sem alvo, phandle
     clocks/resets/power-domains pendurado (por label ou por
     caminho &{/...}), /delete-node/ ou /delete-property/
     (esconderia um status do merge), status duplicado no mesmo
     bloco (last-wins escondido) e status fora de
     {okay, ok, disabled} reprovam. Label em propriedade
     ("x: status = ...") nao esconde a chave do merge.
     Pisos de censo (nos/disabled/labels/refs) impedem arvore
     truncada de passar verde por nao ter o que conferir.

Consumidor disabled (ou sob ancestral disabled) referenciando
provider disabled e inerte e PASSA -- e o estado normal de quase
toda a arvore rodin. Filho implicito sob pai disabled tambem
passa (pin groups, regulators, ports). So o armado incoerente
reprova.

Censo medido em origin/main 042da56 (noite-0556 lane04): 423 nos,
242 disabled, 1 okay (uart0 -> clk26m implicito), 0 incoerencias
R1/R2 -- nenhuma correcao DTS a rebaixar; este checker trava a
regressao. Se um dia reprovar, rebaixar o consumidor/filho para
"disabled" no mt6899-rodin.dts, nunca promover provider/pai.

Usage: check-rodin-dts-disabled-coerente.py [--dts-dir D]
       [--board mt6899-rodin.dts]
Exit: 0 PASS, 1 FAIL (incoerencia ou nao-provavel).
"""
import argparse
import pathlib
import re
import sys

REF_PROPS = ("clocks", "resets", "power-domains")
OKAY = {"okay", "ok"}
MIN_NODES, MIN_DISABLED, MIN_LABELS, MIN_REFS = 400, 220, 260, 10
LABEL = r"[A-Za-z_][\w-]*"


def strip_comments(text):
    """Blank /* */ and // comments, string-aware, keep newlines."""
    out, i, instr = [], 0, False
    while i < len(text):
        c = text[i]
        if instr:
            out.append(c)
            instr = c != '"'
            i += 1
        elif c == '"':
            instr = True
            out.append(c)
            i += 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = len(text) if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " "
                               for ch in text[i:j]))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = len(text) if j < 0 else j
            out.append(" " * (j - i))
            i = j
        else:
            out.append(c)
            i += 1
    return "".join(out)


class Node:
    def __init__(self, path, name):
        self.path, self.name = path, name
        self.props, self.labels = {}, set()

    def status(self):
        val = self.props.get("status")
        return val.strip().strip('"') if val is not None else None


def expand(dts_dir, name, stack, errors):
    """Inline #include "..." recursively; fail closed on any gap."""
    if name in stack:
        errors.append(f"include ciclico: {' -> '.join(stack + [name])}")
        return ""
    path = (dts_dir / name).resolve()
    if dts_dir.resolve() not in path.parents and path != dts_dir.resolve():
        errors.append(f"include fora do dts-dir: {name}")
        return ""
    if not path.is_file():
        errors.append(f"include ausente: {name}")
        return ""
    # Fase 2 do cpp: barra-invertida+newline some ANTES de
    # comentarios/tokens, em qualquer lugar -- "sta\\<nl>tus"
    # vira status p/ o dtc, e // com continuacao engole a linha
    # seguinte. Sem colar aqui, o splice escondia um
    # status="okay" sob pai disabled do merge (fail-open).
    raw = path.read_text(errors="strict")
    raw = raw.replace("\\\r\n", "").replace("\\\n", "")
    text = strip_comments(raw)
    out = []
    lines = text.splitlines(True)
    i = 0
    while i < len(lines):
        line = lines[i]
        i += 1
        if re.match(r"\s*#\s*define\b", line):
            # O cpp cola barra-invertida+newline ANTES de expandir:
            # corpo estrutural na linha de continuacao faz parte do
            # #define. Olhar so a 1a linha deixava a macro armar
            # status/clocks invisivel (a continuacao virava stmt
            # solto fora de no, ignorado) -- fail-open. Junta a
            # linha logica inteira e confere o corpo todo.
            consumed = 1
            while line.rstrip("\r\n").endswith("\\") \
                    and i < len(lines):
                line = line.rstrip("\r\n")[:-1] + lines[i]
                i += 1
                consumed += 1
            dm = re.match(r"\s*#\s*define\s+[A-Za-z_][\w-]*"
                          r"(\([^)]*\))?\s*(.*)", line, re.S)
            body = (dm.group(2) if dm else "").strip()
            if not dm or dm.group(1) or (body and not re.fullmatch(
                    r"-?(?:0[xX][0-9a-fA-F]+|\d+)[uUlL]*", body)):
                # Macro estrutural expande p/ no/status/clocks no
                # cpp; descartar escondia isso do merge. Idem
                # alias de identificador ("#define ST status" +
                # 'ST = "okay";'): sem caractere estrutural, mas
                # o merge via prop "ST", nao status. So define
                # numerico simples (GIC_SPI 0) e provavel.
                errors.append(f"#define nao provavel (so numerico "
                              f"simples): {' '.join(line.split())!r}")
            out.append("\n" * consumed)
            continue
        # dtc aceita tres grafias de include; ignorar qualquer uma
        # esconderia nos/status do merge (fail-open). <...h> de
        # dt-bindings e so macro; <...dtsi> expande como "...".
        m = re.match(r'\s*(?:#\s*include|/include/)\s*"([^"]+)"',
                     line) \
            or re.match(r"\s*#\s*include\s*<([^>]+\.dtsi?)>", line)
        if m:
            out.append(expand(dts_dir, m.group(1), stack + [name],
                              errors))
        elif re.match(r"\s*#\s*include\b", line) and not \
                re.match(r"\s*#\s*include\s*<[^>]+\.h>", line):
            # Include computado/continuado: cpp expande, o merge
            # nao ve -- fail-open. <...h> de dt-bindings e macro.
            errors.append(f"include nao provavel: {line.strip()!r}")
            out.append("\n")
        elif re.match(r"\s*#", line):
            out.append("\n")  # #define numerico etc: nao e no/prop
        else:
            out.append(line)
    return "".join(out)


def parse(text, errors):
    """Merge nodes by path, &label overrides into their target."""
    nodes = {"/": Node("/", "/")}
    labels = {}
    stack, buf, instr, pathref = [], "", False, False
    block_status = []  # status count per open block (dup = hiding)

    def resolve(header):
        header = " ".join(header.split())
        labs = re.findall(rf"({LABEL})\s*:(?!=)", header)
        tail = re.sub(rf"({LABEL}\s*:\s*)+", "", header).strip()
        if tail.startswith("&{"):
            path = tail[2:].split("}", 1)[0].strip()
            node = nodes.get(path)
            if node is None:
                errors.append(f"&{{{path}}} override sem alvo "
                              "definido")
                node = nodes[path] = Node(path, tail)
            return node, labs
        if tail.startswith("&"):
            lab = tail[1:].split()[0] if tail[1:].split() else ""
            node = labels.get(lab)
            if node is None:
                errors.append(f"&{lab} override sem alvo definido")
                node = Node(f"&{lab}", tail)
                labels[lab] = node
            return node, labs
        if tail == "/":
            return nodes["/"], labs
        name = tail.split()[0] if tail else ""
        if not name:
            errors.append(f"cabecalho de no vazio: {header!r}")
            name = "?"
        parent = stack[-1] if stack else nodes["/"]
        path = ("/" + name) if parent.path == "/" \
            else (parent.path + "/" + name)
        if path not in nodes:
            nodes[path] = Node(path, name)
        return nodes[path], labs

    for c in text:
        if instr:
            buf += c
            instr = c != '"'
        elif pathref:
            # &{/caminho}: as chaves sao da referencia, nao de bloco;
            # trata-las como bloco apagava a propriedade inteira.
            buf += c
            pathref = c != "}"
        elif c == "{" and buf.rstrip().endswith("&"):
            pathref = True
            buf += c
        elif c == '"':
            instr = True
            buf += c
        elif c == "{":
            node, labs = resolve(buf)
            stack.append(node)
            block_status.append(0)
            for lab in labs:
                if lab in labels and labels[lab] is not node:
                    errors.append(f"label {lab} redefinido em "
                                  f"{node.path} (era {labels[lab].path})")
                labels[lab] = node
                node.labels.add(lab)
            buf = ""
        elif c == "}":
            if stack:
                stack.pop()
                block_status.pop()
            else:
                errors.append("} sem { correspondente")
            buf = ""
        elif c == ";":
            stmt = " ".join(buf.split())
            buf = ""
            # Label em propriedade ("x: status = ...") e sintaxe dtc
            # valida; sem tirar o prefixo a chave vira "x: status" e
            # status/clocks//delete-* somem do merge (fail-open).
            stmt = re.sub(rf"^({LABEL}\s*:\s*)+", "", stmt)
            if not stack or not stmt:
                continue
            if stmt.startswith("/delete-"):
                errors.append(f"{stack[-1].path}: {stmt.split()[0]} "
                              "esconderia status do merge")
            elif "=" in stmt:
                key, val = (s.strip() for s in stmt.split("=", 1))
                if key == "status":
                    block_status[-1] += 1
                    if block_status[-1] > 1:
                        errors.append(
                            f"{stack[-1].path}: status duplicado no "
                            "mesmo bloco (last-wins escondido)")
                    if not re.fullmatch(r'"[^"]*"', val) or \
                            val.strip('"') not in OKAY | {"disabled"}:
                        errors.append(
                            f"{stack[-1].path}: status invalido {val!r}")
                stack[-1].props[key] = val
            else:
                stack[-1].props[stmt] = ""
        else:
            buf += c
    if stack:
        errors.append(f"{len(stack)} bloco(s) nao fechado(s)")
    if pathref:
        errors.append("referencia &{/...} nao fechada")
    return nodes, labels


def ancestors(nodes, node):
    out, path = [], node.path.rsplit("/", 1)[0] or "/"
    while True:
        if path in nodes:
            out.append(nodes[path])
        if path == "/":
            return out
        path = path.rsplit("/", 1)[0] or "/"


def check(text, errors=None):
    """R1/R2/R3 + censo sobre o texto ja expandido (includes inline).

    Separado de main() p/ prova mutante em memoria importar a regra
    sem materializar arvore em disco. Retorna (errors, stats).
    """
    errors = [] if errors is None else errors
    nodes, labels = parse(text, errors)

    def disabled_ancestors(node):
        return [a for a in ancestors(nodes, node)
                if a.status() == "disabled"]

    def eff_disabled(node):
        return node.status() == "disabled" or \
            bool(disabled_ancestors(node))

    refs = 0
    for node in sorted(nodes.values(), key=lambda n: n.path):
        # R1: filho armado sob pai desligado.
        if node.status() in OKAY and disabled_ancestors(node):
            anc = disabled_ancestors(node)[0]
            errors.append(
                f"R1 {node.path} status={node.status()!r} sob "
                f"ancestral disabled {anc.path} (rebaixar o filho "
                "para disabled, nunca promover o pai)")
        # R2/R3: refs de provider, so consumidor disponivel reprova;
        # phandle pendurado reprova sempre (dtc tambem reprovaria).
        available = not eff_disabled(node)
        for prop in REF_PROPS:
            val = node.props.get(prop)
            if not val:
                continue
            # Phandle por label (&pd) ou por caminho (&{/soc/pd});
            # so o primeiro era visto, o segundo passava sem R2/R3.
            for path_ref, lab in re.findall(
                    rf"&(?:\{{([^}}]*)\}}|({LABEL}))", val):
                refs += 1
                target = nodes.get(path_ref) if path_ref else \
                    labels.get(lab)
                shown = f"&{{{path_ref}}}" if path_ref else f"&{lab}"
                if target is None:
                    errors.append(
                        f"R3 {node.path} {prop} -> {shown} pendurado "
                        "(alvo inexistente na arvore mesclada)")
                elif available and eff_disabled(target):
                    errors.append(
                        f"R2 {node.path} disponivel "
                        f"(status={node.status()!r}) {prop} -> "
                        f"{shown} ({target.path}) provider disabled "
                        "(rebaixar o consumidor para disabled, "
                        "nunca promover o provider)")

    disabled = sum(1 for n in nodes.values()
                   if n.status() == "disabled")
    if len(nodes) < MIN_NODES:
        errors.append(f"censo: {len(nodes)} nos (<{MIN_NODES})")
    if disabled < MIN_DISABLED:
        errors.append(f"censo: {disabled} disabled (<{MIN_DISABLED})")
    if len(labels) < MIN_LABELS:
        errors.append(f"censo: {len(labels)} labels (<{MIN_LABELS})")
    if refs < MIN_REFS:
        errors.append(f"censo: {refs} refs clocks/resets/"
                      f"power-domains (<{MIN_REFS})")

    stats = {"nodes": len(nodes), "disabled": disabled,
             "labels": len(labels), "refs": refs,
             "okay": [n.path for n in nodes.values()
                      if n.status() in OKAY]}
    return errors, stats


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dts-dir", type=pathlib.Path, default=None)
    ap.add_argument("--board", default="mt6899-rodin.dts")
    args = ap.parse_args()
    dts_dir = args.dts_dir or (pathlib.Path(__file__).resolve()
                               .parents[1] / "arch/arm64/boot/dts"
                               / "mediatek")
    errors = []
    if not (dts_dir / args.board).is_file():
        print(f"FAIL: board DTS ausente: {dts_dir / args.board}",
              file=sys.stderr)
        return 1
    text = expand(dts_dir, args.board, [], errors)
    errors, stats = check(text, errors)
    if errors:
        for err in errors:
            print(f"FAIL: {err}", file=sys.stderr)
        return 1
    print(f"dts-disabled-coerente OK: {stats['nodes']} nos, "
          f"{stats['disabled']} disabled, okay={stats['okay']}, "
          f"{stats['labels']} labels, {stats['refs']} refs "
          "clocks/resets/power-domains, 0 incoerencias R1/R2 "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
