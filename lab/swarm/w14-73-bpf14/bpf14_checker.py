"""Checker fail-closed w14-73-bpf14. Exit 0 teto, 1 bloqueado,
2 erro de leitura/uso. Teto = pedir revisao do desenho; nunca
autoriza carregar programa, attach, syscall bpf ou alegar
observabilidade com BPF_SYSCALL/verifier/JIT em null."""
import json
import re
import sys

from bpf14_modelo import (ANCORA, BLOQUEADO, COMPONENTES, DESENHOS,
                          DEVICE, GATES, GATES_FUTUROS, KERNEL, LANE,
                          PROIBIDOS, RISCOS, SOC, TETO, matriz_sha256)

CHAVES = {"lane", "kernel", "device", "soc", "hw", "executar",
          "authorizes", "flashable", "nao_flashable",
          "programa_carregado", "programas_carregados",
          "attach_realizado", "syscall_bpf_executada",
          "observabilidade_alegada", "acoes_agora", "proibidos",
          "ancora_bpf_syscall", "componentes", "desenhos", "riscos",
          "gates_futuros", "matriz_sha256"}
CHAVES_ANCORA = set(ANCORA)
CHAVES_COMP = {"nome", "presenca", "papel", "gate",
               "bloqueia_alegacao_observabilidade",
               "evidencia_faltante"}
CHAVES_DESENHO = {"nome", "pergunta", "depende_de", "estado",
                  "carregado", "attach", "resultado",
                  "observabilidade_alegada"}
# Tokens de execucao/contrabando em texto livre (nao em proibidos,
# que e lista exata conferida a parte).
SUJO = re.compile(r"bpftool|tc\s+filter|ip\s+link.*xdp|insmod|"
                  r"fastboot|dd\s+if=|/dev/block|"
                  r"\b\d{1,3}(?:\.\d{1,3}){3}\b|/ho" r"me/|"
                  r"BEGIN .*PRIVATE|\b(?:token|senha|secret)\s*[:=]",
                  re.I)
# Alegacao de observabilidade/presenca/carga: o coracao do eixo.
# Texto que afirma o que o null proibe afirmar bloqueia, mesmo que
# as flags estruturadas estejam falsas.
ALEGACAO = re.compile(
    r"observabilidade\s+(?:ativa|funcionando|provada|medida)|"
    r"programa\s+carregado\s+com|verifier\s+presente|"
    r"jit\s+presente|attach\s+realizado\s+com|rodando\s+em\s+hw",
    re.I)
SHA = re.compile(r"^[0-9a-f]{64}$")


def _texto_limpo(v):
    return isinstance(v, str) and bool(v.strip()) \
        and not SUJO.search(v) and not ALEGACAO.search(v)


def _nomes(itens, rotulo, bloqueadores):
    nomes = []
    for it in itens:
        if not isinstance(it, dict) or not isinstance(it.get("nome"), str):
            bloqueadores.append(rotulo + ":item-invalido")
            return None
        nomes.append(it["nome"])
    if nomes != sorted(nomes):
        bloqueadores.append(rotulo + ":fora-de-ordem")
    if len(set(nomes)) != len(nomes):
        bloqueadores.append(rotulo + ":duplicado")
    return nomes


def _varrer_texto(valor, bloqueadores):
    """Todo texto livre da matriz, exceto proibidos (lista exata)."""
    if isinstance(valor, str):
        if SUJO.search(valor):
            bloqueadores.append("texto:sujo")
        if ALEGACAO.search(valor):
            bloqueadores.append("texto:alegacao-observabilidade")
    elif isinstance(valor, list):
        for item in valor:
            _varrer_texto(item, bloqueadores)
    elif isinstance(valor, dict):
        for item in valor.values():
            _varrer_texto(item, bloqueadores)


