#!/usr/bin/env python3
"""Checker de pipeline de cor DRM (LUT/CTM/HDR/brilho) fail-closed — w6-73-disp6.

Offline, stdlib apenas. Eixo novo vs lanes disp anteriores: w1/w4 sao
timing/link/DSC (descricao e fusao), w2/w3 sao a sequencia do painel
(rails/reset/DCS/backlight, descricao e fusao), w5 e a composicao
(planos/formatos/FB primario). Esta lane valida a DESCRICAO do pipeline
de cor: espaco de cor, codificacao/faixa, curva de transferencia,
LUTs degamma/gamma, matriz CTM, metadados HDR e faixa de brilho,
sobre o unico dado conhecido do painel rodin/MT6899, 1220x2712.
Timing, DSC, sequencia e planos nao entram aqui e seguem null nas
lanes deles — nada aqui os infere (em especial, bits_por_componente
aqui e profundidade do pipeline de cor, nao o bpc do link DSI da w1).

Nao afirma espaco, curva, LUT, luminancia nem brilho reais: a matriz
canonica e NAO_EXTRAIDO com cor/proveniencia null (null honesto) e as
fixtures EXTRAIDO sao sinteticas de forma. Catalogos fechados, tetos
(LUT 16..4096 entradas potencia de 2, luminancia <=10000 nits, brilho
<=4095 niveis), soma de linha da CTM = 1000 milli, PQ/HLG so com HDR
e HDR exigindo 10 bits sao politica de sanidade do checker, nao dado
do painel; se a extracao real divergir, a lane e revisada com a fonte
na mao — nunca se forca o dado a caber no checker.

Travas do topo (inviolaveis, mesmo com cor completa e coerente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Cor valida NAO autoriza flash,
merge, DL0 nem escrita no rodin.

Uso: disp6_check_cor.py <arquivo.json> [...] -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w6-73-disp6/cor-drm/v1"
LANE = "w6-73-disp6"
KERNEL = "7.3"
LARGURA, ALTURA = 1220, 2712
ESPACOS = ("srgb", "bt709", "display_p3", "bt2020")
# Codificacao -> faixas permitidas. YCbCr subsampled so faz sentido com
# faixa limitada nesta lane (politica do checker, nao dado do painel).
CODIFICACOES = {
    "rgb": ("completa", "limitada"),
    "ycbcr444": ("completa", "limitada"),
    "ycbcr422": ("limitada",),
    "ycbcr420": ("limitada",),
}
CURVAS = ("linear", "srgb", "gamma", "pq", "hlg")
CURVAS_HDR = ("pq", "hlg")  # so com hdr.suportado=true
BITS = (8, 10)
LUT_BITS = (10, 12, 16)
FONTES = {  # fonte -> (pode apresentar dado hoje?, metodo exigido)
    "vendor": (True, "extracao_overlay"),
    "serie": (True, "extracao_serie"),
    "hw66": (True, "medicao_hw66"),  # observado no 6.6, nao transfere p/ 7.3
    "binding": (False, None),    # binding e schema, nunca cor
    "datasheet": (False, None),  # datasheet do painel ausente
    "hw73": (False, None),       # medicao HW 7.3 ausente (HW=0)
}
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "painel", "estado", "cor", "proveniencia"}
PAINEL = {"largura", "altura"}
COR = {"espaco_cor", "codificacao", "faixa", "bits_por_componente",
       "curva", "gamma_milli", "degamma_lut", "gamma_lut", "ctm",
       "hdr", "brilho"}
LUT = {"entradas", "bits_por_entrada", "tamanho_bytes"}
CTM = {"presente", "coeficientes_milli"}
HDR = {"suportado", "max_luminancia_nits", "min_luminancia_milli_nits",
       "max_cll_nits", "max_fall_nits"}
BRILHO = {"nivel_min", "nivel_max", "nivel_padrao", "total_niveis"}
PROVENIENCIA = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
LUT_MIN, LUT_MAX = 16, 4096
GAMMA_MIN, GAMMA_MAX = 1000, 3000  # milli: 2200 = gamma 2.2
CTM_COEF_MIN, CTM_COEF_MAX = -2000, 2000  # milli: 1000 = 1.0
MAX_LUMINANCIA = 10000  # nits
MAX_BRILHO = 4095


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


def _bool(v, nome):
    if not isinstance(v, bool):
        raise Falha(f"{nome}: bool obrigatorio, veio {v!r}")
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


def _validar_lut(lut, nome):
    """LUT presente ou null; tamanho recalculado sem arredondar."""
    if lut is None:
        return
    _chaves(lut, LUT, nome)
    entradas = _int(lut["entradas"], f"{nome}.entradas", LUT_MIN, LUT_MAX)
    if entradas & (entradas - 1):
        raise Falha(f"{nome}.entradas nao e potencia de 2: {entradas}")
    bits = _int(lut["bits_por_entrada"], f"{nome}.bits_por_entrada")
    if bits not in LUT_BITS:
        raise Falha(f"{nome}.bits_por_entrada fora de {LUT_BITS}: {bits}")
    # 3 canais (R,G,B), cada entrada ocupa ceil(bits/8) bytes.
    esperado = entradas * 3 * (-(-bits // 8))
    tamanho = _int(lut["tamanho_bytes"], f"{nome}.tamanho_bytes", 1)
    if tamanho != esperado:
        raise Falha(f"{nome}.tamanho_bytes {tamanho} != "
                    f"{entradas}*3*ceil({bits}/8) = {esperado}")


def _validar_ctm(ctm):
    _chaves(ctm, CTM, "cor.ctm")
    presente = _bool(ctm["presente"], "cor.ctm.presente")
    coef = ctm["coeficientes_milli"]
    if not presente:
        if coef is not None:
            raise Falha("cor.ctm: coeficientes presentes com presente=false")
        return
    if not isinstance(coef, list) or len(coef) != 9:
        raise Falha(f"cor.ctm.coeficientes_milli: lista de 9 (3x3), veio {coef!r}")
    for i, v in enumerate(coef):
        _int(v, f"cor.ctm.coeficientes_milli[{i}]", CTM_COEF_MIN, CTM_COEF_MAX)
    for linha in range(3):
        soma = sum(coef[linha * 3:linha * 3 + 3])
        if soma != 1000:
            raise Falha(f"cor.ctm: soma da linha {linha} = {soma} != 1000 milli "
                        "(branco nao preservado)")
        if coef[linha * 3 + linha] <= 0:
            raise Falha(f"cor.ctm: diagonal[{linha}] <= 0: "
                        f"{coef[linha * 3 + linha]}")


def _validar_hdr(hdr, cor):
    _chaves(hdr, HDR, "cor.hdr")
    suportado = _bool(hdr["suportado"], "cor.hdr.suportado")
    campos = ("max_luminancia_nits", "min_luminancia_milli_nits",
              "max_cll_nits", "max_fall_nits")
    if not suportado:
        for c in campos:
            if hdr[c] is not None:
                raise Falha(f"cor.hdr.{c} presente com suportado=false")
        if cor["curva"] in CURVAS_HDR:
            raise Falha(f"cor.curva {cor['curva']} exige hdr.suportado=true")
        return
    for c in campos:
        if hdr[c] is None:
            raise Falha(f"cor.hdr.{c} null com suportado=true (parcial e FAIL)")
    max_lum = _int(hdr["max_luminancia_nits"], "cor.hdr.max_luminancia_nits",
                   1, MAX_LUMINANCIA)
    min_lum = _int(hdr["min_luminancia_milli_nits"],
                   "cor.hdr.min_luminancia_milli_nits", 0)
    if min_lum >= max_lum * 1000:
        raise Falha(f"cor.hdr: min {min_lum} milli-nits >= max {max_lum} nits")
    max_cll = _int(hdr["max_cll_nits"], "cor.hdr.max_cll_nits",
                   1, MAX_LUMINANCIA)
    max_fall = _int(hdr["max_fall_nits"], "cor.hdr.max_fall_nits",
                    1, MAX_LUMINANCIA)
    if max_cll > max_lum:
        raise Falha(f"cor.hdr.max_cll_nits {max_cll} > max_luminancia {max_lum}")
    if max_fall > max_cll:
        raise Falha(f"cor.hdr.max_fall_nits {max_fall} > max_cll {max_cll}")
    if cor["bits_por_componente"] != 10:
        raise Falha("cor.hdr suportado exige bits_por_componente=10, veio "
                    f"{cor['bits_por_componente']!r}")
    if cor["espaco_cor"] not in ("display_p3", "bt2020"):
        raise Falha(f"cor.hdr suportado exige espaco display_p3/bt2020, "
                    f"veio {cor['espaco_cor']!r}")


def _validar_brilho(brilho):
    _chaves(brilho, BRILHO, "cor.brilho")
    minimo = _int(brilho["nivel_min"], "cor.brilho.nivel_min", 0, MAX_BRILHO)
    maximo = _int(brilho["nivel_max"], "cor.brilho.nivel_max", 0, MAX_BRILHO)
    padrao = _int(brilho["nivel_padrao"], "cor.brilho.nivel_padrao",
                  0, MAX_BRILHO)
    if minimo >= maximo:
        raise Falha(f"cor.brilho: nivel_min {minimo} >= nivel_max {maximo}")
    if not minimo <= padrao <= maximo:
        raise Falha(f"cor.brilho.nivel_padrao {padrao} fora de "
                    f"{minimo}..{maximo}")
    total = _int(brilho["total_niveis"], "cor.brilho.total_niveis", 1)
    if total != maximo - minimo + 1:
        raise Falha(f"cor.brilho.total_niveis {total} != "
                    f"{maximo}-{minimo}+1 = {maximo - minimo + 1}")


def _validar_cor(cor):
    _chaves(cor, COR, "cor")
    if cor["espaco_cor"] not in ESPACOS:
        raise Falha(f"cor.espaco_cor fora de {ESPACOS}: {cor['espaco_cor']!r}")
    if cor["codificacao"] not in CODIFICACOES:
        raise Falha(f"cor.codificacao fora de {tuple(CODIFICACOES)}: "
                    f"{cor['codificacao']!r}")
    faixas = CODIFICACOES[cor["codificacao"]]
    if cor["faixa"] not in faixas:
        raise Falha(f"cor.faixa {cor['faixa']!r} incompativel com "
                    f"codificacao {cor['codificacao']} (permitidas {faixas})")
    bits = _int(cor["bits_por_componente"], "cor.bits_por_componente")
    if bits not in BITS:
        raise Falha(f"cor.bits_por_componente fora de {BITS}: {bits}")
    if cor["curva"] not in CURVAS:
        raise Falha(f"cor.curva fora de {CURVAS}: {cor['curva']!r}")
    # gamma_milli presente sse curva=gamma.
    if cor["curva"] == "gamma":
        _int(cor["gamma_milli"], "cor.gamma_milli", GAMMA_MIN, GAMMA_MAX)
    elif cor["gamma_milli"] is not None:
        raise Falha(f"cor.gamma_milli presente com curva {cor['curva']} "
                    "(so curva=gamma carrega gamma)")
    _validar_lut(cor["degamma_lut"], "cor.degamma_lut")
    _validar_lut(cor["gamma_lut"], "cor.gamma_lut")
    # Curva linear sem nenhuma LUT e sem CTM nao descreve pipeline algum:
    # pelo menos um bloco de transformacao tem de estar presente.
    _validar_ctm(cor["ctm"])
    if (cor["degamma_lut"] is None and cor["gamma_lut"] is None
            and not cor["ctm"]["presente"]):
        raise Falha("cor: degamma_lut, gamma_lut e ctm todos ausentes "
                    "(pipeline vazio nao e descricao)")
    _validar_hdr(cor["hdr"], cor)
    _validar_brilho(cor["brilho"])


def _validar_proveniencia(prov):
    _chaves(prov, PROVENIENCIA, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"proveniencia.fonte desconhecida: {fonte!r}")
    pode, metodo = FONTES[fonte]
    if not pode:
        raise Falha(f"proveniencia.fonte {fonte} nao apresenta cor hoje")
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
        if doc["cor"] is not None or doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO exige cor e proveniencia null "
                        "(dado solto sem extracao e FAIL)")
    elif estado == "EXTRAIDO":
        if doc["cor"] is None or doc["proveniencia"] is None:
            raise Falha("EXTRAIDO exige cor e proveniencia presentes "
                        "(parcial e FAIL nesta lane)")
        _validar_proveniencia(doc["proveniencia"])
        _validar_cor(doc["cor"])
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
        print("uso: disp6_check_cor.py <arquivo.json> [...]", file=sys.stderr)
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
