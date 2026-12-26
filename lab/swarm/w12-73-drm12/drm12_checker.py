"""Checker fail-closed do desenho DRM atomic commit (w12-73-drm12).

Valida a *forma* de uma transacao atomica desenhada para o painel
1220x2712. Nao afirma timing/refresh/pixel-clock (sempre null), nao
afirma contagem real de encoders/overlays/cursor, formatos,
modificadores, rotacoes, zpos nem limites de escala (sempre null).
Mesmo um desenho coerente continua BLOCKED: NAO-FLASHABLE, HW=0,
authorizes=false, gates NAO-RODADO.
"""
import json

from drm12_model import (
    ALTURA,
    ESTADOS,
    FASES_COMMIT,
    FASES_TESTE,
    GATES,
    GATE_NAO_RODADO,
    KERNEL,
    LANE,
    LARGURA,
    ROLLBACK,
    SCHEMA,
    TIPOS_TRANSACAO,
    TOPOLOGIA_DESCONHECIDA,
    TOPOLOGIA_LOGICA,
)


class Drm12Error(ValueError):
    pass


def _fail(msg):
    raise Drm12Error(msg)


def _exact_keys(obj, keys, onde):
    if not isinstance(obj, dict):
        _fail(f"{onde}: esperado objeto")
    if set(obj) != set(keys):
        _fail(f"{onde}: chaves {sorted(obj)} != {sorted(keys)}")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _is_bool(v):
    return isinstance(v, bool)


def _sem_float(obj, onde="raiz"):
    if isinstance(obj, float):
        _fail(f"{onde}: float proibido")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{onde}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{onde}[{i}]")


def _retangulo(r, onde):
    _exact_keys(r, ("x", "y", "largura", "altura"), onde)
    for k, v in r.items():
        if not _is_int(v):
            _fail(f"{onde}.{k}: esperado int")
    if r["x"] < 0 or r["y"] < 0:
        _fail(f"{onde}: origem negativa")
    if r["largura"] <= 0 or r["altura"] <= 0:
        _fail(f"{onde}: tamanho nao positivo")
    if r["x"] + r["largura"] > LARGURA or r["y"] + r["altura"] > ALTURA:
        _fail(f"{onde}: fora do painel {LARGURA}x{ALTURA}")


def _topologia(t):
    _exact_keys(
        t,
        tuple(TOPOLOGIA_LOGICA) + TOPOLOGIA_DESCONHECIDA,
        "desenho.topologia",
    )
    for k, esperado in TOPOLOGIA_LOGICA.items():
        if not _is_int(t[k]) or t[k] != esperado:
            _fail(f"desenho.topologia.{k}: desenho exige {esperado} logico")
    for k in TOPOLOGIA_DESCONHECIDA:
        if t[k] is not None:
            _fail(f"desenho.topologia.{k}: desconhecido, deve ser null")


def _modo(m):
    _exact_keys(
        m,
        ("largura", "altura", "timing", "refresh_millihz", "pixel_clock_hz"),
        "desenho.modo",
    )
    if not _is_int(m["largura"]) or m["largura"] != LARGURA:
        _fail("desenho.modo.largura: so 1220 e conhecido")
    if not _is_int(m["altura"]) or m["altura"] != ALTURA:
        _fail("desenho.modo.altura: so 2712 e conhecido")
    for k in ("timing", "refresh_millihz", "pixel_clock_hz"):
        if m[k] is not None:
            _fail(f"desenho.modo.{k}: desconhecido, deve ser null")


