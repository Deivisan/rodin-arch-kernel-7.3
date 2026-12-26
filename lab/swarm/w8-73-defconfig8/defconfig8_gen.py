"""Gera matriz.json e fixtures (1 pass + fails de 1 defeito).

Mutacoes semanticas recalculam resolvido/conflitos/hash para isolar o
defeito: o bloqueio tem de vir da regra, nao de hash desatualizado.
"""
import copy
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defconfig8_checker import hash_canonico, resolver  # noqa: E402
from defconfig8_policy import CAMADAS, FINAL_EXATO, PROIBIDOS, SIMBOLOS, TETO  # noqa: E402

BASE = Path(__file__).resolve().parent


def _camada(nome, pares):
    return {"nome": nome, "atribuicoes": [
        {"simbolo": s, "valor": v} for s, v in sorted(pares)]}


def plano_pass():
    camadas = [
        _camada("base-arch", [
            ("ARCH_MEDIATEK", "y"), ("ARM64", "y"), ("DEBUG_INFO", "y"),
            ("DEVMEM", "y"), ("MODULES", "y"), ("NR_CPUS", 8),
            ("SND_SOC_MEDIATEK", "y"), ("THERMAL", "y"),
        ]),
        _camada("rodin-soc", [
            ("COMMON_CLK_MEDIATEK", "y"), ("DRM_MEDIATEK", "y"),
            ("MMC_MTK", "y"), ("MTK_IOMMU", "y"),
            ("PINCTRL_MEDIATEK", "y"), ("SERIAL_8250", "y"),
            ("SERIAL_8250_CONSOLE", "y"), ("USB_MTU3", "m"),
        ]),
        # not-set explicito vence o "y" da base; ausencia nao venceria.
        _camada("rodin-hardening", [
            ("DEBUG_INFO", "n"), ("DEVMEM", "n"),
            ("SND_SOC_MEDIATEK", "m"), ("STRICT_DEVMEM", "y"),
            ("USB_MTU3", "y"),
        ]),
        _camada("rodin-selo", [("LOCALVERSION", "-rodin-7.3-nao-flashable")]),
    ]
    plano = {
        "lane": "w8-73-defconfig8", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "hw": 0, "nao_flashable": True,
        "flashable": False, "executar": False, "authorizes": False,
        "acoes_agora": [], "proibidos": list(PROIBIDOS),
        "camadas": camadas, "resolvido_declarado": [],
        "conflitos_declarados": [], "hash_canonico": "",
        "veredito_declarado": TETO,
    }
    return _recalcular(plano)


def _recalcular(plano):
    resolvido, conflitos = resolver(plano["camadas"])
    plano["resolvido_declarado"] = resolvido
    plano["conflitos_declarados"] = conflitos
    plano["hash_canonico"] = hash_canonico(resolvido)
    return plano


def _set(plano, camada, simbolo, valor):
    for c in plano["camadas"]:
        if c["nome"] == camada:
            for a in c["atribuicoes"]:
                if a["simbolo"] == simbolo:
                    a["valor"] = valor
                    return plano
            c["atribuicoes"].append({"simbolo": simbolo, "valor": valor})
            c["atribuicoes"].sort(key=lambda a: a["simbolo"])
    return plano


