#!/usr/bin/env python3
"""Checker fail-closed w7-73-charger7 (offline, HW=0, NAO-FLASHABLE).

Valida um plano de arbitragem charger<->gauge. Teto possivel e pedir
revisao com carga proibida; authorizes=false em qualquer saida.
Exit 0 = teto, 1 = bloqueado, 2 = erro de leitura/uso.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import charger7_model as m  # noqa: E402

_RE_IP = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
_HOME = "/ho" + "me/"


def _norm(texto):
    sem = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in sem if not unicodedata.combining(c)).lower()


def _inteiro(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _texto(v):
    return isinstance(v, str) and bool(v.strip())


def _varrer(obj, caminho, bloqueios):
    if isinstance(obj, str):
        n = _norm(obj)
        for tok in m.TOKENS_EXECUCAO:
            if tok in n:
                bloqueios.append(f"token-execucao:{caminho}:{tok.strip()}")
        if _RE_IP.search(obj) or _HOME in obj:
            bloqueios.append(f"identificador-proibido:{caminho}")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            _varrer(v, f"{caminho}.{k}", bloqueios)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _varrer(v, f"{caminho}[{i}]", bloqueios)


def validar(plano):
    """Retorna lista de bloqueadores (vazia = teto offline)."""
    b = []
    if not isinstance(plano, dict):
        return ["plano-nao-e-objeto"]
    if set(plano) != set(m.CHAVES_PLANO):
        b.append("chaves-plano-divergentes")
    for campo, esperado in (("lane", m.LANE), ("kernel", m.KERNEL),
                            ("device", m.DEVICE), ("soc", m.SOC),
                            ("rotulo", m.ROTULO), ("veredito", m.VEREDITO),
                            ("gauge_hipotese", m.GAUGE_HIPOTESE)):
        if plano.get(campo) != esperado:
            b.append(f"{campo}-divergente")
    if not _inteiro(plano.get("prova_hw")) or plano.get("prova_hw") != 0:
        b.append("prova-hw-nao-zero")
    for campo in ("authorizes", "executar", "carga_autorizada"):
        if plano.get(campo) is not False:
            b.append(f"{campo}-nao-false-estrito")
    if plano.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazio")
    proibidos = plano.get("proibidos")
    if not isinstance(proibidos, list) or not all(
            _texto(p) for p in proibidos or []):
        b.append("proibidos-invalido")
    else:
        if len(set(proibidos)) != len(proibidos):
            b.append("proibidos-duplicado")
        if not m.PROIBIDOS_OBRIGATORIOS.issubset(set(proibidos)):
            b.append("proibidos-incompleto")

    limites = {}
    telemetria = plano.get("telemetria")
    if not isinstance(telemetria, list):
        b.append("telemetria-invalida")
        telemetria = []
    vistos = []
    for item in telemetria:
        if not isinstance(item, dict) or set(item) != set(m.CHAVES_TELEMETRIA):
            b.append("telemetria-chaves-divergentes")
            continue
        sinal = item["sinal"]
        vistos.append(sinal)
        if sinal not in m.TELEMETRIA_OBRIGATORIA:
            b.append(f"sinal-desconhecido:{sinal}")
            continue
        if item["fonte"] != m.TELEMETRIA_OBRIGATORIA[sinal]:
            b.append(f"fonte-errada:{sinal}")
        if not _inteiro(item["idade_s"]) or item["idade_s"] < 0:
            b.append(f"idade-invalida:{sinal}")
        if not _inteiro(item["limite_frescor_s"]) or item["limite_frescor_s"] <= 0:
            b.append(f"limite-frescor-invalido:{sinal}")
        elif _inteiro(item["idade_s"]) and item["idade_s"] > item["limite_frescor_s"]:
            b.append(f"telemetria-stale:{sinal}")
        else:
            limites[sinal] = item["limite_frescor_s"]
        if item["plausivel"] is not True:
            b.append(f"telemetria-implausivel:{sinal}")
        if not _texto(item["lacuna"]):
            b.append(f"lacuna-vazia:{sinal}")
    if len(set(vistos)) != len(vistos):
        b.append("sinal-duplicado")
    for sinal in m.TELEMETRIA_OBRIGATORIA:
        if sinal not in vistos:
            b.append(f"sinal-ausente:{sinal}")
    for fresco, velho in m.ORDEM_FRESCOR:
        if fresco in limites and velho in limites and limites[fresco] > limites[velho]:
            b.append(f"frescor-invertido:{fresco}>{velho}")

    vetos = plano.get("vetos")
    if not isinstance(vetos, list):
        b.append("vetos-invalido")
        vetos = []
    ids, vigente_esperado = [], "nenhum"
    candidatos = []
    for veto in vetos:
        if not isinstance(veto, dict) or set(veto) != set(m.CHAVES_VETO):
            b.append("veto-chaves-divergentes")
            continue
        vid = veto["id"]
        ids.append(vid)
        if vid not in m.VETOS_OBRIGATORIOS:
            b.append(f"veto-desconhecido:{vid}")
            continue
        origem, prioridade = m.VETOS_OBRIGATORIOS[vid]
        if veto["origem"] != origem:
            b.append(f"veto-origem-errada:{vid}")
        if veto["prioridade"] != prioridade or not _inteiro(veto["prioridade"]):
            b.append(f"veto-prioridade-errada:{vid}")
        if veto["estado"] not in m.ESTADOS_VETO:
            b.append(f"veto-estado-invalido:{vid}")
        elif veto["estado"] in ("ativo", "desconhecido"):
            # Desconhecido veta igual a ativo: sem prova, nao libera.
            candidatos.append((prioridade, vid))
        if not _texto(veto["lacuna"]):
            b.append(f"veto-lacuna-vazia:{vid}")
    if len(set(ids)) != len(ids):
        b.append("veto-duplicado")
    for vid in m.VETOS_OBRIGATORIOS:
        if vid not in ids:
            b.append(f"veto-ausente:{vid}")
    if candidatos:
        vigente_esperado = min(candidatos)[1]

    decisao = plano.get("decisao")
    if not isinstance(decisao, dict) or set(decisao) != set(m.CHAVES_DECISAO):
        b.append("decisao-chaves-divergentes")
    else:
        # Invariante da lane: nem com todos os vetos inativos a
        # terminacao e permitida aqui (prova_hw=0, authorizes=false).
        if decisao["terminacao"] != "proibida":
            b.append("terminacao-nao-proibida")
        if decisao["autoridade_full"] != "nenhuma":
            b.append("autoridade-full-nao-nenhuma")
        if decisao["veto_vigente"] != vigente_esperado:
            b.append(f"veto-vigente-errado:esperado-{vigente_esperado}")
        if not _texto(decisao["lacuna"]):
            b.append("decisao-lacuna-vazia")

    _varrer(plano, "plano", b)
    return sorted(set(b))


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"veredito": m.BLOQUEADO, "authorizes": False,
                          "erro": "uso: charger7_check.py <plano.json>"}))
        return 2
    try:
        plano = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(json.dumps({"veredito": m.BLOQUEADO, "authorizes": False,
                          "erro": f"leitura: {type(exc).__name__}"}))
        return 2
    bloqueios = validar(plano)
    print(json.dumps({
        "lane": m.LANE, "rotulo": m.ROTULO, "prova_hw": 0,
        "authorizes": False, "carga_autorizada": False,
        "veredito": m.TETO if not bloqueios else m.BLOQUEADO,
        "bloqueadores": bloqueios,
    }, ensure_ascii=False, sort_keys=True))
    return 0 if not bloqueios else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
