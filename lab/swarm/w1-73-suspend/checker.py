#!/usr/bin/env python3
"""w1-73-suspend: checker fail-closed. NAO-FLASHABLE, authorizes=false sempre.

Fundação 7.3/rodin (MT6899): só s2idle é desenho plausível; deep/shallow/disk,
SPM, RTC wake e toda fonte de wakeup seguem NÃO provados no rodin 7.3.
Qualquer alegação sem evidência RO do rodin (ou OK humano p/ gate humano)
reprova. Parser nunca inventa estado a partir de texto vazio.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REQUIRED_FORBIDDEN = {
    "flash", "reboot", "fastboot", "slot-switch", "ufs-write",
    "rtcwake", "write-sys-power-state", "write-wakealarm", "dl0-playback",
}
REQUIRED_DEEP_PREREQS = {
    "spm-firmware-e-driver", "dram-self-refresh", "pmic-irq-wake",
    "rtc-wake-cap-e-irq", "resume-de-drivers-auditado",
    "inventario-ro-rodin", "ok-explicito-deivison",
}
REQUIRED_SOURCES = {
    "power-button", "rtc", "pmic-irq", "touch", "fingerprint",
    "usb-typec", "conninfra", "modem-ccci", "scp-sensor-hub",
}
GATE_ORDER = [
    "inventario-ro", "mem-sleep-lido-ro", "wakeup-sources-lidas-ro",
    "spm-provado", "deep-provado", "ok-explicito-deivison",
]
# Evidência que nunca fecha gate nem prova hardware.
WEAK_EVIDENCE = {"desenho", "sintetica", "qemu", "log-android", "outro-aparelho"}


def parse_mem_sleep(texto):
    if not isinstance(texto, str):
        raise ValueError("mem_sleep: texto nao-string")
    opcoes, selecionado = [], None
    for tok in texto.split():
        m = re.fullmatch(r"\[?([a-z0-9_-]+)\]?", tok)
        if not m or tok.count("[") != tok.count("]"):
            raise ValueError(f"mem_sleep: token invalido {tok!r}")
        nome = m.group(1)
        if nome in opcoes:
            raise ValueError(f"mem_sleep: duplicata {nome}")
        opcoes.append(nome)
        if tok.startswith("["):
            if selecionado is not None:
                raise ValueError("mem_sleep: dois selecionados")
            selecionado = nome
    return {"opcoes": opcoes, "selecionado": selecionado,
            "deep_disponivel": "deep" in opcoes}


def parse_power_state(texto):
    if not isinstance(texto, str):
        raise ValueError("power_state: texto nao-string")
    estados = texto.split()
    if len(estados) != len(set(estados)):
        raise ValueError("power_state: duplicata")
    desconhecidos = set(estados) - {"freeze", "standby", "mem", "disk"}
    if desconhecidos:
        raise ValueError(f"power_state: desconhecido {sorted(desconhecidos)}")
    return {"estados": estados, "disk": "disk" in estados}


def parse_wakeup_count(texto):
    if not isinstance(texto, str):
        raise ValueError("wakeup_count: texto nao-string")
    t = texto.strip()
    if t == "":
        return None  # vazio = desconhecido, nunca 0 inventado
    if not re.fullmatch(r"[0-9]+", t):
        raise ValueError("wakeup_count: negativo/nao-numerico")
    return int(t)


PARSERS = {"mem_sleep": parse_mem_sleep, "power_state": parse_power_state,
           "wakeup_count": parse_wakeup_count}


def check(spec):
    """Retorna lista de erros; vazia = PASS (mas nunca autoriza nada)."""
    e = []
    if not isinstance(spec, dict):
        return ["spec nao e objeto"]
    if spec.get("lane") != "w1-73-suspend":
        e.append("lane != w1-73-suspend")
    if spec.get("kernel") != "7.3" or spec.get("device") != "rodin" \
            or spec.get("soc") != "MT6899":
        e.append("alvo != 7.3/rodin/MT6899")
    if spec.get("status") != "NAO-FLASHABLE":
        e.append("status != NAO-FLASHABLE")
    if spec.get("flash_authorized") is not False:
        e.append("flash_authorized != false")
    if spec.get("authorizes") is not False:
        e.append("authorizes != false")

    states = spec.get("states") or {}
    if set(states) != {"s2idle", "shallow", "deep", "disk"}:
        e.append("states != {s2idle,shallow,deep,disk}")
    for nome, st in states.items():
        if not isinstance(st, dict):
            e.append(f"state {nome} nao-objeto"); continue
        if st.get("proven_on_rodin_73") and st.get("evidence") in WEAK_EVIDENCE:
            e.append(f"state {nome} provado com evidencia fraca")
        if nome != "s2idle" and st.get("claimed_available"):
            e.append(f"state {nome} alegado disponivel sem prova (fail-closed)")
        if nome == "deep" and st.get("claimed_available") \
                and not REQUIRED_DEEP_PREREQS <= set(spec.get("prerequisites_deep") or []):
            e.append("deep alegado sem prerequisitos completos")
    if not REQUIRED_DEEP_PREREQS <= set(spec.get("prerequisites_deep") or []):
        e.append("prerequisites_deep incompletos")

    fontes = spec.get("wakeup_sources") or []
    ids = [f.get("id") for f in fontes if isinstance(f, dict)]
    if set(ids) != REQUIRED_SOURCES or len(ids) != len(set(ids)):
        e.append("wakeup_sources incompletas/duplicadas")
    for f in fontes:
        if f.get("proven_on_rodin_73") or f.get("enabled_claim"):
            e.append(f"fonte {f.get('id')} alegada provada/habilitada sem RO")

    gates = spec.get("gates") or []
    if [g.get("id") for g in gates if isinstance(g, dict)] != GATE_ORDER:
        e.append("gates fora de ordem/incompletos")
    for g in gates:
        if g.get("authorizes") is not False:
            e.append(f"gate {g.get('id')} authorizes != false")
        if g.get("closed"):
            ev = g.get("evidence")
            ok_ev = "ok-explicito-humano" if g.get("id") == "ok-explicito-deivison" \
                else "leitura-rodin-ro"
            if ev != ok_ev:
                e.append(f"gate {g.get('id')} fechado com evidencia {ev!r} != {ok_ev}")

    med = spec.get("measurements") or {}
    for k in ("consumo_s2idle_mw", "consumo_deep_mw",
              "latencia_resume_ms", "taxa_sucesso_suspend_pct"):
        if med.get(k) is not None:
            e.append(f"medicao {k} importada/inventada (deve ser null)")

    if not REQUIRED_FORBIDDEN <= set(spec.get("forbidden_actions") or []):
        e.append("forbidden_actions incompletas")

    for ex in spec.get("parser_examples") or []:
        fn = PARSERS.get(ex.get("tipo"))
        if fn is None:
            e.append(f"parser desconhecido {ex.get('tipo')}"); continue
        try:
            got = fn(ex.get("texto"))
        except ValueError as exc:
            e.append(f"exemplo {ex.get('id')}: {exc}"); continue
        if got != ex.get("esperado"):
            e.append(f"exemplo {ex.get('id')}: {got!r} != {ex.get('esperado')!r}")
    if len(spec.get("parser_examples") or []) < 5:
        e.append("parser_examples < 5")
    return e


def main(argv):
    paths = argv[1:] or [str(HERE / "spec.json")]
    rc = 0
    for p in paths:
        try:
            spec = json.loads(Path(p).read_text(encoding="utf-8"))
        except Exception as exc:  # fail-closed: ilegivel reprova
            print(f"FAIL {p}: {exc}"); rc = 1; continue
        erros = check(spec)
        # Fixture fail-* PASSA no harness se o checker a reprova.
        if Path(p).name.startswith("fail-"):
            print(("PASS(reprovada) " if erros else "FAIL(aceita!) ") + p
                  + (": " + "; ".join(erros) if erros else ""))
            rc |= 0 if erros else 1
        else:
            print(("FAIL " if erros else "PASS ") + p
                  + (": " + "; ".join(erros) if erros else " NAO-FLASHABLE authorizes=false"))
            rc |= 1 if erros else 0
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
