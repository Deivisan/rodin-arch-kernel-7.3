"""Grafo de composicao de pilha de overlays — lane w8-73-overlay8 (7.3).

Funcoes puras (sem I/O): deteccao de ciclo de dependencia entre
overlays, resolucao de simbolos na ordem de aplicacao e deteccao de
conflito de alvo (mesmo caminho+propriedade tocado por dois overlays).
Nao afirma nenhum dtbo real do rodin/MT6899; opera sobre a descricao
declarada da pilha. Qualquer inconsistencia levanta FalhaGrafo.
"""


class FalhaGrafo(Exception):
    pass


def detectar_ciclo(dependencias):
    """dependencias: dict id -> conjunto de ids dos quais depende.

    DFS iterativa com cores; ciclo (incl. auto-laco) = FalhaGrafo.
    Retorna ordem topologica (dependencias antes dos dependentes).
    """
    cor = {}  # 0=branco implicito, 1=cinza (na pilha), 2=preto
    ordem = []
    for raiz in sorted(dependencias):
        if cor.get(raiz, 0) != 0:
            continue
        pilha = [(raiz, iter(sorted(dependencias[raiz])))]
        cor[raiz] = 1
        caminho = [raiz]
        while pilha:
            no, filhos = pilha[-1]
            avancou = False
            for filho in filhos:
                estado = cor.get(filho, 0)
                if estado == 1:
                    ciclo = caminho[caminho.index(filho):] + [filho]
                    raise FalhaGrafo(
                        "ciclo de dependencia entre overlays: "
                        + " -> ".join(ciclo))
                if estado == 0:
                    cor[filho] = 1
                    caminho.append(filho)
                    pilha.append(
                        (filho, iter(sorted(dependencias[filho]))))
                    avancou = True
                    break
            if not avancou:
                cor[no] = 2
                ordem.append(no)
                pilha.pop()
                caminho.pop()
    return ordem


def mapa_fornecedores(overlays):
    """simbolo -> id do overlay fornecedor; duplicado = ambiguo = FAIL."""
    mapa = {}
    for ov in overlays:
        for simbolo in ov["fornece_simbolos"]:
            if simbolo in mapa:
                raise FalhaGrafo(
                    f"simbolo {simbolo!r} fornecido por dois overlays "
                    f"({mapa[simbolo]} e {ov['id']}): resolucao ambigua")
            mapa[simbolo] = ov["id"]
    return mapa


def dependencias(overlays, fornecedores):
    """id -> ids fornecedores dos simbolos requeridos (fora da base)."""
    deps = {}
    for ov in overlays:
        alvo = set()
        for simbolo in ov["requer_simbolos"]:
            dono = fornecedores.get(simbolo)
            if dono is not None:
                alvo.add(dono)
        deps[ov["id"]] = alvo
    return deps


def conflitos_de_alvo(overlays, ordem_aplicacao):
    """Lista (anterior, posterior, caminho, propriedade) em conflito.

    Conflito = dois overlays distintos escrevem a mesma propriedade
    do mesmo caminho. Na aplicacao real o posterior vence em silencio;
    aqui o conflito so e aceito se declarado em `sobrescreve`.
    """
    posicao = {oid: i for i, oid in enumerate(ordem_aplicacao)}
    dono = {}
    conflitos = []
    for oid in ordem_aplicacao:
        ov = next(o for o in overlays if o["id"] == oid)
        for alvo in ov["alvos"]:
            for prop in alvo["propriedades"]:
                chave = (alvo["caminho"], prop)
                if chave in dono and dono[chave] != oid:
                    conflitos.append(
                        (dono[chave], oid, alvo["caminho"], prop))
                dono[chave] = oid
    conflitos.sort(key=lambda c: (posicao[c[1]], c[2], c[3]))
    return conflitos
