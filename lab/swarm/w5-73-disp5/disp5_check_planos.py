#!/usr/bin/env python3
"""Checker de composicao DRM (planos/formatos/FB) fail-closed — w5-73-disp5.

Offline, stdlib apenas. Eixo novo vs lanes disp anteriores: w1/w4 sao
timing/link/DSC (descricao e fusao), w2/w3 sao a sequencia do painel
(descricao e fusao). Esta lane valida a DESCRICAO da composicao: planos
(primary/overlay/cursor), formatos packed, zpos, rotacoes, escala e a
aritmetica exata do framebuffer primario sobre o unico dado conhecido
do painel rodin/MT6899, 1220x2712. Timing/DSC nao entram aqui e seguem
null nas lanes deles — nada aqui os infere.

Nao afirma plano, formato nem rotacao reais: a matriz canonica e
NAO_EXTRAIDO com composicao/proveniencia null (null honesto) e as
fixtures EXTRAIDO sao sinteticas de forma. Catalogo de formatos, tetos
(<=8 planos, cursor <=256x256, escala 250..4000 milli, FB <=256 MiB),
primary sem escala, cursor no topo do zpos e listas em ordem canonica
sao politica de sanidade do checker, nao dado do painel; se a extracao
real divergir, a lane e revisada com a fonte na mao — nunca se forca o
dado a caber no checker.

Travas do topo (inviolaveis, mesmo com composicao completa e coerente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Composicao valida NAO autoriza
flash, merge, DL0 nem escrita no rodin.

Uso: disp5_check_planos.py <arquivo.json> [...] -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w5-73-disp5/planos-drm/v1"
LANE = "w5-73-disp5"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
# fourcc packed -> (bytes/pixel, tem alpha). Planar/YUV fora de proposito:
# stride de plano unico nao descreve chroma subsampled sem inventar regra.
FORMATOS = {
    "AB30": (4, True),    # ARGB2101010
    "AR24": (4, True),    # ARGB8888
    "BG24": (3, False),   # BGR888
    "RG16": (2, False),   # RGB565
    "XR24": (4, False),   # XRGB8888
}
TIPOS = ("primary", "overlay", "cursor")
ROTACOES = (0, 90, 180, 270)
FONTES = {  # fonte -> (pode apresentar dado hoje?, metodo exigido)
    "vendor": (True, "extracao_overlay"),
    "serie": (True, "extracao_serie"),
    "hw66": (True, "medicao_hw66"),  # observado no 6.6, nao transfere p/ 7.3
    "binding": (False, None),    # binding e schema, nunca composicao
    "datasheet": (False, None),  # datasheet do painel ausente
    "hw73": (False, None),       # medicao HW 7.3 ausente (HW=0)
}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "painel", "estado", "composicao",
        "proveniencia"}
PAINEL = {"largura", "altura"}
COMPOSICAO = {"total_planos", "rotacao_painel", "planos", "fb_primario"}
PLANO = {"id", "nome", "tipo", "formatos", "zpos", "rotacoes",
         "escala_min_milli", "escala_max_milli",
         "largura_max", "altura_max"}
FB = {"largura", "altura", "formato", "alinhamento_bytes",
      "stride_bytes", "tamanho_bytes"}
PROVENIENCIA = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
NOME_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
MAX_PLANOS = 8
MAX_DIM = 8192
MAX_CURSOR = 256
ESCALA_MIN, ESCALA_MAX = 250, 4000  # milli: 1000 = 1:1
MAX_FB_BYTES = 256 * 1024 * 1024
MAX_ALINHAMENTO = 4096


class Falha(Exception):
    pass


def _int(v, nome, minimo=None, maximo=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Falha(f"{nome}: inteiro obrigatorio (bool/float proibidos), veio {v!r}")
    if minimo is not None and v < minimo:
        raise Falha(f"{nome}: {v} < minimo {minimo}")
    if maximo is not None and v > maximo:
        raise Falha(f"{nome}: {v} > maximo {maximo}")
    return v


def _chaves(obj, esperado, nome):
    if not isinstance(obj, dict):
        raise Falha(f"{nome}: objeto obrigatorio, veio {type(obj).__name__}")
    if set(obj) != esperado:
        raise Falha(f"{nome}: chaves {sorted(obj)} != {sorted(esperado)}")


def _sem_float(obj, caminho="$"):
    if isinstance(obj, float):
        raise Falha(f"float proibido em {caminho}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{caminho}[{i}]")


def _lista_canonica(v, nome, permitidos):
    """Lista nao-vazia, sem duplicado, ordem canonica crescente."""
    if not isinstance(v, list) or not v:
        raise Falha(f"{nome}: lista nao-vazia obrigatoria, veio {v!r}")
    for item in v:
        if item not in permitidos or isinstance(item, bool):
            raise Falha(f"{nome}: item fora do catalogo: {item!r}")
    if len(set(v)) != len(v):
        raise Falha(f"{nome}: item duplicado em {v!r}")
    if v != sorted(v):
        raise Falha(f"{nome}: fora da ordem canonica crescente: {v!r}")
    return v


def _validar_plano(p, nome):
    _chaves(p, PLANO, nome)
    _int(p["id"], f"{nome}.id", 0, 1023)
    if not isinstance(p["nome"], str) or not NOME_RE.match(p["nome"]):
        raise Falha(f"{nome}.nome invalido: {p['nome']!r}")
    if p["tipo"] not in TIPOS:
        raise Falha(f"{nome}.tipo fora de {TIPOS}: {p['tipo']!r}")
    _lista_canonica(p["formatos"], f"{nome}.formatos", FORMATOS)
    _int(p["zpos"], f"{nome}.zpos", 0, MAX_PLANOS - 1)
    _lista_canonica(p["rotacoes"], f"{nome}.rotacoes", ROTACOES)
    emin = _int(p["escala_min_milli"], f"{nome}.escala_min_milli",
                ESCALA_MIN, ESCALA_MAX)
    emax = _int(p["escala_max_milli"], f"{nome}.escala_max_milli",
                ESCALA_MIN, ESCALA_MAX)
    if emin > emax:
        raise Falha(f"{nome}: escala_min_milli {emin} > escala_max_milli {emax}")
    if not emin <= 1000 <= emax:
        raise Falha(f"{nome}: escala {emin}..{emax} nao contem 1000 (1:1)")
    _int(p["largura_max"], f"{nome}.largura_max", 1, MAX_DIM)
    _int(p["altura_max"], f"{nome}.altura_max", 1, MAX_DIM)
    if p["tipo"] == "primary" and (emin, emax) != (1000, 1000):
        raise Falha(f"{nome}: primary sem escala nesta lane (1000..1000), "
                    f"veio {emin}..{emax}")
    if p["tipo"] == "cursor":
        if p["largura_max"] > MAX_CURSOR or p["altura_max"] > MAX_CURSOR:
            raise Falha(f"{nome}: cursor acima do teto {MAX_CURSOR}x{MAX_CURSOR}")
        if not any(FORMATOS[f][1] for f in p["formatos"]):
            raise Falha(f"{nome}: cursor sem formato com alpha em {p['formatos']}")


def _validar_composicao(c):
    _chaves(c, COMPOSICAO, "composicao")
    rot = _int(c["rotacao_painel"], "composicao.rotacao_painel")
    if rot not in ROTACOES:
        raise Falha(f"composicao.rotacao_painel fora de {ROTACOES}: {rot}")
    planos = c["planos"]
    if not isinstance(planos, list) or not 1 <= len(planos) <= MAX_PLANOS:
        raise Falha(f"composicao.planos: lista de 1..{MAX_PLANOS}, veio {planos!r}")
    total = _int(c["total_planos"], "composicao.total_planos", 1, MAX_PLANOS)
    if total != len(planos):
        raise Falha(f"composicao.total_planos {total} != len(planos) {len(planos)}")
    for i, p in enumerate(planos):
        _validar_plano(p, f"composicao.planos[{i}]")
    ids = [p["id"] for p in planos]
    if len(set(ids)) != len(ids):
        raise Falha(f"composicao.planos: id duplicado em {ids}")
    nomes = [p["nome"] for p in planos]
    if len(set(nomes)) != len(nomes):
        raise Falha(f"composicao.planos: nome duplicado em {nomes}")
    tipos = [p["tipo"] for p in planos]
    if tipos.count("primary") != 1:
        raise Falha(f"composicao.planos: exatamente 1 primary, veio {tipos}")
    if tipos.count("cursor") > 1:
        raise Falha(f"composicao.planos: no maximo 1 cursor, veio {tipos}")
    zpos = sorted(p["zpos"] for p in planos)
    if zpos != list(range(len(planos))):
        raise Falha(f"composicao.planos: zpos tem de ser 0..{len(planos) - 1} "
                    f"sem buraco/duplicado, veio {zpos}")
    primario = next(p for p in planos if p["tipo"] == "primary")
    cursor = next((p for p in planos if p["tipo"] == "cursor"), None)
    if cursor is not None and cursor["zpos"] != len(planos) - 1:
        raise Falha("composicao.planos: cursor fora do topo do zpos "
                    f"({cursor['zpos']} != {len(planos) - 1})")
    if rot not in primario["rotacoes"]:
        raise Falha(f"rotacao_painel {rot} nao suportada pelo primary "
                    f"{primario['rotacoes']}")

    fb = c["fb_primario"]
    _chaves(fb, FB, "composicao.fb_primario")
    # Rotacao 90/270 troca os eixos do FB em relacao ao painel fisico.
    esp_l, esp_a = (ALTURA, LARGURA) if rot in (90, 270) else (LARGURA, ALTURA)
    larg = _int(fb["largura"], "fb_primario.largura", 1, MAX_DIM)
    alt = _int(fb["altura"], "fb_primario.altura", 1, MAX_DIM)
    if (larg, alt) != (esp_l, esp_a):
        raise Falha(f"fb_primario {larg}x{alt} != esperado {esp_l}x{esp_a} "
                    f"para rotacao_painel {rot} sobre {LARGURA}x{ALTURA}")
    if fb["formato"] not in FORMATOS:
        raise Falha(f"fb_primario.formato fora do catalogo: {fb['formato']!r}")
    if fb["formato"] not in primario["formatos"]:
        raise Falha(f"fb_primario.formato {fb['formato']} nao esta nos "
                    f"formatos do primary {primario['formatos']}")
    if primario["largura_max"] < larg or primario["altura_max"] < alt:
        raise Falha(f"primary {primario['largura_max']}x{primario['altura_max']} "
                    f"nao cobre o FB {larg}x{alt}")
    alinh = _int(fb["alinhamento_bytes"], "fb_primario.alinhamento_bytes",
                 1, MAX_ALINHAMENTO)
    if alinh & (alinh - 1):
        raise Falha(f"fb_primario.alinhamento_bytes nao e potencia de 2: {alinh}")
    bpp = FORMATOS[fb["formato"]][0]
    stride_esp = -(-(larg * bpp) // alinh) * alinh
    stride = _int(fb["stride_bytes"], "fb_primario.stride_bytes", 1)
    if stride != stride_esp:
        raise Falha(f"fb_primario.stride_bytes {stride} != "
                    f"align_up({larg}*{bpp}, {alinh}) = {stride_esp}")
    tamanho = _int(fb["tamanho_bytes"], "fb_primario.tamanho_bytes", 1,
                   MAX_FB_BYTES)
    if tamanho != stride * alt:
        raise Falha(f"fb_primario.tamanho_bytes {tamanho} != "
                    f"stride*altura = {stride}*{alt} = {stride * alt}")


def _validar_proveniencia(prov):
    _chaves(prov, PROVENIENCIA, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"proveniencia.fonte desconhecida: {fonte!r}")
    pode, metodo = FONTES[fonte]
    if not pode:
        raise Falha(f"proveniencia.fonte {fonte} nao apresenta composicao hoje")
    if prov["metodo"] != metodo:
        raise Falha(f"proveniencia.metodo {prov['metodo']!r} != {metodo!r} "
                    f"para fonte {fonte}")
    if not isinstance(prov["sha256"], str) or not SHA_RE.match(prov["sha256"]):
        raise Falha(f"proveniencia.sha256 invalido: {prov['sha256']!r}")


def validar(doc):
    """Levanta Falha no primeiro problema; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE:
        raise Falha(f"lane {doc['lane']!r} != {LANE!r}")
    if doc["kernel"] != KERNEL:
        raise Falha(f"kernel {doc['kernel']!r} != {KERNEL!r}")
    if doc["verdict"] != "BLOCKED":
        raise Falha(f"verdict tem de ser BLOCKED, veio {doc['verdict']!r}")
    if doc["authorizes"] is not False:
        raise Falha(f"authorizes tem de ser false, veio {doc['authorizes']!r}")
    if doc["flashable"] is not False:
        raise Falha(f"flashable tem de ser false (NAO-FLASHABLE), "
                    f"veio {doc['flashable']!r}")
    if isinstance(doc["hw_executado"], bool) or doc["hw_executado"] != 0:
        raise Falha(f"hw_executado tem de ser 0, veio {doc['hw_executado']!r}")
    _chaves(doc["gates"], set(GATES), "gates")
    for g in GATES:
        if doc["gates"][g] != "NAO-RODADO":
            raise Falha(f"gate {g}={doc['gates'][g]!r}: so NAO-RODADO nesta lane")
    _chaves(doc["painel"], PAINEL, "painel")
    if doc["painel"]["largura"] != LARGURA or doc["painel"]["altura"] != ALTURA:
        raise Falha(f"painel tem de ser {LARGURA}x{ALTURA} (unico dado conhecido)")
    estado = doc["estado"]
    if estado == "NAO_EXTRAIDO":
        if doc["composicao"] is not None or doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO exige composicao e proveniencia null "
                        "(dado solto sem extracao e FAIL)")
    elif estado == "EXTRAIDO":
        if doc["composicao"] is None or doc["proveniencia"] is None:
            raise Falha("EXTRAIDO exige composicao e proveniencia presentes "
                        "(parcial e FAIL nesta lane)")
        _validar_proveniencia(doc["proveniencia"])
        _validar_composicao(doc["composicao"])
    else:
        raise Falha(f"estado desconhecido: {estado!r}")


def carregar(texto):
    """JSON estrito: chave duplicada e constante nao-JSON sao FAIL."""
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Falha(f"chave duplicada no JSON: {k!r}")
            obj[k] = v
        return obj
    try:
        return json.loads(texto, object_pairs_hook=hook,
                          parse_constant=lambda c: (_ for _ in ()).throw(
                              Falha(f"constante proibida: {c}")))
    except Falha:
        raise
    except Exception as e:  # JSON invalido = FAIL, nunca PASS
        raise Falha(f"JSON invalido: {e}") from e


def main(argv):
    if len(argv) < 2:
        print("uso: disp5_check_planos.py <arquivo.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for nome in argv[1:]:
        try:
            validar(carregar(Path(nome).read_text(encoding="utf-8")))
        except (Falha, OSError) as e:
            print(f"FAIL {nome}: {e}")
            rc = 1
        else:
            print(f"PASS {nome}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
