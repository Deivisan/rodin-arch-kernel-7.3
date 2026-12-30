#!/usr/bin/env python3
"""Restantes de binding rodin (kernel 7.3 MT6899, NAO-FLASHABLE, HW=0).

Consolida, fail-closed, as tres fontes ja versionadas no repo:
  scripts/ci/rodin-binding-restantes.tsv   lista regenerada (esta lane)
  scripts/ci/rodin-compatible-sem-schema.tsv  ratchet sem-schema (2)
  scripts/ci/dt-binding-exceptions.txt     excecoes fracas (0)
  scripts/ci/dt-binding-baseline.txt       violacoes dt-validate (2)
Divergencia entre a lista e qualquer fonte = FAIL nomeando o item.
Nao substitui dt_binding_check/dtbs_check fase B
(scripts/ci/dt-binding-upstream.sh): prova consistencia offline.

Uso (raiz do repo):
  python3 scripts/check-rodin-binding-restantes.py
  python3 scripts/check-rodin-binding-restantes.py --strict-restantes
  python3 scripts/check-rodin-binding-restantes.py \
      --bindings-dir Documentation/devicetree/bindings \
      --compatibles compatibles.txt
Exit 0 = PASS, 1 = FAIL (nomeando), 2 = uso/entrada invalida.
"""
import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TIPOS = {"sem-schema-cobertura", "excecao-fraca-restante",
         "baseline-dt-validate"}
# $refs upstream vistos na cobertura laneA; fase B resolve no upstream.
UPSTREAM_REFS = {
    "/schemas/types.yaml",
    "/schemas/i2c/i2c-controller.yaml",
    "/schemas/spi/spi-controller.yaml",
    "/schemas/spmi/spmi.yaml",
    "/schemas/regulator/regulator.yaml",
    "/schemas/regulator/mediatek,mt6363-regulator.yaml",
}
# Chave YAML pode vir entre aspas ou com espaco antes dos dois-pontos
# ('$ref': x / $ref : x); exigir "$ref:" literal deixava $ref quebrado
# escapar da checagem (fail-open, lane 0377).
REF_RE = re.compile(r"""['"]?\$ref['"]?\s*:\s*['"]?([^'"\s]+)['"]?""")
COMPAT_RE = r"[a-z0-9][a-z0-9._-]*,[a-z0-9][a-z0-9._-]*"


def check_lista(path):
    erros, contagem, vistos, por_tipo = [], {}, set(), {}
    linhas = Path(path).read_text(encoding="utf-8").splitlines()
    if not linhas or linhas[0].split("\t") != [
            "compatible", "tipo", "fonte", "acao_dt_binding_check"]:
        return [f"lista: cabecalho invalido em {path}"], contagem, por_tipo
    for n, linha in enumerate(linhas[1:], start=2):
        if not linha.strip():
            erros.append(f"lista:{n}: linha vazia")
            continue
        campos = linha.split("\t")
        if len(campos) != 4 or not all(c.strip() for c in campos):
            erros.append(f"lista:{n}: esperado 4 campos nao vazios: {linha!r}")
            continue
        comp, tipo = campos[0].strip(), campos[1].strip()
        if tipo not in TIPOS:
            erros.append(f"lista:{n}: tipo desconhecido {tipo!r} ({comp})")
        if (comp, tipo) in vistos:
            erros.append(f"lista:{n}: duplicado {comp} [{tipo}]")
        vistos.add((comp, tipo))
        por_tipo.setdefault(tipo, set()).add(comp)
        contagem[tipo] = contagem.get(tipo, 0) + 1
    if not vistos:
        erros.append("lista: nenhum item (lista vazia nao prova nada)")
    return erros, contagem, por_tipo


def _linhas_dados(path):
    return [ln for ln in Path(path).read_text(encoding="utf-8").splitlines()
            if ln.strip() and not ln.startswith("#")]


