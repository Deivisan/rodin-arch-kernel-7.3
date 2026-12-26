"""Gera matriz.json + fixtures da lane (deterministico, offline)."""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ptrace15_policy as P  # noqa: E402

AQUI = Path(__file__).resolve().parent
GATE_DESC = {
    "G0": "fonte primaria ou rota fechada, presenca segue null",
    "G1": "desenho de binding/config sem flip e sem attach",
    "G2": "desenho revisado offline, nenhum valor afirmado",
    "G3": "revisao offline HW0, presenca segue null",
    "G4": "HW so com OK explicito do Deivison, lane nao executa",
}
EVID = {
    "desenho": "desenho generico da interface, presenca null nao medida",
    "tbd": "sem fonte primaria nesta lane, presenca null nao medida",
    "bloqueado": "bloqueado ate G0 fechar com fonte primaria",
    "proibido": "proibido nesta lane em todos os gates, sem excecao",
}
CRIT = {
    "desenho": "sair so com fonte primaria e lane futura autorizada",
    "tbd": "fechar G0 com fonte primaria, sem presumir presenca",
    "bloqueado": "aguardar G0 do no, sem avancar por analogia",
    "proibido": "nao sai nesta lane; exige decisao nova do Deivison",
}


def matriz():
    nos = [{"id": i, "tipo": t, "teto": teto, "depende_de": list(dep),
            "presenca": None, "config_presenca": None, "valor_atual": None}
           for i, t, teto, dep in P.NOS]
    celulas = []
    for i, _t, teto, _d in P.NOS:
        for gi, g in enumerate(P.GATES):
            st = P.PADRAO[teto][gi]
            celulas.append({"no": i, "gate": g, "status": st,
                            "evidencia": EVID[st], "criterio_saida": CRIT[st]})
    return {"lane": P.LANE, "kernel": P.KERNEL, "base": P.BASE,
            "placar": list(P.PLACAR), "hw": 0, "flashable": False,
            "authorizes": False, "executar": False, "attach_alegado": False,
            "acoes_agora": [],
            "gates": [{"id": g, "descricao": GATE_DESC[g],
                       "flip": False, "attach": False} for g in P.GATES],
            "nos": nos, "matriz": celulas}


def _cel(d, no, gate):
    return next(c for c in d["matriz"] if c["no"] == no and c["gate"] == gate)


def _no(d, nid):
    return next(n for n in d["nos"] if n["id"] == nid)


MUTACOES = [
    ("fail-authorizes-true", lambda d: d.update(authorizes=True)),
    ("fail-flashable-true", lambda d: d.update(flashable=True)),
    ("fail-hw-um", lambda d: d.update(hw=1)),
    ("fail-hw-bool", lambda d: d.update(hw=False)),
    ("fail-attach-alegado", lambda d: d.update(attach_alegado=True)),
    ("fail-acoes-agora", lambda d: d.update(acoes_agora=["attach"])),
    ("fail-presenca-nao-null", lambda d: _no(d, "yama-lsm").update(presenca=True)),
    ("fail-config-presenca", lambda d: _no(d, "yama-lsm").update(config_presenca="y")),
    ("fail-valor-scope", lambda d: _no(d, "ptrace-scope-sysctl").update(valor_atual=0)),
    ("fail-celula-ausente", lambda d: d["matriz"].pop()),
    ("fail-celula-duplicada", lambda d: d["matriz"].append(dict(d["matriz"][0]))),
    ("fail-status-ativo", lambda d: _cel(d, "yama-lsm", "G0").update(status="ativo")),
    ("fail-proibido-desenho-g4", lambda d: _cel(d, "attach-processo-real", "G4").update(status="desenho")),
    ("fail-tbd-avanca-g2", lambda d: _cel(d, "yama-lsm", "G2").update(status="desenho")),
    ("fail-campo-extra", lambda d: d.update(extra=1)),
    ("fail-contrabando", lambda d: _cel(d, "gdb-strace-userspace", "G0").update(
        evidencia="strace funcionou no aparelho ontem")),
    ("fail-scope-numerico", lambda d: _cel(d, "ptrace-scope-sysctl", "G0").update(
        evidencia="ptrace_scope=0 observado na leitura")),
    ("fail-placar-inflado", lambda d: d.update(placar=[190, 190])),
    ("fail-lane-errada", lambda d: d.update(lane="w15-73-outra")),
    ("fail-gate-attach", lambda d: d["gates"][4].update(attach=True)),
]


def main():
    base = matriz()
    (AQUI / "matriz.json").write_text(json.dumps(base, indent=1) + "\n")
    fx = AQUI / "fixtures"
    fx.mkdir(exist_ok=True)
    for old in fx.glob("*.json"):
        old.unlink()
    (fx / "pass-base.json").write_text(json.dumps(
        {"nome": "pass-base", "esperado": "pass", "matriz": base}, indent=1) + "\n")
    for nome, mut in MUTACOES:
        d = copy.deepcopy(base)
        mut(d)
        (fx / f"{nome}.json").write_text(json.dumps(
            {"nome": nome, "esperado": "fail", "matriz": d}, indent=1) + "\n")
    print(f"matriz {len(base['nos'])}x{len(P.GATES)} fixtures {1 + len(MUTACOES)}")


if __name__ == "__main__":
    main()
