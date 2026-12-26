"""Checker fail-closed w13-73-defconfig13. Exit 0 teto, 1 bloqueado,
2 erro de leitura/uso. Teto = pedir revisao; nunca autoriza executar,
compilar, flashar ou promover simbolo null a valor/not-set."""
import json
import re
import sys

from defconfig13_modelo import (BLOQUEADO, DEVICE, GATES, DONOS, HEADER,
                                KERNEL, LANE, MOTIVOS, NULOS, PROIBIDOS,
                                RESOLVIDOS, SOC, TETO, fragmento_sha256,
                                render_fragmento)

CHAVES = {"lane", "kernel", "device", "soc", "hw", "executar",
          "authorizes", "flashable", "nao_flashable", "acoes_agora",
          "proibidos", "resolvidos", "nulos", "fragmento_sha256"}
CHAVES_RES = {"simbolo", "valor", "categoria", "justificativa",
              "evidencia_faltante"}
CHAVES_NULO = {"simbolo", "valor", "motivo", "dono", "gate",
               "bloqueia_promocao", "evidencia_faltante"}
# Tokens de execucao/contrabando em texto livre (nao em proibidos, que e
# lista exata conferida a parte).
SUJO = re.compile(r"fastboot|dd\s+if=|/dev/block|insmod|aplay|"
                  r"\b\d{1,3}(?:\.\d{1,3}){3}\b|/ho" r"me/|BEGIN .*PRIVATE|"
                  r"\b(?:token|senha|secret)\s*[:=]", re.I)
SHA = re.compile(r"^[0-9a-f]{64}$")


def _texto_limpo(v):
    return isinstance(v, str) and bool(v.strip()) and not SUJO.search(v)


def _simbolos(itens, rotulo, bloqueadores):
    nomes = []
    for it in itens:
        if not isinstance(it, dict) or not isinstance(it.get("simbolo"), str):
            bloqueadores.append(rotulo + ":item-invalido")
            return None
        nomes.append(it["simbolo"])
    if nomes != sorted(nomes):
        bloqueadores.append(rotulo + ":fora-de-ordem")
    if len(set(nomes)) != len(nomes):
        bloqueadores.append(rotulo + ":duplicado")
    return nomes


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
    # Tipo estrito: bool e subclasse de int; 0/"false"/1 nao passam.
    if type(plano.get("hw")) is not int or plano.get("hw") != 0:
        b.append("hw:deve-ser-int-0")
    for campo, esperado in (("executar", False), ("authorizes", False),
                            ("flashable", False), ("nao_flashable", True)):
        if type(plano.get(campo)) is not bool or plano.get(campo) is not esperado:
            b.append("flag:" + campo)
    if plano.get("acoes_agora") != []:
        b.append("acoes_agora:deve-ser-vazia")
    if plano.get("proibidos") != PROIBIDOS:
        b.append("proibidos:lista-exata")

    resolvidos = plano.get("resolvidos")
    nulos = plano.get("nulos")
    if not isinstance(resolvidos, list):
        b.append("resolvidos:nao-lista"); resolvidos = []
    if not isinstance(nulos, list):
        b.append("nulos:nao-lista"); nulos = []
    nomes_res = _simbolos(resolvidos, "resolvidos", b) or []
    nomes_nulos = _simbolos(nulos, "nulos", b) or []
    if set(nomes_res) & set(nomes_nulos):
        b.append("simbolo:resolvido-e-null")
    if set(nomes_res) != set(RESOLVIDOS):
        b.append("resolvidos:conjunto-exato")
    if set(nomes_nulos) != set(NULOS):
        b.append("nulos:conjunto-exato")

    for it in resolvidos:
        if not isinstance(it, dict) or set(it) != CHAVES_RES:
            b.append("resolvido:chaves-exatas"); continue
        esperado = RESOLVIDOS.get(it["simbolo"])
        if esperado is None:
            b.append("resolvido:desconhecido:" + str(it["simbolo"])); continue
        if it["valor"] is None:
            b.append("resolvido:valor-null:" + it["simbolo"])
        elif it["valor"] != esperado[0]:
            b.append("resolvido:valor-divergente:" + it["simbolo"])
        if it["categoria"] != esperado[1]:
            b.append("resolvido:categoria-divergente:" + it["simbolo"])
        for campo in ("justificativa", "evidencia_faltante"):
            if not _texto_limpo(it[campo]):
                b.append("resolvido:texto-invalido:" + campo)

    bloqueantes = []
    for it in nulos:
        if not isinstance(it, dict) or set(it) != CHAVES_NULO:
            b.append("nulo:chaves-exatas"); continue
        esperado = NULOS.get(it["simbolo"])
        if esperado is None:
            b.append("nulo:desconhecido:" + str(it["simbolo"])); continue
        # O coracao do eixo: null e exatamente None. "null", "n", "",
        # 0, False e not-set disfarcado bloqueiam todos.
        if it["valor"] is not None:
            b.append("nulo:valor-nao-null:" + it["simbolo"])
        if it["motivo"] not in MOTIVOS or it["motivo"] != esperado[0]:
            b.append("nulo:motivo-divergente:" + it["simbolo"])
        if it["dono"] not in DONOS or it["dono"] != esperado[1]:
            b.append("nulo:dono-divergente:" + it["simbolo"])
        if it["gate"] not in GATES or it["gate"] != esperado[2]:
            b.append("nulo:gate-divergente:" + it["simbolo"])
        if type(it["bloqueia_promocao"]) is not bool:
            b.append("nulo:bloqueia-promocao-nao-bool:" + it["simbolo"])
        elif it["bloqueia_promocao"] is not esperado[3]:
            b.append("nulo:bloqueia-promocao-divergente:" + it["simbolo"])
        elif it["bloqueia_promocao"]:
            bloqueantes.append(it["simbolo"])
        if not _texto_limpo(it["evidencia_faltante"]):
            b.append("nulo:texto-invalido:evidencia_faltante")

    sha = plano.get("fragmento_sha256")
    if not isinstance(sha, str) or not SHA.match(sha):
        b.append("fragmento_sha256:formato")
    else:
        try:
            if sha != fragmento_sha256(resolvidos):
                b.append("fragmento_sha256:divergente")
            texto = render_fragmento(resolvidos)
            for nome in nomes_nulos:
                if "CONFIG_" + nome in texto:
                    b.append("nulo:vazou-no-fragmento:" + nome)
        except (ValueError, KeyError, TypeError):
            b.append("fragmento:nao-renderizavel")
    return _veredito(b, bloqueantes)


