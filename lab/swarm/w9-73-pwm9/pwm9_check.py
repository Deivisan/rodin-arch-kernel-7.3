#!/usr/bin/env python3
"""Checker fail-closed w9-73-pwm9 (offline, stdlib, multi-doc).

Eixo: compartilhamento PWM backlight x vibrator (mesmo canal /
controller / mux, exclusao mutua, clock) com periodo/duty null —
distinto de w1-73-led (fundacao) e w8-73-led8 (escala de brilho).
PASS = docs coerentes e ainda NO_GO/NAO-FLASHABLE; nunca autoriza
load/flash/escrita PWM/sysfs/backlight/vibrator.
Uso: pwm9_check.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from pwm9_modelo import pwm9_conflito_possivel, pwm9_estado_valido

HERE = Path(__file__).resolve().parent
FILES = {"compartilhamento": "pwm9_compartilhamento.json",
         "invariantes": "pwm9_invariantes.json",
         "fronteiras": "pwm9_fronteiras.json"}
BASE = {"lane", "kernel", "rotulo", "veredito", "authorizes_load",
        "authorizes_flash", "authorizes_pwm_write", "authorizes_sysfs_write",
        "authorizes_backlight_write", "authorizes_vibrator_write",
        "flashable", "prova_hw"}
KEYS = {"compartilhamento": BASE | {"consumidores", "cenarios", "estado_atual"},
        "invariantes": BASE | {"invariantes"},
        "fronteiras": BASE | {"fronteiras", "periodo_ns", "duty_ns",
                              "frequencia_hz"}}
CONS = {"backlight_disp", "vibrator_haptics",
        "led_notificacao_hipotetico", "torch_flash_hipotetico"}
CEN = {"mesmo_canal", "mesmo_controller_canais_distintos",
       "controllers_distintos", "mux_pinctrl_alternado"}
INV = {"periodo_positivo_provado", "duty_entre_zero_e_periodo",
       "zero_duty_significado_polaridade", "atualizacao_atomica_periodo_duty",
       "exclusao_mutua_backlight_vibrator", "clock_refcount_compartilhado",
       "suspend_resume_restaura_dono", "enable_disable_ordem_segura",
       "sem_glitch_runt_pulse", "frequencia_sem_flicker_nem_audivel",
       "mapa_vibrator_amplitude_duty", "mapa_backlight_brilho_duty",
       "sysfs_permissao_e_escrita", "fail_safe_off_em_erro_thermal"}
FRONT = {"backlight_disp", "vibrator_haptics", "pwm_core_sysfs",
         "pinctrl_clock_mux", "pmic_isink_alternativa", "userspace_thermal"}


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"chave duplicada: {k}")
        d[k] = v
    return d


def pwm9_load_bundle():
    return {k: json.loads((HERE / v).read_text(), object_pairs_hook=_no_dup)
            for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def pwm9_apply_mutation(bundle, mut):
    if not isinstance(mut, dict) or set(mut) - {"op", "caminho", "valor", "campo"}:
        raise ValueError("mutacao invalida")
    b = copy.deepcopy(bundle)
    parts = mut["caminho"].split(".")
    if mut["op"] == "set":
        parent, last = _get(b, parts[:-1]), parts[-1]
        if isinstance(parent, list):
            parent[int(last)] = mut["valor"]
        else:
            parent[last] = mut["valor"]
    elif mut["op"] == "remove_where":
        lst = _get(b, parts)
        lst.remove(next(x for x in lst if x.get(mut["campo"]) == mut["valor"]))
    else:
        raise ValueError(f"op desconhecida: {mut['op']}")
    return b


def _conjunto(lst, esperado):
    return isinstance(lst, list) and len(lst) == len(esperado) and \
        {x.get("id") for x in lst if isinstance(x, dict)} == esperado


def pwm9_check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict) or set(doc) != KEYS[nome]:
            e.append(f"SCHEMA_{nome}"); continue
        if doc["lane"] != "w9-73-pwm9" or doc["kernel"] != "7.3":
            e.append(f"LANE_KERNEL_{nome}")
        if doc["rotulo"] != "NAO-FLASHABLE":
            e.append(f"ROTULO_{nome}")
        if doc["veredito"] != "NO_GO_PWM9_SHARING_HW":
            e.append(f"VEREDITO_{nome}")
        for k in ("authorizes_load", "authorizes_flash", "authorizes_pwm_write",
                  "authorizes_sysfs_write", "authorizes_backlight_write",
                  "authorizes_vibrator_write", "flashable"):
            if doc[k] is not False:
                e.append(f"AUTORIZA_{k}_{nome}")
        if isinstance(doc["prova_hw"], bool) or doc["prova_hw"] != 0 \
                or not isinstance(doc["prova_hw"], int):
            e.append(f"PROVA_HW_{nome}")
    if e:
        return e
    comp = bundle["compartilhamento"]
    cons = comp["consumidores"]
    if not _conjunto(cons, CONS):
        e.append("CONSUMIDORES_CONJUNTO")
    elif any(set(c) != {"id", "presenca_73", "controller_73", "canal_73",
                        "periodo_ns", "duty_ns", "duty_pct", "polaridade",
                        "enabled", "authorizes_write"}
             or c["presenca_73"] != "desconhecida"
             or c["controller_73"] != "desconhecido"
             or c["canal_73"] is not None or c["periodo_ns"] is not None
             or c["duty_ns"] is not None or c["duty_pct"] is not None
             or c["polaridade"] != "desconhecida" or c["enabled"] is not None
             or c["authorizes_write"] is not False for c in cons):
        e.append("CONSUMIDOR_INVENTADO_OU_AUTORIZA")
    else:
        by = {c["id"]: c for c in cons}
        if not pwm9_conflito_possivel(by["backlight_disp"],
                                      by["vibrator_haptics"]):
            e.append("CONFLITO_BACKLIGHT_VIBRATOR_NEGADO")
    cen = comp["cenarios"]
    if not _conjunto(cen, CEN):
        e.append("CENARIOS_CONJUNTO")
    elif any(set(c) != {"id", "status", "conflito_possivel", "fecha_gate",
                        "evidencia"}
             or c["status"] != "nao_provado_73"
             or c["conflito_possivel"] is not True
             or c["fecha_gate"] is not False or c["evidencia"] is not None
             for c in cen):
        e.append("CENARIO_FECHA_OU_NEGA_CONFLITO")
    if not pwm9_estado_valido(comp["estado_atual"]):
        e.append("ESTADO_ATUAL_INVENTADO")
    inv = bundle["invariantes"]["invariantes"]
    if not _conjunto(inv, INV):
        e.append("INVARIANTES_CONJUNTO")
    elif any(set(i) != {"id", "status", "fecha_gate", "evidencia"}
             or i["status"] != "nao_provado_73" or i["fecha_gate"] is not False
             or i["evidencia"] is not None for i in inv):
        e.append("INVARIANTE_FECHA_OU_PROVA")
    fr = bundle["fronteiras"]
    if not _conjunto(fr["fronteiras"], FRONT):
        e.append("FRONTEIRAS_CONJUNTO")
    elif any(set(f) != {"id", "dono_73", "escrita_autorizada",
                        "leitura_provada_73"}
             or f["dono_73"] != "desconhecido"
             or f["escrita_autorizada"] is not False
             or f["leitura_provada_73"] is not False
             for f in fr["fronteiras"]):
        e.append("FRONTEIRA_AUTORIZA_OU_PROVA")
    if any(fr[k] is not None for k in ("periodo_ns", "duty_ns", "frequencia_hz")):
        e.append("PERIODO_DUTY_FREQ_INVENTADO")
    return e


def main(argv):
    try:
        bundle = pwm9_load_bundle()
        if argv[:1] == ["--fixture"] and len(argv) == 2:
            fx = json.loads((HERE / argv[1]).read_text(), object_pairs_hook=_no_dup)
            if set(fx) != {"esperado", "mutacao"}:
                raise ValueError("fixture schema")
            bundle = pwm9_apply_mutation(bundle, fx["mutacao"])
        elif argv:
            raise ValueError("uso: [--fixture fixtures/x.json]")
    except Exception as exc:  # fail-closed: erro nunca vira PASS
        print(f"FAIL erro={exc} authorizes=false prova_hw=0"); return 2
    erros = pwm9_check(bundle)
    if erros:
        print(f"FAIL {','.join(erros)} authorizes=false prova_hw=0"); return 1
    print("PASS_NO_GO_PWM9_SHARING_HW NAO-FLASHABLE authorizes=false prova_hw=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
