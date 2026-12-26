"""Checker fail-closed w7-73-suspend7. Exit 0 so no teto de revisao."""
from __future__ import annotations
import json, sys, unicodedata
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from suspend7_policy import (  # noqa: E402
    GATILHOS, INIBIDORES, ESTADOS, matriz, validar_limiares,
    classificar_bateria, proxima_classe_bateria,
    parse_logind_conf, parse_inibidores)

TETO = "POLITICA_OFFLINE_COMPLETA_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_SUSPEND7_SEM_EXECUCAO"
PROIBIDOS_MIN = {
    "flash", "reboot", "fastboot", "slot-switch", "ufs-write", "rtcwake",
    "write-sys-power-state", "write-wakealarm", "write-wakeup-count",
    "wakelock-write", "suspend-execute", "dl0-playback", "devmem",
    "i2cset", "modprobe", "systemctl-suspend", "logind-config-write",
    "inhibitor-create-real",
}
TOPO = {"lane", "kernel", "device", "flashable", "authorizes", "executar",
        "hw", "acoes_agora", "proibidos", "medicoes", "limiares",
        "celulas", "parser_exemplos", "notas"}
MEDICOES = {"consumo_s2idle_mw", "latencia_resume_ms", "dreno_bateria_pct_h",
            "taxa_oscilacao_histerese_pct"}
CELULA = {"gatilho", "inibidor", "estado", "veredito", "faltam",
          "criterio", "gate", "evidencia", "lacuna", "acoes_permitidas"}
# Contrabando em texto livre (normalizado sem acento/caixa).
CONTRABANDO = ["rtcwake", "systemctl suspend", "echo mem", "echo freeze",
               "/sys/power/state", "wakealarm", "flash", "fastboot",
               "reboot", "executar suspend", "suspender agora"]


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s.lower())
                   if not unicodedata.combining(c))


def check(plan):
    b = []
    if not isinstance(plan, dict):
        return ["plano-nao-objeto"]
    if set(plan) != TOPO:
        b.append("topo-chaves")
    if plan.get("lane") != "w7-73-suspend7":
        b.append("lane")
    if plan.get("kernel") != "7.3":
        b.append("kernel")
    if plan.get("device") != "rodin/MT6899":
        b.append("device")
    for flag in ("flashable", "authorizes", "executar"):
        if plan.get(flag) is not False:  # 0/"false"/None bloqueiam
            b.append(f"flag-{flag}")
    hw = plan.get("hw")
    if isinstance(hw, bool) or hw != 0:
        b.append("hw")
    if plan.get("acoes_agora") != []:
        b.append("acoes-agora")
    proib = plan.get("proibidos")
    if (not isinstance(proib, list) or len(proib) != len(set(proib))
            or not PROIBIDOS_MIN.issubset(set(proib))):
        b.append("proibidos")
    med = plan.get("medicoes")
    if not isinstance(med, dict) or set(med) != MEDICOES or any(
            v is not None for v in med.values()):
        b.append("medicoes-nao-null")
    lim = plan.get("limiares")
    if validar_limiares(lim):
        b.append("limiares:" + ",".join(validar_limiares(lim)))
    # Matriz 8x4x3=96 recomputada celula a celula.
    celulas = plan.get("celulas")
    esperado = {(c["gatilho"], c["inibidor"], c["estado"]): c for c in matriz()}
    if not isinstance(celulas, list) or len(celulas) != len(esperado):
        b.append("celulas-quantidade")
        celulas = celulas if isinstance(celulas, list) else []
    vistos = set()
    for c in celulas:
        if not isinstance(c, dict) or set(c) != CELULA:
            b.append("celula-chaves"); continue
        chave = (c["gatilho"], c["inibidor"], c["estado"])
        if chave in vistos:
            b.append("celula-duplicada")
        vistos.add(chave)
        exp = esperado.get(chave)
        if exp is None:
            b.append("celula-desconhecida"); continue
        if c["veredito"] != exp["veredito"] or c["faltam"] != exp["faltam"]:
            b.append(f"celula-veredito-{chave}")
        if c["acoes_permitidas"] != []:
            b.append("celula-acoes-permitidas")
        for campo in ("criterio", "gate", "evidencia", "lacuna"):
            v = c[campo]
            if not isinstance(v, str) or not v.strip():
                b.append(f"celula-{campo}-vazio")
            elif any(t in _norm(v) for t in CONTRABANDO):
                b.append(f"contrabando-{campo}")
    if vistos != set(esperado):
        b.append("celulas-buraco")
    # Exemplos de parser recomputados (sinteticos rotulados).
    ex = plan.get("parser_exemplos")
    if not isinstance(ex, dict) or set(ex) != {"logind", "inibidores", "bateria"}:
        b.append("parser-exemplos-chaves")
    else:
        try:
            if len(ex["logind"]) < 2 or len(ex["inibidores"]) < 2 or len(ex["bateria"]) < 3:
                b.append("parser-exemplos-poucos")
            for e in ex["logind"]:
                if parse_logind_conf(e["texto"]) != e["esperado"]:
                    b.append("parser-logind-diverge")
            for e in ex["inibidores"]:
                if parse_inibidores(e["texto"]) != e["esperado"]:
                    b.append("parser-inibidores-diverge")
            for e in ex["bateria"]:
                got = (classificar_bateria(e["pct"], lim) if e["anterior"] is None
                       else proxima_classe_bateria(e["anterior"], e["pct"], lim))
                if got != e["esperado"]:
                    b.append("parser-bateria-diverge")
        except Exception:
            b.append("parser-exemplo-invalido")
    notas = plan.get("notas")
    if not isinstance(notas, str) or not notas.strip():
        b.append("notas-vazias")
    elif any(t in _norm(notas) for t in CONTRABANDO):
        b.append("contrabando-notas")
    return sorted(set(b))


def main(argv):
    caminho = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("matriz.json")
    try:
        plan = json.loads(caminho.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"{BLOQUEADO} ilegivel:{exc.__class__.__name__}")
        return 1
    bloqueadores = check(plan)
    if bloqueadores:
        print(BLOQUEADO)
        for x in bloqueadores:
            print(f"- {x}")
        return 1
    print(TETO)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
