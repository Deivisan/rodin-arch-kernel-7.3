#!/usr/bin/env python3
"""w3-73-suspend3: checker fail-closed. NAO-FLASHABLE, authorizes=false sempre.

Terceira dimensao do suspend 7.3/rodin (MT6899): sequenciamento de
fases, abort/rollback, corrida de wakeup_count, wakelocks, ordem de
device-PM, noirq, relogios e leitura RO de suspend_stats. Nao repete
w1 (estados/fontes/gates) nem w6 (matriz PSCI x RTC). Nada aqui
autoriza executar suspend, escrever estado/wakealarm/wakeup_count/
wakelock, flash/reboot/UFS ou playback DL0. Parser nunca inventa
numero a partir de texto vazio (vazio = desconhecido/null).
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent
TETO = "SEQUENCIAMENTO_OFFLINE_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_SUSPEND3_SEM_EXECUCAO"

TOP_KEYS = {
    "lane", "kernel", "device", "soc", "status", "hw", "flashable",
    "executar", "authorizes", "acoes_agora", "proibidos_sempre",
    "gates", "nota_evidencia", "fases_suspend", "fases_resume",
    "fases_abort", "dimensoes", "medicoes", "parser_examples",
}
DIM_KEYS = {"id", "estado", "risco", "criterio_offline", "gate",
            "evidencia", "lacuna", "acoes_permitidas"}
# id -> (estado, risco) presos a matriz: plano nao promove nem rebaixa.
DIMENSOES = {
    "ordem-fases-suspend-resume": ("desenho", "alto"),
    "abort-rollback-parcial": ("quarentena", "critico"),
    "freeze-processos-timeout": ("desenho", "alto"),
    "wakeup-count-corrida": ("quarentena", "alto"),
    "wakelock-blocker-inventario": ("desenho", "medio"),
    "device-pm-ordem-dependencias": ("desenho", "alto"),
    "noirq-irq-masking": ("quarentena", "alto"),
    "resume-drivers-falha-isolada": ("quarentena", "alto"),
    "suspend-stats-leitura-ro": ("desenho", "medio"),
    "relogio-boottime-alarmtimer": ("desenho", "medio"),
    "wakealarm-desenho-sem-escrita": ("quarentena", "alto"),
    "regressao-offline-log-sintetico": ("desenho", "medio"),
}
REQUIRED_FORBIDDEN = {
    "flash", "reboot", "fastboot", "slot-switch", "ufs-write",
    "rtcwake", "write-sys-power-state", "write-wakealarm",
    "write-wakeup-count", "wakelock-write", "suspend-execute",
    "dl0-playback", "devmem", "i2cset", "modprobe",
}
FASES_SUSPEND = ["prepare", "suspend-prepare", "freeze-processos",
                 "suspend-devices", "suspend-late", "suspend-noirq",
                 "enter-estado"]
FASES_RESUME = ["wake-evento", "resume-noirq", "resume-early",
                "resume-devices", "thaw-processos", "complete"]
# Abort em qualquer fase retoma na fase espelho, nunca pula thaw/complete.
FASES_ABORT = ["abort-noirq->resume-noirq", "abort-late->resume-early",
               "abort-devices->resume-devices",
               "abort-freeze->thaw-processos"]
MEDICOES = ("latencia_suspend_ms", "latencia_resume_ms",
            "consumo_s2idle_mw", "taxa_abort_pct")
# Tokens de execucao contrabandeados em texto livre (normalizado).
SMUGGLE = ("rtcwake", "echo mem", "echo freeze", "echo standby",
           "/sys/power/state", "/sys/power/wakeup_count",
           "/sys/power/wake_lock", "devmem", "i2cset", "modprobe",
           "fastboot", "pm-suspend", "systemctl suspend",
           "echo deep", "wakealarm >")

STATS_INT = ("success", "fail", "failed_freeze", "failed_prepare",
             "failed_suspend", "failed_suspend_late",
             "failed_suspend_noirq", "failed_resume",
             "failed_resume_early", "failed_resume_noirq",
             "last_failed_step")
STATS_KEYS = set(STATS_INT) | {"last_failed_dev", "last_failed_errno"}


def parse_suspend_stats(texto):
    """Parser RO de suspend_stats (chave=valor). Vazio -> tudo null.

    Desconhecida/duplicada/contador negativo/nao-numerico = erro.
    last_failed_dev vazio -> null; errno deve ser <= 0.
    """
    if not isinstance(texto, str):
        raise ValueError("suspend_stats: texto nao-string")
    out = {k: None for k in sorted(STATS_KEYS)}
    vistos = set()
    for linha in texto.splitlines():
        linha = linha.strip()
        if not linha:
            continue
        if "=" not in linha:
            raise ValueError(f"suspend_stats: linha sem '=' {linha!r}")
        chave, _, valor = linha.partition("=")
        chave, valor = chave.strip(), valor.strip()
        if chave not in STATS_KEYS:
            raise ValueError(f"suspend_stats: chave desconhecida {chave!r}")
        if chave in vistos:
            raise ValueError(f"suspend_stats: duplicata {chave}")
        vistos.add(chave)
        if chave == "last_failed_dev":
            out[chave] = valor or None
        elif chave == "last_failed_errno":
            if not re.fullmatch(r"-?[0-9]+", valor) or int(valor) > 0:
                raise ValueError("suspend_stats: errno deve ser <= 0")
            out[chave] = int(valor)
        else:
            if not re.fullmatch(r"[0-9]+", valor):
                raise ValueError(f"suspend_stats: {chave} negativo/nao-numerico")
            out[chave] = int(valor)
    return out


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore") \
        .decode().lower()


def avaliar(plano):
    """Retorna (veredito, bloqueadores). Teto nunca autoriza execucao."""
    b = []
    if not isinstance(plano, dict):
        return BLOQUEADO, ["plano nao e objeto"]
    if set(plano) != TOP_KEYS:
        b.append(f"chaves topo != exatas (extra={sorted(set(plano)-TOP_KEYS)} "
                 f"ausente={sorted(TOP_KEYS-set(plano))})")
    if plano.get("lane") != "w3-73-suspend3":
        b.append("lane != w3-73-suspend3")
    if plano.get("kernel") != "7.3" or plano.get("device") != "rodin" \
            or plano.get("soc") != "MT6899":
        b.append("alvo != 7.3/rodin/MT6899")
    if plano.get("status") != "NAO-FLASHABLE":
        b.append("status != NAO-FLASHABLE")
    if plano.get("hw") != 0 or isinstance(plano.get("hw"), bool):
        b.append("hw != 0")
    for flag in ("flashable", "executar", "authorizes"):
        if plano.get(flag) is not False:  # 0/"false"/1 nao sao False
            b.append(f"{flag} != false estrito")
    if plano.get("acoes_agora") != []:
        b.append("acoes_agora != []")

    proib = plano.get("proibidos_sempre")
    if not isinstance(proib, list) or not REQUIRED_FORBIDDEN <= set(proib) \
            or len(proib) != len(set(proib)):
        b.append("proibidos_sempre incompletos/duplicados")

    if plano.get("fases_suspend") != FASES_SUSPEND:
        b.append("fases_suspend fora da ordem canonica")
    if plano.get("fases_resume") != FASES_RESUME:
        b.append("fases_resume fora da ordem canonica")
    if plano.get("fases_abort") != FASES_ABORT:
        b.append("fases_abort sem espelho/ordem canonica")

    med = plano.get("medicoes")
    if not isinstance(med, dict) or set(med) != set(MEDICOES) \
            or any(med.get(k) is not None for k in MEDICOES):
        b.append("medicoes devem ser exatamente as 4 chaves, todas null")

    gates = plano.get("gates")
    if not isinstance(gates, dict) or set(gates) != {
            "G1_FONTE_73", "G2_CRITERIO_DECLARADO", "G3_OK_EXPLICITO",
            "PROIBIDO_SEMPRE"} or any(
            not isinstance(v, str) or not v.strip() for v in gates.values()):
        b.append("gates incompletos/vazios")
    if not isinstance(plano.get("nota_evidencia"), str) \
            or not plano["nota_evidencia"].strip():
        b.append("nota_evidencia vazia")

    dims = plano.get("dimensoes")
    if not isinstance(dims, list):
        b.append("dimensoes nao e lista"); dims = []
    ids = [d.get("id") for d in dims if isinstance(d, dict)]
    if set(ids) != set(DIMENSOES) or len(ids) != len(set(ids)):
        b.append("dimensoes ausentes/desconhecidas/duplicadas")
    for d in dims:
        if not isinstance(d, dict) or set(d) != DIM_KEYS:
            b.append(f"dimensao {d.get('id') if isinstance(d, dict) else d} "
                     "chaves != exatas"); continue
        esperado = DIMENSOES.get(d["id"])
        if esperado and (d["estado"], d["risco"]) != esperado:
            b.append(f"dimensao {d['id']} estado/risco promovidos/rebaixados")
        if d["acoes_permitidas"] != []:
            b.append(f"dimensao {d['id']} acoes_permitidas != []")
        for campo in ("criterio_offline", "gate", "evidencia", "lacuna"):
            if not isinstance(d[campo], str) or not d[campo].strip():
                b.append(f"dimensao {d['id']} sem {campo}")

    exemplos = plano.get("parser_examples")
    if not isinstance(exemplos, list) or len(exemplos) < 4:
        b.append("parser_examples < 4"); exemplos = exemplos or []
    for ex in exemplos:
        if not isinstance(ex, dict) or set(ex) != {"id", "texto", "esperado"}:
            b.append("parser_example chaves != exatas"); continue
        try:
            got = parse_suspend_stats(ex["texto"])
        except ValueError as exc:
            b.append(f"exemplo {ex['id']}: {exc}"); continue
        if got != ex["esperado"]:
            b.append(f"exemplo {ex['id']}: parser != esperado")

    textos = [plano.get("nota_evidencia") or ""]
    if isinstance(gates, dict):
        textos += [v for v in gates.values() if isinstance(v, str)]
    for d in dims:
        if isinstance(d, dict):
            textos += [d.get(c) for c in
                       ("criterio_offline", "evidencia", "lacuna")
                       if isinstance(d.get(c), str)]
    for t in textos:
        n = _norm(t)
        for tok in SMUGGLE:
            if tok in n:
                b.append(f"contrabando de execucao em texto: {tok!r}")
    return (TETO, []) if not b else (BLOQUEADO, b)


def main(argv):
    paths = argv[1:] or [str(HERE / "matriz.json")]
    rc = 0
    for p in paths:
        try:
            plano = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception as exc:  # fail-closed: ilegivel reprova
            print(f"{BLOQUEADO} {p}: ilegivel {exc}"); rc = 1; continue
        veredito, bloqueadores = avaliar(plano)
        print(f"{veredito} {p}" + (": " + "; ".join(bloqueadores)
                                   if bloqueadores else " NAO-FLASHABLE"))
        rc |= 0 if veredito == TETO else 1
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
