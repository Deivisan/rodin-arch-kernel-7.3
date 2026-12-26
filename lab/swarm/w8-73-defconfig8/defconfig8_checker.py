"""Checker fail-closed da composicao de fragmentos defconfig 7.3.

Semantica modelada (merge_config.sh / Kconfig fragment merge):
- camadas aplicam em ordem; ultima atribuicao vence (last-wins);
- simbolo ausente numa camada nao apaga valor anterior;
- "n" explicito (not-set) sobrescreve "y"/"m" anteriores;
- duplicar simbolo dentro da MESMA camada e ambiguo: bloqueia;
- conflito entre camadas (valores divergentes) so passa se declarado
  com vencedor, valor final e camadas derrotadas exatos;
- resultado resolvido, origem de cada simbolo e hash canonico do
  fragmento resolvido precisam bater com o calculado, nao com o dito.
Teto: pedir revisao. Nunca autoriza executar/flashar.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from defconfig8_policy import (  # noqa: E402
    BLOQUEADO, CAMADAS, CHAVES_PLANO, DEVICE, FINAL_EXATO, KERNEL, LANE,
    PROIBIDOS, SIMBOLOS, SOC, TETO,
)

_IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
_HOME = "/" + "home" + "/"
_TOKENS_EXEC = ("fastboot", "dd if=", "/dev/block", "insmod", "aplay",
                "reboot", "flash ")


def _valor_valido(simbolo, valor):
    tipo = SIMBOLOS.get(simbolo)
    if tipo == "bool":
        return valor in ("y", "n")
    if tipo == "tristate":
        return valor in ("y", "m", "n")
    if tipo == "int":
        return type(valor) is int and 1 <= valor <= 64
    if tipo == "string":
        return (isinstance(valor, str) and 0 < len(valor) <= 64
                and '"' not in valor and "\n" not in valor)
    return False


def resolver(camadas):
    """Aplica last-wins. Retorna (resolvido, conflitos).

    resolvido: lista ordenada {simbolo, valor, origem}.
    conflitos: lista ordenada {simbolo, vencedor_camada, valor_final,
    derrotados} so para simbolos com valores divergentes entre camadas.
    """
    final = {}
    historico = {}
    for camada in camadas:
        for atr in camada["atribuicoes"]:
            s, v = atr["simbolo"], atr["valor"]
            historico.setdefault(s, []).append((camada["nome"], v))
            final[s] = {"simbolo": s, "valor": v, "origem": camada["nome"]}
    resolvido = [final[s] for s in sorted(final)]
    conflitos = []
    for s in sorted(historico):
        hist = historico[s]
        if len({str(v) for _, v in hist}) > 1:
            vencedor, valor = hist[-1]
            conflitos.append({
                "simbolo": s,
                "vencedor_camada": vencedor,
                "valor_final": valor,
                "derrotados": [n for n, v in hist[:-1] if v != valor],
            })
    return resolvido, conflitos


def texto_canonico(resolvido):
    linhas = []
    for item in resolvido:
        s, v = item["simbolo"], item["valor"]
        if v == "n":
            linhas.append(f"# CONFIG_{s} is not set")
        elif isinstance(v, str) and SIMBOLOS.get(s) == "string":
            linhas.append(f'CONFIG_{s}="{v}"')
        else:
            linhas.append(f"CONFIG_{s}={v}")
    return "\n".join(linhas) + "\n"


def hash_canonico(resolvido):
    return hashlib.sha256(texto_canonico(resolvido).encode()).hexdigest()


def avaliar(plano):
    b = []
    if not isinstance(plano, dict):
        return {"veredito": BLOQUEADO, "bloqueadores": ["plano-nao-objeto"]}
    if set(plano) != CHAVES_PLANO:
        b.append("chaves-plano-divergentes")
    if plano.get("lane") != LANE:
        b.append("lane-divergente")
    if plano.get("kernel") != KERNEL:
        b.append("kernel-divergente")
    if plano.get("device") != DEVICE or plano.get("soc") != SOC:
        b.append("device-soc-divergente")
    if type(plano.get("hw")) is not int or plano.get("hw") != 0:
        b.append("hw-nao-zero-estrito")
    for campo, esperado in (("nao_flashable", True), ("flashable", False),
                            ("executar", False), ("authorizes", False)):
        if type(plano.get(campo)) is not bool or plano.get(campo) is not esperado:
            b.append(f"flag-{campo}-invalida")
    if plano.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazias")
    if plano.get("proibidos") != PROIBIDOS:
        b.append("proibidos-divergentes")
    if plano.get("veredito_declarado") != TETO:
        b.append("veredito-declarado-divergente")

    camadas = plano.get("camadas")
    estrutura_ok = isinstance(camadas, list) and len(camadas) == len(CAMADAS)
    if not estrutura_ok:
        b.append("camadas-estrutura-invalida")
        camadas = camadas if isinstance(camadas, list) else []
    nomes = [c.get("nome") if isinstance(c, dict) else None for c in camadas]
    if nomes != CAMADAS:
        b.append("camadas-ordem-divergente")

    for camada in camadas:
        if not isinstance(camada, dict) or set(camada) != {"nome", "atribuicoes"}:
            b.append("camada-chaves-divergentes")
            continue
        atrs = camada["atribuicoes"]
        if not isinstance(atrs, list) or not atrs:
            b.append(f"camada-{camada.get('nome')}-vazia")
            continue
        simbolos = []
        for atr in atrs:
            if not isinstance(atr, dict) or set(atr) != {"simbolo", "valor"}:
                b.append("atribuicao-chaves-divergentes")
                continue
            s, v = atr["simbolo"], atr["valor"]
            simbolos.append(s)
            if s not in SIMBOLOS:
                b.append(f"simbolo-desconhecido-{s}")
            elif not _valor_valido(s, v):
                b.append(f"valor-invalido-{s}")
            if isinstance(v, str) and (_IP.search(v) or _HOME in v
                                       or any(t in v for t in _TOKENS_EXEC)):
                b.append(f"valor-contrabando-{s}")
        if simbolos != sorted(simbolos):
            b.append(f"camada-{camada.get('nome')}-fora-de-ordem")
        if len(set(simbolos)) != len(simbolos):
            b.append(f"camada-{camada.get('nome')}-duplicado")

    resolvido = conflitos = None
    try:
        resolvido, conflitos = resolver(camadas)
    except (KeyError, TypeError):
        b.append("composicao-incomputavel")
    if resolvido is not None:
        if plano.get("resolvido_declarado") != resolvido:
            b.append("resolvido-declarado-divergente")
        if plano.get("conflitos_declarados") != conflitos:
            b.append("conflitos-declarados-divergentes")
        esperado_hash = hash_canonico(resolvido)
        declarado = plano.get("hash_canonico")
        if not (isinstance(declarado, str)
                and re.fullmatch(r"[0-9a-f]{64}", declarado or "")):
            b.append("hash-formato-invalido")
        elif declarado != esperado_hash:
            b.append("hash-canonico-divergente")
        final = {i["simbolo"]: i["valor"] for i in resolvido}
        if set(final) != set(SIMBOLOS):
            b.append("resolvido-incompleto-ou-excedente")
        for simbolo, esperado in FINAL_EXATO.items():
            if final.get(simbolo) != esperado:
                b.append(f"final-{simbolo}-divergente")
        # Idempotencia: recompor o resolvido como camada unica reproduz
        # o mesmo hash (sem conflito novo).
        unico = [{"nome": "resolvido", "atribuicoes": [
            {"simbolo": i["simbolo"], "valor": i["valor"]}
            for i in resolvido]}]
        re_resolvido, re_conflitos = resolver(unico)
        if hash_canonico(re_resolvido) != esperado_hash or re_conflitos:
            b.append("composicao-nao-idempotente")

    veredito = TETO if not b else BLOQUEADO
    return {"veredito": veredito, "bloqueadores": sorted(set(b)),
            "resolvido": resolvido, "conflitos": conflitos,
            "authorizes": False, "hw": 0, "nao_flashable": True}


def main(argv):
    base = Path(__file__).resolve().parent
    alvo = Path(argv[1]) if len(argv) > 1 else base / "fixtures" / "pass-composicao.json"
    try:
        plano = json.loads(alvo.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"veredito": BLOQUEADO, "erro": str(exc)}))
        return 2
    resultado = avaliar(plano)
    print(json.dumps({k: resultado[k] for k in
                      ("veredito", "bloqueadores", "authorizes", "hw")},
                     ensure_ascii=False, sort_keys=True))
    return 0 if resultado["veredito"] == TETO else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