def _transacao(tr):
    _exact_keys(
        tr,
        ("tipo", "flags", "mudancas", "plano", "crtc", "fases"),
        "desenho.transacao",
    )
    tipo = tr["tipo"]
    if tipo not in TIPOS_TRANSACAO:
        _fail(f"desenho.transacao.tipo: desconhecido {tipo!r}")

    flags = tr["flags"]
    _exact_keys(
        flags,
        ("test_only", "allow_modeset", "nonblock", "page_flip_event",
         "async_flip"),
        "desenho.transacao.flags",
    )
    for k, v in flags.items():
        if not _is_bool(v):
            _fail(f"desenho.transacao.flags.{k}: esperado bool")

    mud = tr["mudancas"]
    _exact_keys(
        mud,
        ("fb", "geometria_plano", "modo", "ativo", "rota_conector",
         "propriedades_cor"),
        "desenho.transacao.mudancas",
    )
    for k, v in mud.items():
        if not _is_bool(v):
            _fail(f"desenho.transacao.mudancas.{k}: esperado bool")
    if mud["propriedades_cor"]:
        _fail("mudancas.propriedades_cor: pipeline de cor desconhecido")

    plano = tr["plano"]
    _exact_keys(
        plano,
        ("fb_presente", "src", "dst", "fence_entrada", "fence_saida"),
        "desenho.transacao.plano",
    )
    for k in ("fb_presente", "fence_entrada", "fence_saida"):
        if not _is_bool(plano[k]):
            _fail(f"desenho.transacao.plano.{k}: esperado bool")
    if plano["fb_presente"]:
        _retangulo(plano["src"], "desenho.transacao.plano.src")
        _retangulo(plano["dst"], "desenho.transacao.plano.dst")
        # Limites de escala desconhecidos: so 1:1 e desenhado.
        if (plano["src"]["largura"] != plano["dst"]["largura"]
                or plano["src"]["altura"] != plano["dst"]["altura"]):
            _fail("plano: escala src!=dst sem limite conhecido")
    elif plano["src"] is not None or plano["dst"] is not None:
        _fail("plano: sem fb, src/dst devem ser null")

    crtc = tr["crtc"]
    _exact_keys(crtc, ("ativo_alvo", "evento"), "desenho.transacao.crtc")
    if crtc["ativo_alvo"] is not None and not _is_bool(crtc["ativo_alvo"]):
        _fail("desenho.transacao.crtc.ativo_alvo: bool ou null")
    if not _is_bool(crtc["evento"]):
        _fail("desenho.transacao.crtc.evento: esperado bool")
    if crtc["evento"] != flags["page_flip_event"]:
        _fail("crtc.evento deve casar com flags.page_flip_event")

    # Regras cruzadas de flags (politica do desenho, nao dado de HW).
    if flags["test_only"] and (flags["nonblock"] or flags["page_flip_event"]
                               or flags["async_flip"]):
        _fail("test_only nao combina com nonblock/evento/async")
    if flags["page_flip_event"] and not flags["nonblock"]:
        _fail("page_flip_event exige nonblock neste desenho")
    if flags["nonblock"] and not (plano["fence_saida"]
                                   or flags["page_flip_event"]):
        _fail("nonblock exige fence_saida ou evento de conclusao")
    precisa_modeset = mud["modo"] or mud["ativo"] or mud["rota_conector"]
    if precisa_modeset and not flags["allow_modeset"]:
        _fail("mudanca de modo/ativo/rota exige allow_modeset")
    if flags["async_flip"]:
        if not mud["fb"]:
            _fail("async_flip exige mudanca de fb")
        if (mud["geometria_plano"] or mud["modo"] or mud["ativo"]
                or mud["rota_conector"] or flags["allow_modeset"]
                or flags["test_only"]):
            _fail("async_flip so troca fb, sem modeset/geometria")

    # Coerencia por tipo.
    if tipo == "teste":
        if not flags["test_only"]:
            _fail("tipo teste exige test_only")
    elif flags["test_only"]:
        _fail("test_only so no tipo teste")
    if tipo == "plano":
        if precisa_modeset:
            _fail("tipo plano nao muda modo/ativo/rota")
        if not plano["fb_presente"]:
            _fail("tipo plano exige fb_presente")
        if not (mud["fb"] or mud["geometria_plano"]):
            _fail("tipo plano exige mudanca de fb ou geometria")
    if tipo == "modeset":
        if not precisa_modeset:
            _fail("tipo modeset exige mudanca de modo/ativo/rota")
        if not plano["fb_presente"] or crtc["ativo_alvo"] is not True:
            _fail("modeset exige fb e ativo_alvo=true")
    if tipo == "desativar":
        if not mud["ativo"] or crtc["ativo_alvo"] is not False:
            _fail("desativar exige mudanca de ativo e ativo_alvo=false")
        if plano["fb_presente"]:
            _fail("desativar nao mantem fb no plano")
    if tipo == "async_flip" and not flags["async_flip"]:
        _fail("tipo async_flip exige flag async_flip")
    if flags["async_flip"] and tipo != "async_flip":
        _fail("flag async_flip so no tipo async_flip")

    fases_esperadas = FASES_TESTE if tipo == "teste" else FASES_COMMIT
    if tr["fases"] != fases_esperadas:
        _fail(f"fases fora de ordem para {tipo}: {tr['fases']!r}")


