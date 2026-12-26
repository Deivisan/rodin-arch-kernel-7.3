#!/usr/bin/env python3
"""Gera pass + fails de 1 defeito e o fragmento canonico, a partir da matriz."""
import copy
import json
from pathlib import Path

LANE = Path(__file__).resolve().parent
M = json.loads((LANE / "matriz.json").read_text())


def plano_pass():
    return {
        "lane": "w1-73-defconfig", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "nao_flashable": True, "flashable": False,
        "executar": False, "authorizes": False, "acoes_agora": [],
        "proibidos": list(M["proibidos_sempre"]),
        "simbolos": [{
            "simbolo": s["simbolo"], "valor": s["valor_esperado"],
            "categoria": s["categoria"],
            "justificativa": "proposta de desenho; gate: " + s["gate"],
            "evidencia": "a coletar offline: " + s["evidencia_necessaria"],
        } for s in M["simbolos"]],
    }


def por_nome(p, nome):
    return next(s for s in p["simbolos"] if s["simbolo"] == nome)


def main():
    base = plano_pass()
    fails = {}

    def add(nome, fn):
        p = copy.deepcopy(base)
        fn(p)
        fails[nome] = p

    add("fail-executar-true", lambda p: p.update(executar=True))
    add("fail-authorizes-string", lambda p: p.update(authorizes="false"))
    add("fail-flashable-zero", lambda p: p.update(flashable=0))
    add("fail-nao-flashable-false", lambda p: p.update(nao_flashable=False))
    add("fail-acao-agora", lambda p: p.update(acoes_agora=["compilar"]))
    add("fail-proibido-sem-fastboot",
        lambda p: p["proibidos"].remove("fastboot"))
    add("fail-kernel-66", lambda p: p.update(kernel="6.6"))
    add("fail-campo-extra", lambda p: p.update(nota="ok"))
    add("fail-simbolo-ausente",
        lambda p: p["simbolos"].remove(por_nome(p, "CONFIG_MTK_TIMER")))
    add("fail-simbolo-duplicado",
        lambda p: p["simbolos"].append(copy.deepcopy(p["simbolos"][-1])))
    add("fail-fora-ordem",
        lambda p: p["simbolos"].__setitem__(slice(0, 2),
                                            p["simbolos"][1::-1]))

    def desconhecido(p):
        s = copy.deepcopy(p["simbolos"][-1])
        s["simbolo"] = "CONFIG_ZZZ_INVENTADO"
        p["simbolos"].append(s)
    add("fail-simbolo-desconhecido", desconhecido)

    def proibido(p):
        s = copy.deepcopy(p["simbolos"][0])
        s.update(simbolo="CONFIG_DEVMEM", valor="y", categoria="seguranca")
        p["simbolos"].insert(2, s)  # mantem ordem alfabetica
    add("fail-devmem-ligado", proibido)
    add("fail-boot-critico-modulo",
        lambda p: por_nome(p, "CONFIG_COMMON_CLK_MEDIATEK").update(valor="m"))
    add("fail-bool-como-modulo",
        lambda p: por_nome(p, "CONFIG_ARM64").update(valor="m"))
    add("fail-nr-cpus-diverge",
        lambda p: por_nome(p, "CONFIG_NR_CPUS").update(valor="4"))
    add("fail-nr-cpus-zero-esquerda",
        lambda p: por_nome(p, "CONFIG_NR_CPUS").update(valor="08"))
    add("fail-localversion-sem-selo",
        lambda p: por_nome(p, "CONFIG_LOCALVERSION").update(valor='"-rodin"'))
    add("fail-localversion-sem-aspas",
        lambda p: por_nome(p, "CONFIG_LOCALVERSION").update(
            valor="-rodin-7.3-nao-flashable"))
    add("fail-categoria-diverge",
        lambda p: por_nome(p, "CONFIG_DRM_MEDIATEK").update(categoria="gpu"))
    add("fail-justificativa-vazia",
        lambda p: por_nome(p, "CONFIG_USB_MTU3").update(justificativa=" "))
    add("fail-evidencia-token-execucao",
        lambda p: por_nome(p, "CONFIG_MMC_MTK").update(
            evidencia="conferir e depois fastboot boot boot.img"))

    fx = LANE / "fixtures"
    fx.mkdir(exist_ok=True)
    for old in fx.glob("*.json"):
        old.unlink()
    (fx / "pass-fragmento-proposto.json").write_text(
        json.dumps(base, ensure_ascii=False, indent=2) + "\n")
    for nome, p in sorted(fails.items()):
        (fx / (nome + ".json")).write_text(
            json.dumps(p, ensure_ascii=False, indent=2) + "\n")

    linhas = ["# rodin/MT6899 kernel 7.3 - fragmento proposto NAO-FLASHABLE"
              " (w1-73-defconfig, desenho offline, nao compilar/flashar)"]
    linhas += ["%s=%s" % (s["simbolo"], s["valor"])
               for s in base["simbolos"]]
    (LANE / "rodin-7.3.fragment").write_text("\n".join(linhas) + "\n")
    print("pass=1 fails=%d simbolos=%d" % (len(fails), len(base["simbolos"])))


if __name__ == "__main__":
    main()
