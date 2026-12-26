"""Modelo canonico gates13: DAG de dependencias G0-G5 + propagacao.

Eixo novo vs w1 (forma instantanea do manifesto) e w8 (custodia temporal):
aqui, mudanca em gate upstream invalida transitivamente todo downstream
que depende dele. NAO-FLASHABLE, HW=0, authorizes=false, G0-G5 fechados.
"""
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]
# DAG canonico: enfraquecer/remover aresta reprova no checker.
DEPENDS = {
    "G0": [],
    "G1": ["G0"],
    "G2": ["G0", "G1"],
    "G3": ["G2"],
    "G4": ["G0", "G2"],
    "G5": ["G3", "G4"],
}
LACUNAS = {
    "G0": "sem identidade/proveniencia real registrada nesta lane",
    "G1": "sem checagens estaticas reais registradas nesta lane",
    "G2": "sem build real registrado nesta lane",
    "G3": "sem smoke emulado real registrado nesta lane",
    "G4": "sem matriz DT offline real registrada nesta lane",
    "G5": "sem revisao humana real registrada nesta lane",
}
FALTAM = {
    "G0": ["commit real", "hash do artefato"],
    "G1": ["rcs estaticos", "testes reais"],
    "G2": ["build limpo", "config registrada"],
    "G3": ["smoke emulado", "marcos de boot"],
    "G4": ["dtb registrado", "subsistemas offline"],
    "G5": ["revisor humano", "plano de retorno"],
}
TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"


def dependents():
    rev = {g: [] for g in GATES}
    for gate, deps in DEPENDS.items():
        for dep in deps:
            rev[dep].append(gate)
    return rev


def closure(alterados):
    """Afetados = dependentes transitivos dos alterados, excl. alterados."""
    rev = dependents()
    seen, stack = set(), list(alterados)
    while stack:
        cur = stack.pop()
        for nxt in rev[cur]:
            if nxt not in seen and nxt not in alterados:
                seen.add(nxt)
                stack.append(nxt)
    return [g for g in GATES if g in seen]


def build_matrix():
    cenarios = []
    conjuntos = [[g] for g in GATES] + [["G0", "G3"], ["G1", "G4"], ["G5"]]
    # ultimo duplicaria [G5]; troca por combo total
    conjuntos[-1] = ["G2", "G3", "G4"]
    for i, alt in enumerate(conjuntos):
        afet = closure(alt)
        pres = [g for g in GATES if g not in alt and g not in afet]
        cenarios.append({
            "id": f"c{i}",
            "rotulo": "sintetico-nao-evidencia",
            "alterados": alt,
            "afetados": afet,
            "preservados": pres,
        })
    return {
        "schema_version": 1,
        "lane": "w13-73-gates13",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "gates": [{
            "id": g,
            "status": "fechado-nao-cumprido",
            "depende_de": list(DEPENDS[g]),
            "faltam": list(FALTAM[g]),
            "lacuna": LACUNAS[g],
        } for g in GATES],
        "gates_cumpridos": [],
        "acoes_agora": [],
        "politica": {
            "aplicado": False,
            "medido": False,
            "propagacao": "transitiva-dependentes",
            "mudanca_upstream_invalida_downstream": True,
        },
        "cenarios_sinteticos": cenarios,
    }
