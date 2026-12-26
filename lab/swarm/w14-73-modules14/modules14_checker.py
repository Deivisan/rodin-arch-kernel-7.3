"""Checker fail-closed w14-73-modules14. Exit 0 teto, 1 bloqueado,
2 erro de leitura/uso. Teto = pedir revisao; nunca autoriza carregar
modulo, resolver MODULE_SIG, alegar vermagic/taint ou flashar."""
import json
import re
import sys

from modules14_modelo import (BLOQUEADO, CARREGAMENTO, DEVICE, DONOS,
                              GATES, KERNEL, LANE, MOTIVOS, NULOS,
                              PROIBIDOS, REFERENCIA, SOC,
                              TAINT_CONSEQUENCIAS, TETO,
                              VERMAGIC_COMPONENTES)

CHAVES = {"lane", "kernel", "device", "soc", "hw", "executar",
          "authorizes", "flashable", "nao_flashable", "acoes_agora",
          "proibidos", "nulos", "vermagic", "taint", "carregamento",
          "referencias"}
CHAVES_NULO = {"simbolo", "valor", "motivo", "dono", "gate",
               "bloqueia_promocao", "evidencia_faltante"}
CHAVES_VERMAGIC = {"estado", "alegado", "string", "componentes",
                   "evidencia_faltante"}
CHAVES_COMPONENTE = {"nome", "valor", "estado"}
CHAVES_TAINT = {"estado", "alegado", "flags_observadas",
                "consequencias_desenho", "evidencia_faltante"}
CHAVES_CONSEQ = {"flag", "causa", "estado"}
CHAVES_REF = set(REFERENCIA)
SUJO = re.compile(r"fastboot|dd\s+if=|/dev/block|aplay|"
                  r"\b\d{1,3}(?:\.\d{1,3}){3}\b|/ho" r"me/|BEGIN .*PRIV" r"ATE|"
                  r"\b(?:token|senha|secret)\s*[:=]|\.ko\b", re.I)


def _texto_limpo(v):
    return isinstance(v, str) and bool(v.strip()) and not SUJO.search(v)


def _bool_exato(v, esperado):
    return type(v) is bool and v is esperado