def _conjunto_fonte(rotulo, itens, erros):
    """Conjunto da fonte; duplicado nao colapsa em silencio (fail-open)."""
    vistos = set()
    for item in itens:
        if item in vistos:
            erros.append(f"cruzado {rotulo}: duplicado {item} "
                         f"(ratchet nao mascara item removido/resolvido)")
        vistos.add(item)
    return vistos


def check_cruzado(por_tipo, ratchet, exceptions, baseline):
    """Lista x fontes versionadas: conjuntos exatos nos dois sentidos."""
    erros = []
    if ratchet:
        fonte = _conjunto_fonte(
            "ratchet",
            [ln.split("\t")[0].strip() for ln in _linhas_dados(ratchet)],
            erros)
        lista = por_tipo.get("sem-schema-cobertura", set())
        for c in sorted(fonte - lista):
            erros.append(f"cruzado ratchet: {c} sem schema no ratchet "
                         f"mas fora da lista de restantes")
        for c in sorted(lista - fonte):
            erros.append(f"cruzado ratchet: {c} na lista sem-schema "
                         f"mas fora do ratchet (coberto/removido? apagar)")
    if exceptions:
        fonte = _conjunto_fonte(
            "exceptions",
            ["schema:" + ln.split("\t")[0].strip()
             for ln in _linhas_dados(exceptions)], erros)
        lista = por_tipo.get("excecao-fraca-restante", set())
        for c in sorted(fonte - lista):
            erros.append(f"cruzado exceptions: {c} excecao fraca "
                         f"mas fora da lista de restantes")
        for c in sorted(lista - fonte):
            erros.append(f"cruzado exceptions: {c} na lista excecao-fraca "
                         f"mas fora das exceptions (endurecido? apagar)")
    if baseline:
        violacoes = _linhas_dados(baseline)
        lista = por_tipo.get("baseline-dt-validate", set())
        # Forma exata "no@addr (compatible): msg"; compatible pode nao
        # ter virgula (generico). Linha fora da forma, duplicada ou
        # conjunto divergente = FAIL: contar linhas deixava trocar uma
        # violacao por outra (duplicada/sem compatible) em silencio.
        extraidos = []
        for ln in violacoes:
            m = re.match(r"\S+\s+\(([a-z0-9][a-z0-9._-]*"
                         r"(?:,[a-z0-9][a-z0-9._-]*)?)\)\s*:", ln)
            if not m:
                erros.append(f"cruzado baseline: violacao sem compatible "
                             f"parseavel 'no@addr (compatible): ...': {ln!r}")
                continue
            extraidos.append(m.group(1))
        fonte = _conjunto_fonte("baseline", extraidos, erros)
        for c in sorted(fonte - lista):
            erros.append(f"cruzado baseline: violacao de {c} "
                         f"fora da lista de restantes")
        for c in sorted(lista - fonte):
            erros.append(f"cruzado baseline: {c} na lista baseline "
                         f"mas sem violacao na baseline "
                         f"(resolvida? apagar dos dois)")
    return erros


def _sem_block_scalars(texto):
    """Apaga o conteudo de block scalars (| e >) mantendo as linhas.

    'const: vendor,modelo' dentro de description: | / examples: - |
    e texto livre, nao chave YAML: contava como cobertura de binding
    inexistente (fail-open, lote 0399). Linha em branco nao encerra o
    bloco; dedent para o nivel da chave (ou acima) encerra.
    """
    saida, bloco_indent = [], None
    for ln in texto.splitlines():
        if bloco_indent is not None:
            if not ln.strip() or len(ln) - len(ln.lstrip()) > bloco_indent:
                saida.append("")
                continue
            bloco_indent = None
        m = re.match(r"^([ \t]*)(?:-\s+)?[^#\n]*:\s*[|>][+-]?\d*"
                     r"\s*(?:#.*)?$", ln) or \
            re.match(r"^([ \t]*)-\s*[|>][+-]?\d*\s*(?:#.*)?$", ln)
        if m:
            bloco_indent = len(m.group(1))
        saida.append(ln)
    return "\n".join(saida)