def _veredito(bloqueadores, bloqueantes):
    bloqueadores = sorted(set(bloqueadores))
    return {
        "veredito": TETO if not bloqueadores else BLOQUEADO,
        "bloqueadores": bloqueadores,
        # Null bloqueante nao derruba o desenho, mas trava promocao:
        # declarar o desenho ok nunca e declarar o fragmento pronto.
        "promocao_bloqueada": bool(bloqueantes),
        "nulos_bloqueantes": sorted(bloqueantes),
        "authorizes": False, "hw": 0, "nao_flashable": True,
    }


def avaliar_fragmento(texto, plano):
    """Fragmento em texto tem de ser exatamente o render dos resolvidos."""
    b = []
    if not isinstance(texto, str) or not texto:
        return _veredito(["fragmento:vazio"], [])
    if "\r" in texto or "\t" in texto or not texto.endswith("\n") \
            or texto.endswith("\n\n"):
        b.append("fragmento:formato-lf")
    if any(linha != linha.rstrip() for linha in texto.split("\n")):
        b.append("fragmento:espaco-sobrando")
    if tuple(texto.split("\n")[:len(HEADER)]) != HEADER:
        b.append("fragmento:header-nao-flashable")
    if re.search(r"CONFIG_\w+=(?:null|None|)\s*$", texto, re.M):
        b.append("fragmento:valor-null-literal")
    if "# CONFIG_" in texto and "is not set" in texto:
        b.append("fragmento:not-set-disfarcado-de-null")
    base = avaliar(plano)
    b += base["bloqueadores"]
    try:
        if texto != render_fragmento(plano.get("resolvidos") or []):
            b.append("fragmento:diverge-do-plano")
    except (ValueError, KeyError, TypeError):
        b.append("fragmento:nao-renderizavel")
    return _veredito(b, base["nulos_bloqueantes"])


def main(argv):
    if len(argv) not in (2, 3):
        print("uso: defconfig13_checker.py plano.json [fragmento]",
              file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            plano = json.load(fh)
        resultado = avaliar(plano)
        if len(argv) == 3:
            with open(argv[2], encoding="utf-8") as fh:
                resultado = avaliar_fragmento(fh.read(), plano)
    except (OSError, ValueError) as exc:
        print("erro-de-leitura:%s" % exc, file=sys.stderr)
        return 2
    print(json.dumps(resultado, ensure_ascii=False, sort_keys=True))
    return 0 if resultado["veredito"] == TETO else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
