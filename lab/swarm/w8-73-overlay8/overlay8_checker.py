#!/usr/bin/env python3
"""Checker de pilha/composicao de overlays fail-closed — w8-73-overlay8.

Kernel 7.3, rodin/MT6899, NAO-FLASHABLE, HW=0, offline, stdlib apenas.

Eixo novo vs overlay anteriores: a lane w1-73-overlay validou UM dtbo
isolado (cabecalho FDT, fragments, fixups). Ninguem validou a
COMPOSICAO: varios dtbo aplicados em ordem sobre a mesma base. E na
composicao que moram os erros silenciosos — simbolo requerido de um
overlay que so entra depois (ou nunca), ciclo de dependencia, dois
overlays fornecendo o mesmo simbolo, e sobrescrita silenciosa (dois
overlays escrevem a mesma propriedade do mesmo caminho e o ultimo
vence sem ninguem declarar). Este checker valida a descricao da
pilha; nao afirma nenhum dtbo real do rodin. A matriz canonica e
NAO_EXTRAIDO (tudo null): nenhuma pilha foi extraida nesta lane.

Travas do topo (inviolaveis, mesmo com pilha completa e consistente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Pilha consistente NAO autoriza
flash, merge, escrita em particao dtbo nem escrita no rodin.

Uso: overlay8_checker.py <arquivo.json> [...] -> exit 0 se todos PASS,
1 se algum FAIL, 2 sem argumentos.
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import overlay8_grafo  # noqa: E402

SCHEMA = "w8-73-overlay8/pilha/v1"
LANE = "w8-73-overlay8"
KERNEL = "7.3"
MIN_OVERLAYS, MAX_OVERLAYS = 2, 16  # pilha de 1 e territorio do w1
MAX_SIMBOLOS, MAX_ALVOS, MAX_PROPS = 64, 64, 32
MAX_COMPAT = 16
FONTES = {  # fonte de proveniencia -> pode apresentar dado hoje?
    "vendor": "extracao_overlay",
    "serie": "extracao_serie",
    "hw66": "medicao_hw66",   # observado no 6.6; nao transfere p/ 7.3
    "binding": None,          # binding e schema, nunca conteudo
    "datasheet": None,        # datasheet ausente
    "hw73": None,             # medicao HW 7.3 ausente (HW=0)
}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "pilha", "proveniencia"}
PILHA = {"estado", "base_dtb", "overlays", "ordem_aplicacao"}
BASE = {"arquivo", "sha256", "compatible", "simbolos"}
OVERLAY = {"id", "arquivo_dtbo", "sha256", "compatible",
           "fornece_simbolos", "requer_simbolos", "alvos", "sobrescreve"}
ALVO = {"caminho", "propriedades"}
SOBRE = {"overlay", "caminho", "propriedade"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DTBO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.dtbo$")
DTB_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.dtb$")
COMPAT_RE = re.compile(r"^[a-z0-9]+,[a-z0-9][a-z0-9._-]*$")
SIMBOLO_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
ID_RE = re.compile(r"^[a-z][a-z0-9_-]*$")
PROP_RE = re.compile(r"^[a-z0-9][a-z0-9,._+-]*$")


class Falha(Exception):
    pass


def _sem_float(obj, onde="topo"):
    if isinstance(obj, float):
        raise Falha(f"{onde}: float proibido em qualquer lugar")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{onde}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{onde}[{i}]")


def carregar(texto):
    def sem_duplicada(pares):
        obj = {}
        for k, v in pares:
            if k in obj:
                raise Falha(f"chave JSON duplicada: {k!r}")
            obj[k] = v
        return obj

    def sem_constante(nome):
        raise Falha(f"constante JSON proibida: {nome}")

    try:
        doc = json.loads(texto, object_pairs_hook=sem_duplicada,
                         parse_constant=sem_constante)
    except Falha:
        raise
    except (ValueError, TypeError) as exc:
        raise Falha(f"JSON invalido: {exc}") from exc
    if not isinstance(doc, dict):
        raise Falha("documento: objeto obrigatorio no topo")
    _sem_float(doc)
    return doc


def _chaves(obj, esperado, nome):
    if not isinstance(obj, dict):
        raise Falha(f"{nome}: objeto obrigatorio, veio {type(obj).__name__}")
    if set(obj) != esperado:
        raise Falha(f"{nome}: chaves {sorted(obj)} != {sorted(esperado)}")


def _lista_str(valor, nome, padrao, minimo, maximo):
    if not isinstance(valor, list) or not minimo <= len(valor) <= maximo:
        raise Falha(f"{nome}: lista de {minimo}..{maximo} obrigatoria")
    for item in valor:
        if not isinstance(item, str) or not padrao.match(item):
            raise Falha(f"{nome}: item invalido {item!r}")
    if len(set(valor)) != len(valor):
        raise Falha(f"{nome}: itens duplicados")
    return valor


def _caminho(valor, nome):
    if (not isinstance(valor, str) or not valor.startswith("/")
            or "//" in valor or ".." in valor.split("/")
            or (len(valor) > 1 and valor.endswith("/"))):
        raise Falha(f"{nome}: caminho absoluto limpo obrigatorio, "
                    f"veio {valor!r}")
    return valor


def _sha(valor, nome):
    if not isinstance(valor, str) or not SHA_RE.match(valor):
        raise Falha(f"{nome}: sha256 de 64 hex minusculo obrigatorio")
    return valor


def _travas(doc):
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema divergente: {doc['schema']!r}")
    if doc["lane"] != LANE:
        raise Falha(f"lane divergente: {doc['lane']!r}")
    if doc["kernel"] != KERNEL:
        raise Falha(f"kernel divergente: {doc['kernel']!r} (7.3)")
    if doc["verdict"] != "BLOCKED":
        raise Falha("verdict tem de ser BLOCKED")
    if doc["authorizes"] is not False:
        raise Falha("authorizes tem de ser false exato (0 nao passa)")
    if doc["flashable"] is not False:
        raise Falha("flashable tem de ser false exato (NAO-FLASHABLE)")
    hw = doc["hw_executado"]
    if isinstance(hw, bool) or not isinstance(hw, int) or hw != 0:
        raise Falha("hw_executado tem de ser o inteiro 0 (HW=0)")
    _chaves(doc["gates"], set(GATES), "gates")
    for gate in GATES:
        if doc["gates"][gate] != "NAO-RODADO":
            raise Falha(f"gates.{gate} tem de ser NAO-RODADO; declarar "
                        "gate rodado nesta lane e FAIL")


def _proveniencia(prov, tem_dado):
    if not tem_dado:
        if prov is not None:
            raise Falha("proveniencia sem dado: null honesto obrigatorio")
        return
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"proveniencia.fonte desconhecida: {fonte!r}")
    if FONTES[fonte] is None:
        raise Falha(f"proveniencia.fonte {fonte!r} nao apresenta dado "
                    "hoje (binding/datasheet/hw73 fechados)")
    if prov["metodo"] != FONTES[fonte]:
        raise Falha(f"proveniencia.metodo nao casa com a fonte {fonte!r}")
    _sha(prov["sha256"], "proveniencia.sha256")


def _base(base):
    _chaves(base, BASE, "pilha.base_dtb")
    if not isinstance(base["arquivo"], str) \
            or not DTB_RE.match(base["arquivo"]):
        raise Falha("pilha.base_dtb.arquivo: nome-base .dtb obrigatorio")
    _sha(base["sha256"], "pilha.base_dtb.sha256")
    _lista_str(base["compatible"], "base.compatible", COMPAT_RE,
               1, MAX_COMPAT)
    _lista_str(base["simbolos"], "base.simbolos", SIMBOLO_RE,
               0, MAX_SIMBOLOS * MAX_OVERLAYS)
    return base


def _overlay(ov, indice):
    nome = f"pilha.overlays[{indice}]"
    _chaves(ov, OVERLAY, nome)
    if not isinstance(ov["id"], str) or not ID_RE.match(ov["id"]):
        raise Falha(f"{nome}.id invalido: {ov['id']!r}")
    if not isinstance(ov["arquivo_dtbo"], str) \
            or not DTBO_RE.match(ov["arquivo_dtbo"]):
        raise Falha(f"{nome}.arquivo_dtbo: nome-base .dtbo obrigatorio")
    _sha(ov["sha256"], f"{nome}.sha256")
    _lista_str(ov["compatible"], f"{nome}.compatible", COMPAT_RE,
               1, MAX_COMPAT)
    _lista_str(ov["fornece_simbolos"], f"{nome}.fornece_simbolos",
               SIMBOLO_RE, 0, MAX_SIMBOLOS)
    _lista_str(ov["requer_simbolos"], f"{nome}.requer_simbolos",
               SIMBOLO_RE, 0, MAX_SIMBOLOS)
    comum = set(ov["fornece_simbolos"]) & set(ov["requer_simbolos"])
    if comum:
        raise Falha(f"{nome}: overlay fornece e requer o mesmo simbolo "
                    f"{sorted(comum)} (auto-dependencia)")
    if not isinstance(ov["alvos"], list) \
            or not 1 <= len(ov["alvos"]) <= MAX_ALVOS:
        raise Falha(f"{nome}.alvos: lista de 1..{MAX_ALVOS} obrigatoria")
    vistos = set()
    for j, alvo in enumerate(ov["alvos"]):
        _chaves(alvo, ALVO, f"{nome}.alvos[{j}]")
        _caminho(alvo["caminho"], f"{nome}.alvos[{j}].caminho")
        _lista_str(alvo["propriedades"],
                   f"{nome}.alvos[{j}].propriedades", PROP_RE,
                   1, MAX_PROPS)
        for prop in alvo["propriedades"]:
            chave = (alvo["caminho"], prop)
            if chave in vistos:
                raise Falha(f"{nome}: alvo duplicado dentro do overlay "
                            f"{chave}")
            vistos.add(chave)
    if not isinstance(ov["sobrescreve"], list) \
            or len(ov["sobrescreve"]) > MAX_ALVOS * MAX_PROPS:
        raise Falha(f"{nome}.sobrescreve: lista obrigatoria")
    declaradas = set()
    for j, sobre in enumerate(ov["sobrescreve"]):
        _chaves(sobre, SOBRE, f"{nome}.sobrescreve[{j}]")
        if not isinstance(sobre["overlay"], str) \
                or not ID_RE.match(sobre["overlay"]):
            raise Falha(f"{nome}.sobrescreve[{j}].overlay invalido")
        _caminho(sobre["caminho"], f"{nome}.sobrescreve[{j}].caminho")
        if not isinstance(sobre["propriedade"], str) \
                or not PROP_RE.match(sobre["propriedade"]):
            raise Falha(f"{nome}.sobrescreve[{j}].propriedade invalida")
        chave = (sobre["overlay"], sobre["caminho"],
                 sobre["propriedade"])
        if chave in declaradas:
            raise Falha(f"{nome}.sobrescreve: declaracao duplicada "
                        f"{chave}")
        declaradas.add(chave)
    return ov


def _composicao(base, overlays, ordem):
    ids = [ov["id"] for ov in overlays]
    if len(set(ids)) != len(ids):
        raise Falha("pilha.overlays: id duplicado na pilha")
    arquivos = [ov["arquivo_dtbo"] for ov in overlays]
    if len(set(arquivos)) != len(arquivos):
        raise Falha("pilha.overlays: arquivo_dtbo duplicado na pilha")
    shas = [ov["sha256"] for ov in overlays]
    if len(set(shas)) != len(shas):
        raise Falha("pilha.overlays: sha256 duplicado (mesmo dtbo duas "
                    "vezes na pilha)")
    if base["sha256"] in shas:
        raise Falha("pilha: sha256 de overlay igual ao da base "
                    "(confusao dtb/dtbo)")
    # ordem tem de ser permutacao exata dos ids
    if not isinstance(ordem, list) or len(ordem) != len(ids) \
            or sorted(map(str, ordem)) != sorted(ids) \
            or len(set(ordem)) != len(ordem):
        raise Falha("pilha.ordem_aplicacao: permutacao exata dos ids "
                    "obrigatoria (sem faltar, sobrar ou repetir)")
    posicao = {oid: i for i, oid in enumerate(ordem)}
    # compatible: cada overlay casa com a base (senao nao aplica nela)
    compat_base = set(base["compatible"])
    for ov in overlays:
        if not compat_base & set(ov["compatible"]):
            raise Falha(f"overlay {ov['id']}: compatible disjunto do "
                        "da base (nao aplica nesta base)")
    simbolos_base = set(base["simbolos"])
    try:
        fornecedores = overlay8_grafo.mapa_fornecedores(overlays)
    except overlay8_grafo.FalhaGrafo as exc:
        raise Falha(str(exc)) from exc
    for simbolo, dono in fornecedores.items():
        if simbolo in simbolos_base:
            raise Falha(f"overlay {dono} fornece simbolo {simbolo!r} "
                        "que ja existe na base (sombreamento de simbolo)")
    # ciclo antes da posicao: ciclo tem motivo proprio, nao "ordem"
    deps = overlay8_grafo.dependencias(overlays, fornecedores)
    try:
        overlay8_grafo.detectar_ciclo(deps)
    except overlay8_grafo.FalhaGrafo as exc:
        raise Falha(str(exc)) from exc
    for ov in overlays:
        for simbolo in ov["requer_simbolos"]:
            if simbolo in simbolos_base:
                continue
            dono = fornecedores.get(simbolo)
            if dono is None:
                raise Falha(f"overlay {ov['id']} requer simbolo "
                            f"{simbolo!r} nao resolvido (nem base nem "
                            "overlay da pilha fornece)")
            if posicao[dono] >= posicao[ov["id"]]:
                raise Falha(f"overlay {ov['id']} requer simbolo "
                            f"{simbolo!r} de {dono}, que so entra "
                            "depois na ordem_aplicacao")
    # sobrescrita: todo conflito declarado, nenhuma declaracao fantasma
    conflitos = overlay8_grafo.conflitos_de_alvo(overlays, ordem)
    conjunto = set(conflitos)
    declarados = set()
    for ov in overlays:
        for sobre in ov["sobrescreve"]:
            chave = (sobre["overlay"], ov["id"], sobre["caminho"],
                     sobre["propriedade"])
            if sobre["overlay"] == ov["id"]:
                raise Falha(f"overlay {ov['id']} declara sobrescrever "
                            "a si mesmo")
            if sobre["overlay"] not in posicao:
                raise Falha(f"overlay {ov['id']} declara sobrescrever "
                            f"overlay inexistente {sobre['overlay']!r}")
            if posicao[sobre["overlay"]] > posicao[ov["id"]]:
                raise Falha(f"overlay {ov['id']} declara sobrescrever "
                            f"{sobre['overlay']}, que entra depois "
                            "dele na ordem (sobrescrita impossivel)")
            declarados.add(chave)
    for anterior, posterior, caminho, prop in conflitos:
        if (anterior, posterior, caminho, prop) not in declarados:
            raise Falha(f"sobrescrita silenciosa: {posterior} escreve "
                        f"{prop!r} em {caminho} por cima de {anterior} "
                        "sem declarar em sobrescreve")
    fantasmas = declarados - conjunto
    if fantasmas:
        raise Falha(f"sobrescreve fantasma (sem conflito real): "
                    f"{sorted(fantasmas)}")


def validar(doc):
    _travas(doc)
    pilha = doc["pilha"]
    _chaves(pilha, PILHA, "pilha")
    estado = pilha["estado"]
    if estado == "NAO_EXTRAIDO":
        for campo in ("base_dtb", "overlays", "ordem_aplicacao"):
            if pilha[campo] is not None:
                raise Falha(f"pilha.{campo} com dado em NAO_EXTRAIDO: "
                            "null honesto obrigatorio")
        _proveniencia(doc["proveniencia"], tem_dado=False)
        return doc
    if estado != "COMPOSTA":
        raise Falha(f"pilha.estado desconhecido: {estado!r}")
    if pilha["base_dtb"] is None or pilha["overlays"] is None \
            or pilha["ordem_aplicacao"] is None:
        raise Falha("pilha COMPOSTA parcial: base/overlays/ordem "
                    "todos obrigatorios (parcial e FAIL)")
    base = _base(pilha["base_dtb"])
    overlays = pilha["overlays"]
    if not isinstance(overlays, list) \
            or not MIN_OVERLAYS <= len(overlays) <= MAX_OVERLAYS:
        raise Falha(f"pilha.overlays: {MIN_OVERLAYS}..{MAX_OVERLAYS} "
                    "overlays (pilha de 1 e a lane w1, nao composicao)")
    for i, ov in enumerate(overlays):
        _overlay(ov, i)
    _composicao(base, overlays, pilha["ordem_aplicacao"])
    _proveniencia(doc["proveniencia"], tem_dado=True)
    return doc


def main(argv):
    if len(argv) < 2:
        print("uso: overlay8_checker.py <arquivo.json> [...]",
              file=sys.stderr)
        return 2
    falhou = False
    for nome in argv[1:]:
        try:
            validar(carregar(Path(nome).read_text(encoding="utf-8")))
        except (Falha, OSError) as exc:
            print(f"FAIL {nome}: {exc}")
            falhou = True
        else:
            print(f"PASS {nome}")
    return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