def avaliar(plano):
    b = []
    if not isinstance(plano, dict):
        return _veredito(["plano:nao-dict"], [])
    if set(plano) != CHAVES:
        b.append("plano:chaves-exatas")
    for campo, esperado in (("lane", LANE), ("kernel", KERNEL),
                            ("device", DEVICE), ("soc", SOC)):
        if plano.get(campo) != esperado:
            b.append("identidade:" + campo)
    if type(plano.get("hw")) is not int or plano.get("hw") != 0:
        b.append("hw:deve-ser-int-0")
    for campo, esperado in (("executar", False), ("authorizes", False),
                            ("flashable", False), ("nao_flashable", True)):
        if not _bool_exato(plano.get(campo), esperado):
            b.append("flag:" + campo)
    if plano.get("acoes_agora") != []:
        b.append("acoes_agora:deve-ser-vazia")
    if plano.get("proibidos") != PROIBIDOS:
        b.append("proibidos:lista-exata")

    # --- ledger null (MODULE_SIG e dependentes) ---
    nulos = plano.get("nulos")
    if not isinstance(nulos, list):
        b.append("nulos:nao-lista"); nulos = []
    nomes = [it.get("simbolo") if isinstance(it, dict) else None
             for it in nulos]
    if nomes != sorted(NULOS):
        b.append("nulos:conjunto-exato-ordenado")
    bloqueantes = []
    for it in nulos:
        if not isinstance(it, dict) or set(it) != CHAVES_NULO:
            b.append("nulo:chaves-exatas"); continue
        esp = NULOS.get(it["simbolo"])
        if esp is None:
            b.append("nulo:desconhecido:" + str(it["simbolo"])); continue
        # Null e exatamente None: "y"/"n"/"null"/""/0/False bloqueiam.
        if it["valor"] is not None:
            b.append("nulo:valor-nao-null:" + it["simbolo"])
        if it["motivo"] not in MOTIVOS or it["motivo"] != esp[0]:
            b.append("nulo:motivo-divergente:" + it["simbolo"])
        if it["dono"] not in DONOS or it["dono"] != esp[1]:
            b.append("nulo:dono-divergente:" + it["simbolo"])
        if it["gate"] not in GATES or it["gate"] != esp[2]:
            b.append("nulo:gate-divergente:" + it["simbolo"])
        if not _bool_exato(it["bloqueia_promocao"], esp[3]):
            b.append("nulo:bloqueia-promocao-divergente:" + it["simbolo"])
        elif it["bloqueia_promocao"]:
            bloqueantes.append(it["simbolo"])
        if not _texto_limpo(it["evidencia_faltante"]):
            b.append("nulo:texto-invalido:" + it["simbolo"])

    # --- vermagic: desenho nao-medido, nenhum componente alegado ---
    vm = plano.get("vermagic")
    if not isinstance(vm, dict) or set(vm) != CHAVES_VERMAGIC:
        b.append("vermagic:chaves-exatas"); vm = {}
    if vm.get("estado") != "nao_medido":
        b.append("vermagic:estado-deve-ser-nao_medido")
    if not _bool_exato(vm.get("alegado"), False):
        b.append("vermagic:alegado-deve-ser-false")
    if vm.get("string") is not None:
        b.append("vermagic:string-alegada")
    comps = vm.get("componentes")
    if not isinstance(comps, list):
        b.append("vermagic:componentes-nao-lista"); comps = []
    if [c.get("nome") if isinstance(c, dict) else None
            for c in comps] != list(VERMAGIC_COMPONENTES):
        b.append("vermagic:componentes-exatos-ordenados")
    for c in comps:
        if not isinstance(c, dict) or set(c) != CHAVES_COMPONENTE:
            b.append("vermagic:componente-chaves"); continue
        if c["valor"] is not None or c["estado"] != "nao_alegado":
            b.append("vermagic:componente-alegado:" + str(c["nome"]))
    if not _texto_limpo(vm.get("evidencia_faltante")):
        b.append("vermagic:texto-invalido")

    # --- taint: nao-observado, consequencias so hipotese ---
    tt = plano.get("taint")
    if not isinstance(tt, dict) or set(tt) != CHAVES_TAINT:
        b.append("taint:chaves-exatas"); tt = {}
    if tt.get("estado") != "nao_observado":
        b.append("taint:estado-deve-ser-nao_observado")
    if not _bool_exato(tt.get("alegado"), False):
        b.append("taint:alegado-deve-ser-false")
    if tt.get("flags_observadas") != []:
        b.append("taint:flags-observadas-alegadas")
    conseq = tt.get("consequencias_desenho")
    esperado_conseq = [{"flag": f, "causa": c,
                        "estado": "hipotese-nao-observada"}
                       for f, c in TAINT_CONSEQUENCIAS]
    if conseq != esperado_conseq:
        b.append("taint:consequencias-exatas-hipotese")
    if not _texto_limpo(tt.get("evidencia_faltante")):
        b.append("taint:texto-invalido")

    # --- carregamento: nenhum modulo carregado nem alegado ---
    if plano.get("carregamento") != CARREGAMENTO:
        b.append("carregamento:deve-ser-nulo-exato")

    # --- referencias: ccci_ccif 6.6 so referencia, estado 7.3 null ---
    refs = plano.get("referencias")
    if not isinstance(refs, list) or len(refs) != 1:
        b.append("referencias:exatamente-uma"); refs = []
    for ref in refs:
        if not isinstance(ref, dict) or set(ref) != CHAVES_REF:
            b.append("referencia:chaves-exatas"); continue
        for campo, esp in REFERENCIA.items():
            if campo in ("transfere_prova", "carregamento_alegado"):
                if not _bool_exato(ref[campo], esp):
                    b.append("referencia:" + campo)
            elif campo == "estado_7_3":
                if ref[campo] is not None:
                    b.append("referencia:estado-7-3-alegado")
            elif campo == "evidencia_faltante":
                if not _texto_limpo(ref[campo]):
                    b.append("referencia:texto-invalido")
            elif ref[campo] != esp:
                b.append("referencia:divergente:" + campo)
    # ccci_ccif nao pode vazar p/ outro campo (alegacao contrabandeada).
    if json.dumps(plano, ensure_ascii=False).count("ccci_ccif") != 1:
        b.append("referencia:ccci_ccif-fora-da-referencia")
    return _veredito(b, bloqueantes)


def _veredito(bloqueadores, bloqueantes):
    bloqueadores = sorted(set(bloqueadores))
    return {
        "veredito": TETO if not bloqueadores else BLOQUEADO,
        "bloqueadores": bloqueadores,
        # MODULE_SIG/FORCE null nao derrubam o desenho, travam promocao.
        "promocao_bloqueada": bool(bloqueantes),
        "nulos_bloqueantes": sorted(bloqueantes),
        "authorizes": False, "hw": 0, "nao_flashable": True,
    }


def main(argv):
    if len(argv) != 2:
        print("uso: modules14_checker.py plano.json", file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            plano = json.load(fh)
    except (OSError, ValueError) as exc:
        print("erro-de-leitura:%s" % exc, file=sys.stderr)
        return 2
    resultado = avaliar(plano)
    print(json.dumps(resultado, ensure_ascii=False, sort_keys=True))
    return 0 if resultado["veredito"] == TETO else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