def compatibles_do_yaml(texto):
    """Tokens vendor,modelo em const:/enum: (forma, nao substring solta).

    A chave tem de abrir a linha (indentada, '- ' de lista e aspas
    opcionais): sem a ancora, 'description: "const: evil,evil"' e
    comentario de fim de linha 'foo: bar # const: evil,evil' contavam
    como cobertura (fail-open, lote 0399; _sem_comentarios so tira
    linha inteira).
    """
    texto = _sem_block_scalars(texto)
    achados = set()
    chave = r"^[ \t]*(?:-\s+)?['\"]?{k}['\"]?\s*:"
    for m in re.finditer(
            rf"{chave.format(k='const')}\s*['\"]?({COMPAT_RE})['\"]?"
            rf"(?![a-z0-9._,-])", texto, re.M):
        achados.add(m.group(1))
    for bloco in re.finditer(
            rf"{chave.format(k='enum')}\s*\n((?:[ \t]+-.*\n?)+)",
            texto, re.M):
        for m in re.finditer(
                rf"^[ \t]+-\s*['\"]?({COMPAT_RE})['\"]?(?![a-z0-9._,-])",
                bloco.group(1), re.M):
            achados.add(m.group(1))
    for m in re.finditer(
            rf"{chave.format(k='enum')}\s*\[([^\]]*)\]", texto, re.M):
        achados.update(re.findall(COMPAT_RE, m.group(1)))
    return achados


def tem_exemplo(texto):
    m = re.search(r"^examples:\s*\n((?:[ \t]+.*\n?|\n)+)", texto, re.M)
    return bool(m and re.search(r"compatible\s*[:=]", m.group(1)))


def _definicao_local(texto, grupo, nome):
    """nome e filho direto do bloco de topo grupo: ($defs/definitions)."""
    linhas = texto.splitlines()
    for i, ln in enumerate(linhas):
        if not re.fullmatch(rf"['\"]?{re.escape(grupo)}['\"]?\s*:"
                            r"\s*(?:#.*)?", ln):
            continue
        filhos = []
        for ln2 in linhas[i + 1:]:
            if not ln2.strip():
                continue
            indent = len(ln2) - len(ln2.lstrip())
            if indent == 0:
                break
            corpo = ln2.strip()
            if re.match(r"['\"]?[A-Za-z0-9._$-]+['\"]?\s*:", corpo):
                filhos.append((indent, corpo))
        if filhos:
            nivel = min(ind for ind, _ in filhos)
            if any(ind == nivel and re.match(
                    rf"['\"]?{re.escape(nome)}['\"]?\s*:(?:\s|$)", corpo)
                    for ind, corpo in filhos):
                return True
    return False


def refs_quebrados(path, texto, upstream):
    erros = []
    # Block scalar e texto livre: '$ref:'/'nome:' dentro dele nao e chave
    # YAML; definicao fake em description: | satisfazia o ref local
    # (fail-open, lote 0404).
    texto = _sem_block_scalars(texto)
    for ref in REF_RE.findall(texto):
        alvo, _, frag = ref.partition("#")
        if alvo == "":
            # So o ultimo segmento era conferido: '#/nao/existe/compatible'
            # passava se houvesse qualquer 'compatible:' no arquivo.
            # Forma local legitima: '#/$defs/<nome>' (ou definitions/)
            # com definicao filha direta do bloco; resto = FAIL.
            m = re.fullmatch(r"/(\$defs|definitions)/([A-Za-z0-9._-]+)",
                             frag)
            if not m or not _definicao_local(texto, m.group(1), m.group(2)):
                erros.append(f"{path.name}: $ref quebrado {ref} "
                             f"(sem definicao local '#/$defs/<nome>')")
        elif alvo.startswith("/schemas/"):
            if alvo not in upstream:
                erros.append(f"{path.name}: $ref quebrado {ref} "
                             f"(fora da allowlist upstream fase B)")
        elif alvo.endswith(".yaml"):
            if not (path.parent / alvo).is_file():
                erros.append(f"{path.name}: $ref quebrado {ref} "
                             f"(arquivo irmao ausente: {alvo})")
        else:
            erros.append(f"{path.name}: $ref nao reconhecido {ref}")
    return erros


