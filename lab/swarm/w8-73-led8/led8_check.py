#!/usr/bin/env python3
"""Checker fail-closed w8-73-led8 (offline, stdlib, multi-doc).

Eixo: semantica da escala de brilho (razao, monotonicidade, clamp,
zero=off, requested vs actual, fronteiras) — distinto da fundacao
w1-73-led (controller/canais/limites). PASS = docs coerentes e ainda
NO_GO/NAO-FLASHABLE; nunca autoriza load/flash/escrita LED/sysfs.
Uso: led8_check.py [--fixture fixtures/x.json] (rc 0 PASS,1 FAIL,2 erro)
"""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from led8_escala_modelo import led8_pontos_validos, led8_razao

HERE = Path(__file__).resolve().parent
FILES = {"escala": "led8_escala.json", "invariantes": "led8_invariantes.json",
         "fronteiras": "led8_fronteiras.json"}
BASE = {"lane", "kernel", "rotulo", "veredito", "authorizes_load",
        "authorizes_flash", "authorizes_led_write",
        "authorizes_sysfs_write", "flashable", "prova_hw"}
KEYS = {"escala": BASE | {"referencia_66", "modelo"},
        "invariantes": BASE | {"invariantes"},
        "fronteiras": BASE | {"fronteiras", "max_brightness_73",
                              "brightness_atual_73", "actual_brightness_73"}}
INV = {"zero_e_off", "monotonicidade", "clamp_saturacao", "sem_overflow",
       "arredondamento_explicito", "requested_vs_actual",
       "multicolor_intensidade_separada", "flash_vs_torch_separados",
       "backlight_fronteira_disp", "gamma_ou_curva_provada",
       "pwm_vs_isink_resolucao", "sysfs_permissao_e_escrita",
       "suspend_restaura_brilho", "thermal_derating_interage"}
FRONT = {"led_class", "multicolor", "flash_torch", "backlight_disp",
         "userspace_brightness", "kernel_trigger"}


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"chave duplicada: {k}")
        d[k] = v
    return d


def led8_load_bundle():
    return {k: json.loads((HERE / v).read_text(), object_pairs_hook=_no_dup)
            for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def led8_apply_mutation(bundle, mut):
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


def led8_check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict) or set(doc) != KEYS[nome]:
            e.append(f"SCHEMA_{nome}"); continue
        if doc["lane"] != "w8-73-led8" or doc["kernel"] != "7.3":
            e.append(f"LANE_KERNEL_{nome}")
        if doc["rotulo"] != "NAO-FLASHABLE":
            e.append(f"ROTULO_{nome}")
        if doc["veredito"] != "NO_GO_LED8_BRIGHTNESS_HW":
            e.append(f"VEREDITO_{nome}")
        for k in ("authorizes_load", "authorizes_flash", "authorizes_led_write",
                  "authorizes_sysfs_write", "flashable"):
            if doc[k] is not False:
                e.append(f"AUTORIZA_{k}_{nome}")
        if isinstance(doc["prova_hw"], bool) or doc["prova_hw"] != 0 \
                or not isinstance(doc["prova_hw"], int):
            e.append(f"PROVA_HW_{nome}")
    if e:
        return e
    ref, mod = bundle["escala"]["referencia_66"], bundle["escala"]["modelo"]
    if set(ref) != {"numerador", "denominador", "razao", "pct", "contexto",
                    "prova_73", "max_brightness_73", "canal_73"}:
        e.append("SCHEMA_REFERENCIA")
    else:
        try:
            razao = led8_razao(ref["numerador"], ref["denominador"])
            if abs(ref["razao"] - round(razao, 6)) > 1e-9 or \
               abs(ref["pct"] - round(razao * 100, 4)) > 1e-9:
                e.append("RAZAO_DIVERGE")
        except (TypeError, ValueError):
            e.append("RAZAO_INVALIDA")
        if (ref["numerador"], ref["denominador"]) != (6000, 16383):
            e.append("REFERENCIA_66_ALTERADA")
        if ref["contexto"] != "observado_6_6" or ref["prova_73"] is not False:
            e.append("REFERENCIA_VIRA_PROVA73")
        if ref["max_brightness_73"] is not None or ref["canal_73"] != "desconhecido":
            e.append("MAX_OU_CANAL_IMPORTADO_73")
    if set(mod) != {"tipo", "hipotetico", "provado_73", "curva_real",
                    "gamma", "arredondamento", "pontos"}:
        e.append("SCHEMA_MODELO")
    else:
        if mod["tipo"] != "linear_hipotetico" or mod["hipotetico"] is not True \
                or mod["provado_73"] is not False:
            e.append("MODELO_COMO_PROVA")
        if mod["curva_real"] != "desconhecida" or mod["gamma"] is not None \
                or mod["arredondamento"] != "desconhecido":
            e.append("CURVA_OU_GAMMA_INVENTADO")
        if not led8_pontos_validos(mod["pontos"]):
            e.append("PONTOS_INVALIDOS")
    inv = bundle["invariantes"]["invariantes"]
    if not isinstance(inv, list) or {i.get("id") for i in inv if isinstance(i, dict)} != INV \
            or len(inv) != len(INV):
        e.append("INVARIANTES_CONJUNTO")
    elif any(set(i) != {"id", "status", "fecha_gate", "evidencia"}
             or i["status"] != "nao_provado_73" or i["fecha_gate"] is not False
             or i["evidencia"] is not None for i in inv):
        e.append("INVARIANTE_FECHA_OU_PROVA")
    fr = bundle["fronteiras"]
    lst = fr["fronteiras"]
    if not isinstance(lst, list) or {f.get("id") for f in lst if isinstance(f, dict)} != FRONT \
            or len(lst) != len(FRONT):
        e.append("FRONTEIRAS_CONJUNTO")
    elif any(set(f) != {"id", "dono_73", "escrita_autorizada", "leitura_provada_73"}
             or f["dono_73"] != "desconhecido" or f["escrita_autorizada"] is not False
             or f["leitura_provada_73"] is not False for f in lst):
        e.append("FRONTEIRA_AUTORIZA_OU_PROVA")
    if any(fr[k] is not None for k in
           ("max_brightness_73", "brightness_atual_73", "actual_brightness_73")):
        e.append("BRIGHTNESS_73_INVENTADO")
    return e


def main(argv):
    try:
        bundle = led8_load_bundle()
        if argv[:1] == ["--fixture"] and len(argv) == 2:
            fx = json.loads((HERE / argv[1]).read_text(), object_pairs_hook=_no_dup)
            if set(fx) != {"esperado", "mutacao"}:
                raise ValueError("fixture schema")
            bundle = led8_apply_mutation(bundle, fx["mutacao"])
        elif argv:
            raise ValueError("uso: [--fixture fixtures/x.json]")
    except Exception as exc:  # fail-closed: erro nunca vira PASS
        print(f"FAIL erro={exc} authorizes=false prova_hw=0"); return 2
    erros = led8_check(bundle)
    if erros:
        print(f"FAIL {','.join(erros)} authorizes=false prova_hw=0"); return 1
    print("PASS_NO_GO_LED8_BRIGHTNESS_HW NAO-FLASHABLE authorizes=false prova_hw=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