def _desenho(d):
    _exact_keys(d, ("topologia", "modo", "transacao", "rollback"), "desenho")
    _topologia(d["topologia"])
    _modo(d["modo"])
    _transacao(d["transacao"])
    if d["rollback"] != ROLLBACK:
        _fail("desenho.rollback: politica diverge do desenho")


def validar(doc):
    """Levanta Drm12Error se invalido; retorna doc se valido (BLOCKED)."""
    _sem_float(doc)
    _exact_keys(
        doc,
        ("schema", "lane", "kernel", "painel", "estado", "verdict",
         "authorizes", "flashable", "hw_executado", "gates", "desenho",
         "proveniencia"),
        "raiz",
    )
    if doc["schema"] != SCHEMA:
        _fail("schema divergente")
    if doc["lane"] != LANE:
        _fail("lane divergente")
    if doc["kernel"] != KERNEL:
        _fail("kernel divergente")
    _exact_keys(doc["painel"], ("largura", "altura", "timing"), "painel")
    if not _is_int(doc["painel"]["largura"]) \
            or doc["painel"]["largura"] != LARGURA:
        _fail("painel.largura: so 1220 e conhecido")
    if not _is_int(doc["painel"]["altura"]) \
            or doc["painel"]["altura"] != ALTURA:
        _fail("painel.altura: so 2712 e conhecido")
    if doc["painel"]["timing"] is not None:
        _fail("painel.timing: desconhecido, deve ser null")

    # Travas do topo, sem excecao.
    if doc["verdict"] != "BLOCKED":
        _fail("verdict deve ser BLOCKED")
    if doc["authorizes"] is not False:
        _fail("authorizes deve ser false")
    if doc["flashable"] is not False:
        _fail("flashable deve ser false (NAO-FLASHABLE)")
    if not _is_int(doc["hw_executado"]) or doc["hw_executado"] != 0:
        _fail("hw_executado deve ser 0")
    _exact_keys(doc["gates"], GATES, "gates")
    for g in GATES:
        if doc["gates"][g] != GATE_NAO_RODADO:
            _fail(f"gates.{g}: deve ser NAO-RODADO nesta lane")

    if doc["estado"] not in ESTADOS:
        _fail(f"estado desconhecido {doc['estado']!r}")
    # Desenho nao e extracao: proveniencia nunca apresenta dado aqui.
    if doc["proveniencia"] is not None:
        _fail("proveniencia: desenho nao e extracao, deve ser null")
    if doc["estado"] == "NAO_EXTRAIDO":
        if doc["desenho"] is not None:
            _fail("NAO_EXTRAIDO com desenho solto")
    else:
        if doc["desenho"] is None:
            _fail("DESENHO sem desenho")
        _desenho(doc["desenho"])
    return doc


def _sem_duplicadas(pares):
    obj = {}
    for k, v in pares:
        if k in obj:
            _fail(f"chave JSON duplicada: {k}")
        obj[k] = v
    return obj


def _constante_proibida(nome):
    _fail(f"constante JSON proibida: {nome}")


def carregar(texto):
    """Parse JSON estrito: sem duplicadas, sem NaN/Infinity."""
    try:
        return json.loads(
            texto,
            object_pairs_hook=_sem_duplicadas,
            parse_constant=_constante_proibida,
        )
    except Drm12Error:
        raise
    except (ValueError, TypeError) as exc:
        raise Drm12Error(f"JSON invalido: {exc}") from exc


def validar_texto(texto):
    return validar(carregar(texto))