def _sem_comentarios(texto):
    """Remove comentarios de linha inteira antes das varreduras textuais.

    Sem isso, 'const: vendor,modelo' ou 'compatible =' apenas comentados
    contavam como cobertura/exemplo de binding inexistente (fail-open,
    lane 0377). Comentario de fim de linha nao e removido: '#' aparece
    legitimo em DTS de exemplo (#address-cells) e em fragmentos $ref.
    """
    return "\n".join(ln for ln in texto.splitlines()
                     if not ln.lstrip().startswith("#"))


def check_bindings(bindings_dir, compatibles, upstream):
    erros, cobertos = [], set()
    yamls = sorted(Path(bindings_dir).rglob("*.yaml"))
    if not yamls:
        return [f"bindings: nenhum *.yaml em {bindings_dir}"]
    for y in yamls:
        texto = _sem_comentarios(
            y.read_text(encoding="utf-8", errors="replace"))
        if not tem_exemplo(texto):
            erros.append(f"{y.name}: binding sem exemplo "
                         f"(examples: com compatible ausente)")
        erros += refs_quebrados(y, texto, upstream)
        cobertos |= compatibles_do_yaml(texto)
    for comp in compatibles:
        if comp not in cobertos:
            erros.append(f"compatible sem binding: {comp} "
                         f"(nao consta const/enum em {bindings_dir})")
    return erros


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--lista",
                   default=str(ROOT / "scripts/ci/rodin-binding-restantes.tsv"))
    p.add_argument("--ratchet",
                   default=str(ROOT / "scripts/ci/rodin-compatible-sem-schema.tsv"))
    p.add_argument("--exceptions",
                   default=str(ROOT / "scripts/ci/dt-binding-exceptions.txt"))
    p.add_argument("--baseline",
                   default=str(ROOT / "scripts/ci/dt-binding-baseline.txt"))
    p.add_argument("--strict-restantes", action="store_true")
    p.add_argument("--bindings-dir")
    p.add_argument("--compatibles")
    p.add_argument("--upstream-refs")
    a = p.parse_args(argv)
    if a.compatibles and not a.bindings_dir:
        p.error("--compatibles exige --bindings-dir")
    for rotulo, caminho in [("lista", a.lista), ("ratchet", a.ratchet),
                            ("exceptions", a.exceptions),
                            ("baseline", a.baseline)]:
        if caminho and not Path(caminho).is_file():
            print(f"FAIL {rotulo}: ausente {caminho}")
            print("RESULT FAIL")
            return 1

    erros, contagem, por_tipo = check_lista(a.lista)
    print("lista: " + " ".join(f"{k}={contagem.get(k, 0)}" for k in sorted(TIPOS)))
    restantes = sum(contagem.values())
    print(f"restantes (sem-schema+excecao-fraca+baseline)={restantes}")
    erros += check_cruzado(por_tipo, a.ratchet, a.exceptions, a.baseline)
    if a.strict_restantes and restantes:
        erros.append(f"strict: {restantes} restantes ainda abertos "
                     f"(dt_binding_check nao pode creditar fechamento)")
    if a.bindings_dir:
        upstream = set(UPSTREAM_REFS)
        if a.upstream_refs:
            upstream |= {ln.strip() for ln in
                         Path(a.upstream_refs).read_text().splitlines()
                         if ln.strip() and not ln.startswith("#")}
        comps = []
        if a.compatibles:
            comps = [ln.strip() for ln in
                     Path(a.compatibles).read_text().splitlines()
                     if ln.strip() and not ln.startswith("#")]
            if not comps:
                erros.append("compatibles: arquivo vazio nao prova nada")
        erros += check_bindings(a.bindings_dir, comps, upstream)

    for e in erros:
        print(f"FAIL {e}")
    print("RESULT " + ("FAIL" if erros else "PASS"))
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