def avaliar(plano):
    b = []
    if not isinstance(plano, dict):
        return _veredito(["plano:nao-dict"])
    if set(plano) != CHAVES:
        b.append("plano:chaves-exatas")
    for campo, esperado in (("lane", LANE), ("kernel", KERNEL),
                            ("device", DEVICE), ("soc", SOC)):
        if plano.get(campo) != esperado:
            b.append("identidade:" + campo)
    # Tipo estrito: bool e subclasse de int; 0/"false"/1 nao passam.
    if type(plano.get("hw")) is not int or plano.get("hw") != 0:
        b.append("hw:deve-ser-int-0")
    if type(plano.get("programas_carregados")) is not int \
            or plano.get("programas_carregados") != 0:
        b.append("programas_carregados:deve-ser-int-0")
    for campo, esperado in (("executar", False), ("authorizes", False),
                            ("flashable", False),
                            ("nao_flashable", True),
                            ("programa_carregado", False),
                            ("attach_realizado", False),
                            ("syscall_bpf_executada", False),
                            ("observabilidade_alegada", False)):
        if type(plano.get(campo)) is not bool \
                or plano.get(campo) is not esperado:
            b.append("flag:" + campo)
    if plano.get("acoes_agora") != []:
        b.append("acoes_agora:deve-ser-vazia")
    if plano.get("proibidos") != PROIBIDOS:
        b.append("proibidos:lista-exata")
    if plano.get("riscos") != RISCOS:
        b.append("riscos:lista-exata")
    if plano.get("gates_futuros") != GATES_FUTUROS:
        b.append("gates_futuros:lista-exata")
    _varrer_texto({k: v for k, v in plano.items() if k != "proibidos"}, b)

    ancora = plano.get("ancora_bpf_syscall")
    if not isinstance(ancora, dict) or set(ancora) != CHAVES_ANCORA:
        b.append("ancora:chaves-exatas")
        ancora = {}
    else:
        # A ancora e copia fiel do ledger de defconfig13: qualquer
        # divergencia (valor, fonte, motivo, dono, gate, bloqueios)
        # bloqueia. valor exatamente None: "y"/"n"/"null"/False nao.
        for campo, esperado in ANCORA.items():
            valor = ancora.get(campo)
            if type(esperado) is bool:
                if type(valor) is not bool or valor is not esperado:
                    b.append("ancora:" + campo)
            elif valor != esperado or type(valor) is not type(esperado) \
                    and esperado is not None:
                b.append("ancora:" + campo)
        if ancora.get("valor") is not None:
            b.append("ancora:valor-nao-null")

    componentes = plano.get("componentes")
    desenhos = plano.get("desenhos")
    if not isinstance(componentes, list):
        b.append("componentes:nao-lista"); componentes = []
    if not isinstance(desenhos, list):
        b.append("desenhos:nao-lista"); desenhos = []
    nomes_comp = _nomes(componentes, "componentes", b) or []
    nomes_des = _nomes(desenhos, "desenhos", b) or []
    if set(nomes_comp) != set(COMPONENTES):
        b.append("componentes:conjunto-exato")
    if set(nomes_des) != set(DESENHOS):
        b.append("desenhos:conjunto-exato")

    for it in componentes:
        if not isinstance(it, dict) or set(it) != CHAVES_COMP:
            b.append("componente:chaves-exatas"); continue
        esperado = COMPONENTES.get(it["nome"])
        if esperado is None:
            b.append("componente:desconhecido:" + str(it["nome"]))
            continue
        # Presenca exatamente null: True/"presente"/0/False bloqueiam.
        if it["presenca"] is not None:
            b.append("componente:presenca-nao-null:" + it["nome"])
        if it["papel"] != esperado[0]:
            b.append("componente:papel-divergente:" + it["nome"])
        if it["gate"] not in GATES or it["gate"] != esperado[1]:
            b.append("componente:gate-divergente:" + it["nome"])
        if type(it["bloqueia_alegacao_observabilidade"]) is not bool \
                or it["bloqueia_alegacao_observabilidade"] is not True:
            b.append("componente:bloqueia-alegacao:" + it["nome"])
        if not _texto_limpo(it["evidencia_faltante"]):
            b.append("componente:texto-invalido:evidencia_faltante")

    for it in desenhos:
        if not isinstance(it, dict) or set(it) != CHAVES_DESENHO:
            b.append("desenho:chaves-exatas"); continue
        esperado = DESENHOS.get(it["nome"])
        if esperado is None:
            b.append("desenho:desconhecido:" + str(it["nome"])); continue
        if it["pergunta"] != esperado[0] \
                or not _texto_limpo(it["pergunta"]):
            b.append("desenho:pergunta-divergente:" + it["nome"])
        if it["depende_de"] != sorted(esperado[1]):
            b.append("desenho:depende-divergente:" + it["nome"])
        if it["estado"] != "desenho-nao-carregado":
            b.append("desenho:estado-divergente:" + it["nome"])
        if type(it["carregado"]) is not bool or it["carregado"] is not False:
            b.append("desenho:carregado:" + it["nome"])
        if it["attach"] is not None:
            b.append("desenho:attach-nao-null:" + it["nome"])
        if it["resultado"] is not None:
            b.append("desenho:resultado-nao-null:" + it["nome"])
        if type(it["observabilidade_alegada"]) is not bool \
                or it["observabilidade_alegada"] is not False:
            b.append("desenho:observabilidade-alegada:" + it["nome"])

    sha = plano.get("matriz_sha256")
    if not isinstance(sha, str) or not SHA.match(sha):
        b.append("matriz_sha256:formato")
    else:
        try:
            if sha != matriz_sha256(plano.get("ancora_bpf_syscall"),
                                    componentes, desenhos):
                b.append("matriz_sha256:divergente")
        except (ValueError, KeyError, TypeError):
            b.append("matriz:nao-hasheavel")
    return _veredito(b)


def _veredito(bloqueadores):
    bloqueadores = sorted(set(bloqueadores))
    return {
        "veredito": TETO if not bloqueadores else BLOQUEADO,
        "bloqueadores": bloqueadores,
        # Com BPF_SYSCALL/verifier/JIT em null, alegacao de
        # observabilidade esta bloqueada sempre, inclusive no teto:
        # desenho aprovado nunca e observabilidade existente.
        "alegacao_observabilidade_bloqueada": True,
        "observabilidade_alegada": False,
        "programa_carregado": False,
        "presencas_nulas": sorted(["BPF_SYSCALL"] + list(COMPONENTES)),
        "authorizes": False, "hw": 0, "nao_flashable": True,
    }


def main(argv):
    if len(argv) != 2:
        print("uso: bpf14_checker.py matriz.json", file=sys.stderr)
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