def fixtures():
    base = plano_pass()
    out = {"pass-composicao": base}

    def mut(nome, fn, recalcular=False):
        p = copy.deepcopy(base)
        fn(p)
        out[nome] = _recalcular(p) if recalcular else p

    mut("fail-authorizes-true", lambda p: p.update(authorizes=True))
    mut("fail-authorizes-string-false", lambda p: p.update(authorizes="false"))
    mut("fail-executar-zero", lambda p: p.update(executar=0))
    mut("fail-hw-bool", lambda p: p.update(hw=True))
    mut("fail-hw-um", lambda p: p.update(hw=1))
    mut("fail-campo-extra", lambda p: p.update(extra="x"))
    mut("fail-acao-agora", lambda p: p.update(acoes_agora=["flash"]))
    mut("fail-proibidos-sem-ufs-write",
        lambda p: p.update(proibidos=[x for x in PROIBIDOS if x != "ufs-write"]))
    mut("fail-kernel-66", lambda p: p.update(kernel="6.6"))
    mut("fail-veredito-promovido",
        lambda p: p.update(veredito_declarado="FLASHABLE_APROVADO"))
    # Troca hardening<->selo: simbolos disjuntos, resolvido identico;
    # so a ordem de precedencia declarada esta errada.
    def troca(p):
        p["camadas"][2], p["camadas"][3] = p["camadas"][3], p["camadas"][2]
    mut("fail-camadas-fora-de-ordem", troca, recalcular=True)
    mut("fail-duplicado-na-camada",
        lambda p: p["camadas"][0]["atribuicoes"].insert(
            1, {"simbolo": "ARM64", "valor": "y"}))
    mut("fail-atribuicoes-fora-de-ordem",
        lambda p: p["camadas"][0]["atribuicoes"].reverse())
    mut("fail-simbolo-desconhecido",
        lambda p: _set(p, "rodin-selo", "FOO_BAR_INVENTADO", "y"),
        recalcular=True)
    mut("fail-bool-como-m",
        lambda p: _set(p, "rodin-hardening", "STRICT_DEVMEM", "m"),
        recalcular=True)
    mut("fail-devmem-final-y",
        lambda p: _set(p, "rodin-hardening", "DEVMEM", "y"), recalcular=True)
    mut("fail-boot-critico-final-m",
        lambda p: _set(p, "rodin-hardening", "USB_MTU3", "m"),
        recalcular=True)
    mut("fail-nr-cpus-divergente",
        lambda p: _set(p, "base-arch", "NR_CPUS", 16), recalcular=True)
    mut("fail-localversion-sem-selo",
        lambda p: _set(p, "rodin-selo", "LOCALVERSION", "-rodin"),
        recalcular=True)
    def origem_errada(p):
        for i in p["resolvido_declarado"]:
            if i["simbolo"] == "DEVMEM":
                i["origem"] = "base-arch"  # quem ligou, nao quem venceu
    mut("fail-resolvido-origem-errada", origem_errada)
    mut("fail-conflito-omitido",
        lambda p: p.update(conflitos_declarados=p["conflitos_declarados"][1:]))
    def hash_errado(p):
        h = p["hash_canonico"]
        p["hash_canonico"] = ("0" if h[0] != "0" else "1") + h[1:]
    mut("fail-hash-divergente", hash_errado)
    return out


def main():
    fx = fixtures()
    destino = BASE / "fixtures"
    destino.mkdir(exist_ok=True)
    for nome, plano in sorted(fx.items()):
        (destino / f"{nome}.json").write_text(
            json.dumps(plano, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
            encoding="utf-8")
    matriz = {
        "lane": "w8-73-defconfig8", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "hw": 0, "nao_flashable": True,
        "authorizes": False, "executar": False,
        "eixo": "algebra-de-composicao-de-fragmentos",
        "camadas_ordem_precedencia": CAMADAS,
        "semantica": {
            "ultima_atribuicao_vence": True,
            "ausencia_sobrescreve": False,
            "not_set_explicito_sobrescreve": True,
            "duplicado_na_mesma_camada": "bloqueia",
            "conflito_entre_camadas": "exige-declaracao-exata",
        },
        "simbolos_tipos": SIMBOLOS,
        "final_exato": FINAL_EXATO,
        "hash_canonico_pass": fx["pass-composicao"]["hash_canonico"],
        "conflitos_pass": fx["pass-composicao"]["conflitos_declarados"],
        "fixtures": sorted(fx),
        "teto": TETO,
    }
    (BASE / "matriz.json").write_text(
        json.dumps(matriz, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")
    print(f"fixtures={len(fx)} pass=1 fails={len(fx) - 1}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
