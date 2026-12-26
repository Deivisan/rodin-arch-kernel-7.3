#!/usr/bin/env python3
"""Checker fail-closed w1-73-keys: teclas fisicas 7.3 (NAO-FLASHABLE, HW0).

Somente desenho: power (mediatek,pmic-keys proposta) + volume up/down
(gpio-keys proposta), GPIOs/polaridade/debounce TBD (null). Nunca autoriza
bind, evdev, wakeup, DTS/config, flash, reboot ou UFS. Qualquer
*authorizes/*_authorized != False, celula/gate aprovado, GPIO inventado,
keycode trocado, wakeup-source alegado, heranca 6.6/sintetico como prova
ou ordem quebrada => FAIL. avaliar_tecla e descritivo: authorizes=False.
"""
import json, sys
from pathlib import Path

TECLAS = ["power", "volume-up", "volume-down"]
GATES = ["dts-73-keys", "binding-verificado", "gpio-pinctrl-eint",
         "pmic-keys-dono", "polaridade-debounce", "wakeup-suspend",
         "ok-explicito-hw"]
KEYCODES = {"power": "KEY_POWER", "volume-up": "KEY_VOLUMEUP",
            "volume-down": "KEY_VOLUMEDOWN"}
ESTADOS_CELULA = {"B", "P"}
ESTADOS_GATE = {"bloqueado", "pendente"}


def _varrer_authorizes(obj, caminho="$"):
    erros = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            if (k.endswith("authorizes") or k.endswith("_authorized")) and v is not False:
                erros.append(f"{caminho}.{k} != false")
            erros += _varrer_authorizes(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            erros += _varrer_authorizes(v, f"{caminho}[{i}]")
    return erros


def validar(spec):
    e = []
    if not isinstance(spec, dict):
        return ["spec nao e objeto"]
    if spec.get("lane") != "w1-73-keys" or spec.get("kernel") != "7.3":
        e.append("lane/kernel divergente")
    if spec.get("nao_flashable") is not True or spec.get("hw") != "HW0":
        e.append("nao_flashable/HW0 ausente")
    e += _varrer_authorizes(spec)

    her = spec.get("realidade_herdada", {})
    for campo in ("dts73_keys_presente", "heranca_como_prova_73",
                  "gpio_volume_conhecido", "pmic_keys_bound_73"):
        if her.get(campo) is not False:
            e.append(f"realidade_herdada.{campo} != false (sem prova 7.3)")

    ident = spec.get("identidade_desenho", {})
    if ident.get("power_via") != "mediatek,pmic-keys-proposta":
        e.append("power fora da proposta mediatek,pmic-keys")
    if ident.get("volume_via") != "gpio-keys-proposta":
        e.append("volume fora da proposta gpio-keys")
    if ident.get("keycodes") != KEYCODES:
        e.append("keycodes divergentes/trocados")
    for campo in ("gpio_volume_up", "gpio_volume_down", "active_low", "debounce_ms"):
        if ident.get(campo) is not None:
            e.append(f"{campo} inventado (esperado null/TBD)")
    if ident.get("wakeup_source") is not False:
        e.append("wakeup-source alegado sem gate suspend")
    if ident.get("config_aplicada") is not False or ident.get("dts_aplicado") is not False:
        e.append("config/DTS aplicado")

    ordem = spec.get("ordem_ativacao", [])
    if ordem != TECLAS:
        e.append("ordem_ativacao divergente (power antes de volume)")
    if spec.get("ordem_teardown") != list(reversed(TECLAS)):
        e.append("teardown nao e inversa exata")

    teclas = spec.get("teclas", [])
    if [t.get("id") for t in teclas] != TECLAS:
        e.append("teclas divergentes/fora de ordem")
    for t in teclas:
        if t.get("estado") != "somente-desenho" or t.get("bound") is not False \
                or t.get("escritas_executadas") is not False \
                or t.get("evdev_alegado") is not False:
            e.append(f"tecla {t.get('id')} nao e somente-desenho inerte")

    gates = spec.get("gates", [])
    if [g.get("id") for g in gates] != GATES:
        e.append("gates divergentes/fora de ordem")
    for g in gates:
        if g.get("estado") not in ESTADOS_GATE:
            e.append(f"gate {g.get('id')} estado proibido: {g.get('estado')}")

    matriz = spec.get("matriz_tecla_gate", {})
    if sorted(matriz) != sorted(TECLAS):
        e.append("matriz: linhas divergentes")
    for t in TECLAS:
        linha = matriz.get(t, {})
        if sorted(linha) != sorted(GATES):
            e.append(f"matriz[{t}]: colunas incompletas/duplicadas")
            continue
        for g in GATES:
            if linha[g].get("estado") not in ESTADOS_CELULA:
                e.append(f"celula {t}x{g} aprovada/proibida")

    ev = spec.get("evidencia", {})
    for campo in ("sintetica_como_prova", "evtest_alegado", "pressionamento_alegado"):
        if ev.get(campo) is not False:
            e.append(f"evidencia.{campo} alegada")
    return e


def avaliar_tecla(spec, tecla, gates_descritos=()):
    """Descritivo apenas. Mesmo com todos os gates descritos: authorizes=False."""
    if tecla not in TECLAS:
        return {"tecla": tecla, "estado": "desconhecida", "authorizes": False}
    linha = spec.get("matriz_tecla_gate", {}).get(tecla, {})
    bloqueios = [g for g in GATES if linha.get(g, {}).get("estado") == "B"]
    pendentes = [g for g in GATES if g not in gates_descritos]
    return {"tecla": tecla, "estado": "somente-desenho",
            "bloqueios": bloqueios, "pendentes": pendentes,
            "authorizes": False, "bind_authorized": False,
            "wakeup_authorized": False, "flash_authorized": False}


def main(argv):
    alvo = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name("spec.json")
    try:
        spec = json.loads(alvo.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        print(f"FAIL {alvo.name}: leitura/JSON: {exc}")
        return 1
    erros = validar(spec)
    if erros:
        print(f"FAIL {alvo.name}: " + "; ".join(erros))
        return 1
    print(f"PASS {alvo.name}: desenho keys 7.3 fail-closed, authorizes=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
