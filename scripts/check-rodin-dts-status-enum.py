#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed pin do enum de status DTS/binding (rodin MT6899, 7.3).

NAO-FLASHABLE, HW=0, sem flip: nenhum status e alterado aqui.

O buraco: gpu/xsphy/mtu3/xhci sao os unicos bindings com
status enum [disabled, okay] (os demais sao const disabled ou
enum [disabled]).  O enum sozinho nao prova nada -- um flip
so-DTS disabled->okay e "valido" para o schema, e os expanders
de fonte existentes (dts-integrity, dts-disabled-coerente,
dts-okay-driver) descartam #include <...> nao-dt-bindings, logo
um flip escondido num header angle-incluido (cpp resolve via
-I include/, dtc mescla, last-wins) passava nas guardas de
fonte e so morria no checker de DTB do build.  /delete-node/
no topo tambem e pulado em silencio pelo parser do
dts-integrity (redefinir sem status = implicit-okay).

Este checker fecha a camada de fonte, sem depender de dtc:

  B1 censo fechado: exatamente os 4 bindings pinados podem ter
     enum contendo "okay"; enum novo/ampliado, const diferente de
     "disabled" (okay ou fora do enum), schema de status sem
     const/enum (type/oneOf/pattern aberto aceita qualquer valor)
     ou valor fora de {disabled, okay} em qualquer binding = FAIL.
     Binding pinado que perde o enum = FAIL (mudar o gate exige
     atualizar o pin no mesmo patch, revisado).
  B2 gate allOf intacto nos 4: status=okay exige TODOS os
     providers e status=disabled proibe TODOS (conjuntos iguais
     e nao-vazios); exemplo com status="okay" = FAIL. Forma
     exata do branch: if so pode ser properties.status.const +
     required=[status] e then so required (okay) ou
     not/anyOf de required unitarios (disabled) -- condicao
     extra no if (ex.: required de prop inexistente) faz o
     then nunca disparar e o gate vira decoracao (lote 0396).
  D1 todo status em arch/arm64/boot/dts/mediatek/*.{dts,dtsi}
     (closure ou nao, shape incluso) e string simples
     "disabled", exceto exatamente um "okay" em
     mt6899-rodin.dts (pin &uart0).  "ok", macro, multi-string,
     status booleano ou celula = FAIL.
  D2 bypass de expansao proibido em qualquer DTS/DTSI:
     #include <...> fora de dt-bindings/ (header dt-bindings
     incluido e censado recursivamente: so diretiva/define
     numerico, sem status/bloco -- override tardio escondido
     nele mesclava no dtc fora do censo, lote 0446), /include/,
     /delete-node/, /delete-property/, /plugin/ = FAIL.
     Backslash-newline (splice do cpp) tambem, checado no texto
     CRU: o cpp junta linhas antes de lexar comentarios, logo
     splice dentro de comentario fecha o bloco p/ ele mas nao p/
     este checker (decoy com * + backslash-newline + / escondia
     override tardio &uart0 disabled, lote 0424); checar pos-lex
     nao ve o splice apagado junto com o comentario. Censo na
     main: 0 splices crus, proibir nao gera falso positivo.
  D3 anti-decoy de pre-processador (lane10 produtividade-1941):
     o cpp roda antes do dtc, mas este checker lia o texto cru.
     Provado em 5ba6784: "#define S(x) sta##tus = x;" + S("okay")
     num no disabled passava (flip invisivel ao regex D1),
     "#if 0 &uart0 { status=\"okay\"; } #endif" passava como o
     unico okay (console morto no DTB) e status dentro de string
     literal reprovava (decoy falso). Agora: lexer apaga
     comentarios e substitui cada string por placeholder (so o
     valor real de status/#include e resolvido), comentario ou
     string sem fechar = FAIL, "##" proibido e diretiva cpp so
     na allowlist exata medida na arvore (include, os 3 defines
     numericos GIC_SPI/GIC_PPI/IRQ_TYPE_LEVEL_HIGH e o par
     #ifndef/#endif deles); #if/#ifdef/#undef/#define novo = FAIL.
     A guarda #ifndef so pode conter o #define do proprio nome:
     envolver o &uart0 okay em #ifndef GIC_SPI (ja definido pelo
     include anterior) passava com okay=1 mas o cpp excluia o
     bloco (console morto, lote 0424); outro conteudo na guarda,
     #endif orfao ou guarda sem fechar = FAIL.
  D4 o okay tem que ser o FINAL: exatamente um override
     &uart0 { ... } em todos os arquivos (o do board, okay) e
     no maximo uma definicao serial@11001000 { (existencia
     e do piso de censo + checker de DTB). Override
     posterior &uart0 { status=\"disabled\"; } (direto, via
     include tardio ou &{/soc/serial@11001000}) passava com
     okay=1 no censo mas last-wins desligava o console.
  Piso ratchet exato: >=408 status disabled (405 HEAD 7ad134b +1 suspend lote A +2 stubs L4;
  folga = remocao silenciosa de status, L1 coord3), >=60 bindings.
  D1 e recursivo e cobre .dtso; o unico okay tem que ser o bloco
  &uart0 do board (swap uart0-off/outro-okay reprova nesta camada).

Usage: check-rodin-dts-status-enum.py [--root DIR]
Exit 0 = PASS, 1 = FAIL.
"""
import argparse
import re
import sys
from pathlib import Path

try:
    import yaml
except ImportError:
    print("FAIL: PyYAML ausente; censo de bindings nao provado "
          "(fail-closed)")
    sys.exit(1)

DTS_DIR = "arch/arm64/boot/dts/mediatek"
BINDINGS_DIR = "Documentation/devicetree/bindings"
BOARD = "mt6899-rodin.dts"
# Unicos bindings autorizados a descrever status="okay" (gate B2).
PINNED_ENUM_OKAY = {
    "gpu/mediatek,mt6899-mali.yaml",
    "phy/mediatek,mt6899-xsphy.yaml",
    "usb/mediatek,mt6899-mtu3.yaml",
    "usb/mediatek,mt6899-xhci.yaml",
}
ALLOWED = {"disabled", "okay"}


PINNED_DEFINES = {"GIC_SPI": "0", "GIC_PPI": "1",
                  "IRQ_TYPE_LEVEL_HIGH": "4"}
PINNED_IFNDEF = {"GIC_SPI", "IRQ_TYPE_LEVEL_HIGH"}
STRING_RE = re.compile(r'"@S(\d+)@"')


def lex(text, fname, errors):
    """Apaga comentarios e troca cada string por "@S<idx>@".

    Devolve (codigo, strings). Status/include dentro de comentario
    ou de string literal (decoy) some do censo; o valor real e
    resolvido pelo indice. Comentario/string sem fechar e FAIL:
    o cpp reprova, entao o checker nao pode aprovar o truncado.
    """
    out, strings, i, n = [], [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                errors.append(f"D3 {fname}: comentario /* sem fechar "
                              "(cpp reprova; truncado nao passa)")
                j = n - 2
            seg = text[i:j + 2]
            out.append("".join("\n" if c == "\n" else " "
                               for c in seg))
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] not in '"\n':
                j += 2 if text[j] == "\\" else 1
            if j >= n or text[j] != '"':
                errors.append(f"D3 {fname}: string sem fechar "
                              "(cpp reprova; truncado nao passa)")
                strings.append(text[i + 1:j])
                out.append('"@S%d@"' % (len(strings) - 1))
                i = j
            else:
                strings.append(text[i + 1:j])
                out.append('"@S%d@"' % (len(strings) - 1))
                i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out), strings


def resolve(code, strings):
    """Expande placeholders de volta (so p/ mensagem de erro)."""
    return STRING_RE.sub(
        lambda m: '"%s"' % strings[int(m.group(1))], code)


def check_directives(code, fname, errors):
    """D3: so a allowlist cpp medida na arvore; resto e decoy."""
    if "##" in code:
        errors.append(f"D3 {fname}: token-paste ## proibido "
                      "(sta##tus esconde o flip do regex D1)")
    guard = None
    for line in code.splitlines():
        m = re.match(r"\s*#\s*([A-Za-z_]\w*)(.*)$", line)
        # Propriedade DTS (#address-cells, #mediatek,larb-cells)
        # nao e diretiva: nome colado em -/,/. e propriedade.
        directive = bool(m) and m.group(2)[:1] not in ("-", ",", ".")
        if guard is not None:
            # Guarda pinada so envolve o #define do proprio nome
            # (forma medida na arvore). Qualquer outro conteudo
            # pode ser excluido pelo cpp se o nome ja veio definido
            # de include anterior: o censo contaria status/no que
            # o DTB nao tem (lote 0424, &uart0 okay decoy).
            if directive and m.group(1) == "endif" \
                    and not m.group(2).strip():
                guard = None
            elif directive and m.group(1) == "define":
                dm = re.fullmatch(r"(\w+)\s+(\S+)",
                                  m.group(2).strip())
                if not dm or dm.group(1) != guard or \
                        PINNED_DEFINES.get(dm.group(1)) != dm.group(2):
                    errors.append(
                        f"D3 {fname}: #define dentro de #ifndef "
                        f"{guard} nao e o define pinado do proprio "
                        "nome (guarda cpp = decoy)")
            elif line.strip():
                errors.append(
                    f"D3 {fname}: conteudo dentro de #ifndef "
                    f"{guard} alem do #define pinado (cpp pode "
                    "excluir o bloco; censo contaria o que o DTB "
                    "nao tem)")
            continue
        if not directive:
            continue
        if m.group(1) == "include":
            continue
        name, rest = m.group(1), m.group(2).strip()
        if name == "define":
            dm = re.fullmatch(r"(\w+)\s+(\S+)", rest)
            if not dm or PINNED_DEFINES.get(dm.group(1)) != dm.group(2):
                errors.append(
                    f"D3 {fname}: #define {rest!r} fora da allowlist "
                    f"{sorted(PINNED_DEFINES)} (macro nova pode "
                    "gerar/renomear status apos o censo)")
        elif name == "ifndef":
            if rest not in PINNED_IFNDEF:
                errors.append(f"D3 {fname}: #ifndef {rest!r} fora "
                              "da allowlist (guarda cpp = decoy)")
            guard = rest
        elif name == "endif":
            errors.append(f"D3 {fname}: #endif {rest!r} sem "
                          "#ifndef correspondente (guarda cpp = "
                          "decoy)")
        else:
            errors.append(f"D3 {fname}: diretiva #{name} proibida "
                          "(#if 0 esconde o unico okay do DTB; "
                          "cpp decide, censo nao ve)")
    if guard is not None:
        errors.append(f"D3 {fname}: #ifndef {guard} sem #endif "
                      "(cpp reprova; truncado nao passa)")


def check_dt_bindings_headers(root, seeds, errors):
    """D2: header dt-bindings angle-incluido tambem entra no DTB.

    O cpp inclui o header verbatim: um override tardio
    &uart0 { status = "disabled"; } (ou no novo com okay) num
    include/dt-bindings/*.h mesclava no dtc sem aparecer no
    censo mediatek/ (lote 0446). Header legitimo so tem
    diretivas cpp e defines numericos: qualquer linha fora de
    diretiva, ou { } ; status ## em qualquer linha (inclusive
    corpo de #define invocado depois no DTS), e FAIL. Include
    aninhado e seguido recursivamente; ausente ou resolvendo
    fora de include/dt-bindings/ e FAIL (fail-closed).
    """
    base = (root / "include" / "dt-bindings").resolve()
    queue, seen = list(seeds), set()
    while queue:
        path = queue.pop().resolve()
        if path in seen:
            continue
        seen.add(path)
        if base not in path.parents:
            errors.append(
                f"D2 header {path} fora de include/dt-bindings/ "
                "(angle include escapa do censo)")
            continue
        try:
            raw = path.read_text(errors="strict")
        except OSError as exc:
            errors.append(f"D2 header dt-bindings ilegivel: {exc}")
            continue
        if re.search(r"\\[ \t]*\r?\n", raw):
            errors.append(
                f"D2 {path.name}: backslash-newline em header "
                "dt-bindings proibido (splice esconde conteudo)")
        code, strings = lex(raw, path.name, errors)
        if re.search(r"(?<![\w-])status\b|[{};]|##|/delete-node/|"
                     r"/delete-property/|/include/|/plugin/", code):
            errors.append(
                f"D2 {path.name}: header dt-bindings com status/"
                "bloco/; /## (no ou override escondido do censo "
                "mediatek/; header so pode ter define numerico)")
        for line in code.splitlines():
            if line.strip() and not re.match(r"\s*#", line):
                errors.append(
                    f"D2 {path.name}: linha fora de diretiva cpp "
                    f"em header dt-bindings: {line.strip()!r} "
                    "(conteudo DTS escondido do censo)")
                break
        for m in re.finditer(r'#\s*include\s*"@S(\d+)@"', code):
            queue.append(path.parent / strings[int(m.group(1))])
        for m in re.finditer(r"#\s*include\s*<([^>]+)>", code):
            queue.append(root / "include" / m.group(1))


def check_dts(root, min_disabled, errors):
    dts_dir = root / DTS_DIR
    files = sorted(p for pat in ("*.dts", "*.dtsi", "*.dtso")
                   for p in dts_dir.rglob(pat))
    if not files:
        errors.append(f"D1 nenhum DTS/DTSI em {DTS_DIR} (fail-closed)")
        return 0, 0
    disabled = okay = 0
    header_seeds = []
    board_code, board_strings = "", []
    uart0_overrides = serial0_defs = 0
    for path in files:
        raw = path.read_text(errors="strict")
        if re.search(r"\\[ \t]*\r?\n", raw):
            errors.append(
                f"D2 {path.name}: backslash-newline (splice do "
                "cpp) no texto cru proibido (cpp junta linhas "
                "antes de lexar comentario/string; splice dentro "
                "de comentario fecha o bloco p/ o cpp e esconde "
                "status/override do censo pos-lex, lote 0424)")
        code, strings = lex(raw, path.name, errors)
        check_directives(code, path.name, errors)
        uart0_overrides += len(re.findall(
            r"&\s*uart0\s*\{", code))
        serial0_defs += len(re.findall(
            r"(?<![\w-])serial@11001000\s*\{", code))
        if re.search(r"&\s*\{[^}]*serial@11001000", code):
            errors.append(
                f"D4 {path.name}: override por path "
                "&{...serial@11001000} proibido (last-wins "
                "desliga o uart0 fora do censo &uart0)")
        if path.name == BOARD:
            board_code, board_strings = code, strings
        for m in re.finditer(
                r'#\s*include\s*"@S(\d+)@"', code):
            # L9 G1/G2: include quoted com caminho (../, sub/) sai
            # do dir varrido por todos os checkers de fonte, mas o
            # cpp/dtc resolve relativo ao arquivo: flip/no inteiro
            # escondido fora do censo. So basename .dtsi existente
            # no conjunto varrido (medido: 32 includes assim).
            inc = strings[int(m.group(1))]
            if not re.fullmatch(r"[\w.-]+\.dtsi", inc) or \
                    inc not in {q.name for q in files}:
                errors.append(
                    f"D2 {path.name}: #include \"{inc}\" fora do "
                    "conjunto varrido (so basename .dtsi existente "
                    "em mediatek/; caminho escapa do censo)")
        for m in re.finditer(r'#\s*include\s*<([^>]+)>', code):
            if not m.group(1).startswith("dt-bindings/"):
                errors.append(
                    f"D2 {path.name}: #include <{m.group(1)}> fora de "
                    "dt-bindings/ (expansores de fonte descartam angle "
                    "include; flip escondido passaria)")
            else:
                header_seeds.append(root / "include" / m.group(1))
        for tok in ("/include/", "/delete-node/", "/delete-property/",
                    "/plugin/"):
            if tok in code:
                errors.append(
                    f"D2 {path.name}: {tok} proibido (esconde status "
                    "do merge; redefinir sem status = implicit-okay)")
        assigns = re.findall(r'(?<![\w-])status\s*=\s*([^;]+);', code)
        tokens = len(re.findall(r'(?<![\w-])status\b', code))
        if tokens != len(assigns):
            errors.append(
                f"D1 {path.name}: {tokens} tokens status vs "
                f"{len(assigns)} atribuicoes (status booleano/sem =)")
        for raw in assigns:
            val = raw.strip()
            m = re.fullmatch(r'"@S(\d+)@"', val)
            if not m:
                errors.append(
                    f"D1 {path.name}: status = "
                    f"{resolve(val, strings)!r} nao e string "
                    "simples (macro/multi-string/celula = flip oculto)")
                continue
            sval = strings[int(m.group(1))]
            if sval == "disabled":
                disabled += 1
            elif sval == "okay":
                okay += 1
                if path.name != BOARD:
                    errors.append(
                        f"D1 {path.name}: status=\"okay\" fora do pin "
                        f"&uart0 em {BOARD} (flip so-DTS proibido)")
            else:
                errors.append(
                    f"D1 {path.name}: status={sval!r} fora de "
                    "{disabled, okay} (\"ok\" legado tambem habilita)")
    check_dt_bindings_headers(root, header_seeds, errors)
    if uart0_overrides != 1:
        errors.append(
            f"D4 exatamente 1 override &uart0 exigido, achados "
            f"{uart0_overrides} (override posterior last-wins "
            "desliga o console com okay=1 no censo)")
    if serial0_defs > 1:
        errors.append(
            f"D4 no maximo 1 definicao serial@11001000, "
            f"achadas {serial0_defs} (redefinicao mescla e pode "
            "desligar o uart0 fora do pin &uart0)")
    bm = re.search(
        r'&uart0\s*\{\s*status\s*=\s*"@S(\d+)@"\s*;\s*\}',
        board_code)
    if not bm or board_strings[int(bm.group(1))] != "okay":
        errors.append(
            "D1 unico okay nao e &uart0 { status = \"okay\"; } no "
            "board (swap uart0-off/outro-okay = flip silencioso)")
    if okay != 1:
        errors.append(
            f"D1 exatamente 1 status=\"okay\" (&uart0) exigido, "
            f"achados {okay}")
    if disabled < min_disabled:
        errors.append(
            f"D1 censo {disabled} disabled < piso {min_disabled} "
            "(arvore stub/parcial nao passa)")
    return disabled, okay


def status_schemas(node, out):
    """Coleta schemas de propriedade status (topo ou filho aninhado).

    Condicoes allOf/if/then NAO sao schema da propriedade: o
    const okay do gate nao conta como const okay do binding.
    """
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict) and isinstance(
                props.get("status"), dict):
            out.append(props["status"])
        for key, val in node.items():
            if key not in ("allOf", "if", "then", "else", "not"):
                status_schemas(val, out)
    elif isinstance(node, list):
        for val in node:
            status_schemas(val, out)


def gate_sets(doc):
    """(providers exigidos se okay, proibidos se disabled) do allOf.

    So branch na forma exata pinada conta: qualquer chave extra
    no if (required/properties a mais = condicao que nunca casa,
    then morto), no then ou no not (conjuncao extra enfraquece
    a proibicao) faz o branch nao contribuir, e o B2 reprova
    por conjunto vazio/divergente (fail-closed, lote 0396).
    """
    need, forbid = set(), set()
    for branch in doc.get("allOf") or []:
        if not isinstance(branch, dict) or \
                set(branch) != {"if", "then"}:
            continue
        cond, then = branch["if"], branch["then"]
        if not isinstance(cond, dict) or not isinstance(then, dict):
            continue
        const = ((cond.get("properties") or {}).get("status")
                 or {}).get("const")
        if const not in ALLOWED or cond != {
                "properties": {"status": {"const": const}},
                "required": ["status"]}:
            continue
        if const == "okay":
            req = then.get("required")
            if set(then) == {"required"} and isinstance(req, list) \
                    and req and all(isinstance(v, str) for v in req):
                need |= set(req)
        else:
            neg = then.get("not")
            if set(then) != {"not"} or not isinstance(neg, dict) \
                    or set(neg) != {"anyOf"} \
                    or not isinstance(neg.get("anyOf"), list) \
                    or not neg["anyOf"]:
                continue
            alts = neg["anyOf"]
            if all(isinstance(a, dict) and set(a) == {"required"}
                   and isinstance(a["required"], list)
                   and len(a["required"]) == 1
                   and isinstance(a["required"][0], str)
                   for a in alts):
                forbid |= {a["required"][0] for a in alts}
    return need, forbid


def check_bindings(root, min_bindings, errors):
    base = root / BINDINGS_DIR
    files = sorted(base.rglob("*.yaml"))
    if len(files) < min_bindings:
        errors.append(
            f"B1 censo {len(files)} bindings < piso {min_bindings} "
            "(fail-closed)")
    seen_pinned = set()
    for path in files:
        rel = path.relative_to(base).as_posix()
        try:
            doc = yaml.safe_load(path.read_text(errors="strict"))
        except Exception as exc:  # YAML quebrado nao prova nada
            errors.append(f"B1 {rel}: YAML ilegivel: {exc}")
            continue
        if not isinstance(doc, dict):
            continue
        schemas = []
        status_schemas(doc, schemas)
        for schema in schemas:
            if "const" in schema and schema.get("const") != "disabled":
                errors.append(
                    f"B1 {rel}: status const "
                    f"{schema.get('const')!r} proibido (so const "
                    "disabled; okay/fora do enum = flip com "
                    "schema valido)")
            enum = schema.get("enum")
            if enum is None:
                if "const" not in schema:
                    errors.append(
                        f"B1 {rel}: status sem const disabled nem "
                        "enum pinado (schema aberto type/oneOf/"
                        "pattern aceita valor fora de "
                        "{disabled, okay})")
                continue
            if not isinstance(enum, list) or not enum or \
                    not all(isinstance(v, str) for v in enum):
                errors.append(
                    f"B1 {rel}: status enum {enum!r} nao e lista "
                    "nao-vazia de strings (fail-closed)")
                continue
            vals = set(enum)
            if not vals <= ALLOWED:
                errors.append(
                    f"B1 {rel}: status enum {sorted(vals)} fora de "
                    "{disabled, okay}")
            if "okay" in vals:
                if rel not in PINNED_ENUM_OKAY:
                    errors.append(
                        f"B1 {rel}: enum com okay fora do censo pinado "
                        f"{sorted(PINNED_ENUM_OKAY)} (flip so-DTS "
                        "ganharia schema valido sem revisao)")
                elif vals != ALLOWED:
                    errors.append(
                        f"B1 {rel}: enum pinado deve ser exatamente "
                        f"[disabled, okay], veio {sorted(vals)}")
                else:
                    seen_pinned.add(rel)
        if rel in PINNED_ENUM_OKAY and rel in seen_pinned:
            need, forbid = gate_sets(doc)
            if not need or need != forbid:
                errors.append(
                    f"B2 {rel}: gate allOf quebrado: okay exige "
                    f"{sorted(need)}, disabled proibe {sorted(forbid)} "
                    "(flip so-DTS sem provider passaria no schema)")
        for example in doc.get("examples") or []:
            if isinstance(example, str) and re.search(
                    r'status\s*=\s*"okay"', example):
                errors.append(
                    f"B2 {rel}: exemplo com status=\"okay\" "
                    "(exemplo e so disabled, HW=0)")
    missing = PINNED_ENUM_OKAY - seen_pinned
    if missing:
        errors.append(
            f"B1 bindings pinados sem enum [disabled, okay]: "
            f"{sorted(missing)} (mudar o gate exige atualizar o pin "
            "no mesmo patch)")
    return len(files)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=(
        Path(__file__).resolve().parent.parent))
    ap.add_argument("--min-disabled", type=int, default=408)
    ap.add_argument("--min-bindings", type=int, default=60)
    args = ap.parse_args(argv)
    errors = []
    disabled, okay = check_dts(args.root, args.min_disabled, errors)
    nbind = check_bindings(args.root, args.min_bindings, errors)
    for err in errors:
        print(f"FAIL: {err}")
    if errors:
        print(f"FAIL: {len(errors)} erro(s) status-enum "
              "(NAO-FLASHABLE, HW=0)")
        return 1
    print(f"PASS: status-enum pinado (disabled={disabled} okay={okay} "
          f"&uart0, bindings={nbind}, enum-okay so "
          "gpu/xsphy/mtu3/xhci com gate allOf; NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
