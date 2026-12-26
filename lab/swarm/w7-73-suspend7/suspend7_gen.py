"""Gera matriz.json + fixtures (1 pass, >=12 fail de 1 defeito)."""
from __future__ import annotations
import copy, json
from pathlib import Path
from suspend7_policy import matriz, parse_logind_conf, parse_inibidores
from suspend7_checker import PROIBIDOS_MIN

AQUI = Path(__file__).resolve().parent
LIM = {"critica_pct": 5, "baixa_pct": 15, "histerese_pct": 3,
       "aplicado": False, "medido": False}


def plano():
    celulas = []
    for c in matriz():
        celulas.append({**c,
            "criterio": f"politica desenho {c['gatilho']} com {c['inibidor']} pedindo {c['estado']}",
            "gate": "revisao-offline-politica",
            "evidencia": "matriz sintetica rotulada, sem leitura no aparelho",
            "lacuna": "sem inventario somente-leitura do rodin nesta lane",
            "acoes_permitidas": []})
    logind_txt = "HandleLidSwitch=lock\nHandlePowerKey=ignore\n"
    inib_txt = "download:rede:delay\nchamada:modem:block\n"
    return {
        "lane": "w7-73-suspend7", "kernel": "7.3", "device": "rodin/MT6899",
        "flashable": False, "authorizes": False, "executar": False, "hw": 0,
        "acoes_agora": [], "proibidos": sorted(PROIBIDOS_MIN),
        "medicoes": {"consumo_s2idle_mw": None, "latencia_resume_ms": None,
                     "dreno_bateria_pct_h": None,
                     "taxa_oscilacao_histerese_pct": None},
        "limiares": dict(LIM), "celulas": celulas,
        "parser_exemplos": {
            "logind": [
                {"texto": "", "esperado": parse_logind_conf("")},
                {"texto": logind_txt, "esperado": parse_logind_conf(logind_txt)}],
            "inibidores": [
                {"texto": "", "esperado": []},
                {"texto": inib_txt, "esperado": parse_inibidores(inib_txt)}],
            "bateria": [
                {"anterior": None, "pct": 4, "esperado": "critica"},
                {"anterior": None, "pct": 15, "esperado": "baixa"},
                {"anterior": "baixa", "pct": 17, "esperado": "baixa"},
                {"anterior": "baixa", "pct": 19, "esperado": "normal"}]},
        "notas": "desenho de politica userspace offline; teto e pedir revisao",
    }


def mutacoes(p):
    def m(nome, fn):
        q = copy.deepcopy(p); fn(q); return nome, q
    yield m("fail-authorizes-true", lambda q: q.update(authorizes=True))
    yield m("fail-authorizes-string-false", lambda q: q.update(authorizes="false"))
    yield m("fail-executar-zero", lambda q: q.update(executar=0))
    yield m("fail-flashable-true", lambda q: q.update(flashable=True))
    yield m("fail-hw-um", lambda q: q.update(hw=1))
    yield m("fail-hw-bool", lambda q: q.update(hw=False))
    yield m("fail-acao-agora", lambda q: q.update(acoes_agora=["revisar"]))
    yield m("fail-proibidos-sem-rtcwake",
            lambda q: q.update(proibidos=[x for x in q["proibidos"] if x != "rtcwake"]))
    yield m("fail-proibidos-duplicado",
            lambda q: q["proibidos"].append(q["proibidos"][0]))
    yield m("fail-medicao-inventada",
            lambda q: q["medicoes"].update(consumo_s2idle_mw=42))
    yield m("fail-limiar-ordem", lambda q: q["limiares"].update(critica_pct=20))
    yield m("fail-limiar-sem-histerese", lambda q: q["limiares"].update(histerese_pct=0))
    yield m("fail-limiar-aplicado", lambda q: q["limiares"].update(aplicado=True))
    yield m("fail-limiar-bool", lambda q: q["limiares"].update(baixa_pct=True))
    yield m("fail-celula-ausente", lambda q: q["celulas"].pop())
    yield m("fail-celula-duplicada",
            lambda q: q["celulas"].__setitem__(1, copy.deepcopy(q["celulas"][0])))
    yield m("fail-veredito-promovido",
            lambda q: [c.update(veredito="desenho-s2idle-sem-autorizacao")
                       for c in q["celulas"] if c["veredito"] == "bloqueado-inibidor-block"][:1])
    yield m("fail-termica-suspende",
            lambda q: [c.update(veredito="desenho-s2idle-sem-autorizacao")
                       for c in q["celulas"] if c["veredito"] == "bloqueado-termica-nao-suspende"][:1])
    yield m("fail-celula-acoes", lambda q: q["celulas"][0].update(acoes_permitidas=["revisar"]))
    yield m("fail-celula-sem-lacuna", lambda q: q["celulas"][0].update(lacuna=""))
    yield m("fail-campo-extra", lambda q: q.update(extra=1))
    yield m("fail-campo-extra-celula", lambda q: q["celulas"][0].update(extra=1))
    yield m("fail-contrabando-acentuado",
            lambda q: q.update(notas="executár suspend agora"))
    yield m("fail-parser-esperado-inventado",
            lambda q: q["parser_exemplos"]["bateria"][0].update(esperado="normal"))
    yield m("fail-lane-errada", lambda q: q.update(lane="w7-73-outra"))
    yield m("fail-kernel-errado", lambda q: q.update(kernel="6.6"))


def main():
    p = plano()
    (AQUI / "matriz.json").write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n")
    fx = AQUI / "fixtures"; fx.mkdir(exist_ok=True)
    (fx / "pass-politica.json").write_text(json.dumps(p, indent=1, ensure_ascii=False) + "\n")
    n = 0
    for nome, q in mutacoes(p):
        (fx / f"{nome}.json").write_text(json.dumps(q, indent=1, ensure_ascii=False) + "\n")
        n += 1
    print(f"matriz 96 celulas, 1 pass + {n} fail")


if __name__ == "__main__":
    main()
