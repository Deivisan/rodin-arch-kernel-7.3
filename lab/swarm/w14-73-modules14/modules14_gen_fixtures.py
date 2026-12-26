"""Regenera plano.json + fixtures (1 pass, fails de 1 defeito) da matriz.
Rodar com PYTHONDONTWRITEBYTECODE=1; nao carrega modulo nenhum."""
import copy
import json
import os

from modules14_modelo import plano_pass

AQUI = os.path.dirname(os.path.abspath(__file__))


def _nulo(p, simbolo):
    return next(i for i in p["nulos"] if i["simbolo"] == simbolo)


MUTACOES = {
    "fail-authorizes-true": lambda p: p.update(authorizes=True),
    "fail-executar-string-false": lambda p: p.update(executar="false"),
    "fail-hw-bool": lambda p: p.update(hw=False),
    "fail-flashable-1": lambda p: p.update(flashable=1),
    "fail-kernel-66": lambda p: p.update(kernel="6.6"),
    "fail-campo-extra": lambda p: p.update(extra="x"),
    "fail-acoes-agora": lambda p: p.update(acoes_agora=["carregar"]),
    "fail-proibido-ausente": lambda p: p["proibidos"].remove("module-load"),
    "fail-module-sig-y": lambda p: _nulo(p, "MODULE_SIG").update(valor="y"),
    "fail-module-sig-n": lambda p: _nulo(p, "MODULE_SIG").update(valor="n"),
    "fail-module-sig-string-null":
        lambda p: _nulo(p, "MODULE_SIG").update(valor="null"),
    "fail-module-sig-ausente":
        lambda p: p["nulos"].remove(_nulo(p, "MODULE_SIG")),
    "fail-module-sig-bloqueia-falso":
        lambda p: _nulo(p, "MODULE_SIG").update(bloqueia_promocao=False),
    "fail-module-sig-gate-divergente":
        lambda p: _nulo(p, "MODULE_SIG").update(gate="decisao-deivison"),
    "fail-vermagic-string-alegada":
        lambda p: p["vermagic"].update(string="7.3 SMP preempt aarch64"),
    "fail-vermagic-componente-valor":
        lambda p: p["vermagic"]["componentes"][0].update(valor="aarch64"),
    "fail-vermagic-estado-medido":
        lambda p: p["vermagic"].update(estado="medido"),
    "fail-vermagic-alegado-true":
        lambda p: p["vermagic"].update(alegado=True),
    "fail-taint-flag-observada":
        lambda p: p["taint"].update(flags_observadas=["E"]),
    "fail-taint-estado-observado":
        lambda p: p["taint"].update(estado="observado"),
    "fail-taint-consequencia-observada":
        lambda p: p["taint"]["consequencias_desenho"][0].update(
            estado="observada"),
    "fail-modulo-carregado":
        lambda p: p["carregamento"].update(modulos_carregados=["foo"]),
    "fail-modulo-alegado":
        lambda p: p["carregamento"].update(modulos_alegados=["foo"]),
    "fail-insmod-invocado":
        lambda p: p["carregamento"].update(insmod="invocado"),
    "fail-proc-modules-lido":
        lambda p: p["carregamento"].update(proc_modules="lido"),
    "fail-ccci-estado73-presente":
        lambda p: p["referencias"][0].update(estado_7_3="presente"),
    "fail-ccci-transfere-prova":
        lambda p: p["referencias"][0].update(transfere_prova=True),
    "fail-ccci-papel-prova":
        lambda p: p["referencias"][0].update(papel="prova"),
    "fail-ccci-carregamento-alegado":
        lambda p: p["referencias"][0].update(carregamento_alegado=True),
    "fail-referencia-ausente": lambda p: p.update(referencias=[]),
    "fail-referencia-extra":
        lambda p: p["referencias"].append(dict(p["referencias"][0])),
}


def main():
    base = plano_pass()
    destinos = [(os.path.join(AQUI, "plano.json"), base),
                (os.path.join(AQUI, "fixtures", "pass.json"), base)]
    for nome, mutar in sorted(MUTACOES.items()):
        plano = copy.deepcopy(base)
        mutar(plano)
        destinos.append((os.path.join(AQUI, "fixtures", nome + ".json"),
                         plano))
    for caminho, plano in destinos:
        with open(caminho, "w", encoding="utf-8") as fh:
            json.dump(plano, fh, ensure_ascii=False, indent=2,
                      sort_keys=True)
            fh.write("\n")
    print("fixtures:", len(destinos) - 1, "(1 pass +",
          len(MUTACOES), "fails)")


if __name__ == "__main__":
    main()
