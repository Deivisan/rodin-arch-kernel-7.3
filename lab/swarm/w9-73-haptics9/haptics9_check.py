#!/usr/bin/env python3
"""Checker fail-closed w9-73-haptics9 (offline, stdlib, multi-doc).

Eixo NOVO (sem docs haptic/vibrat anteriores no swarm 7.3): input
force-feedback x LED-class vibrator, chip null honesto, limites de
amplitude/duracao apenas como quarentena de politica. PASS = docs
coerentes e ainda NO_GO/NAO-FLASHABLE; nunca autoriza load/flash/
escrita vibrator/sysfs/evdev nem atuacao no aparelho.
Uso: haptics9_check.py [--fixture fixtures/x.json] (rc 0/1/2)
"""
import copy, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from haptics9_modelo import haptics9_exemplos_validos

HERE = Path(__file__).resolve().parent
FILES = {"contrato": "haptics9_contrato.json",
         "invariantes": "haptics9_invariantes.json",
         "fronteiras": "haptics9_fronteiras.json"}
BASE = {"lane", "kernel", "rotulo", "veredito", "authorizes_load",
        "authorizes_flash", "authorizes_vibrator_write",
        "authorizes_sysfs_write", "authorizes_evdev_write",
        "flashable", "prova_hw"}
KEYS = {"contrato": BASE | {"chip", "interfaces", "limites_quarentena",
                            "efeito_modelo"},
        "invariantes": BASE | {"invariantes"},
        "fronteiras": BASE | {"fronteiras", "chip_73",
                              "amplitude_max_hw_73", "duracao_max_hw_73"}}
AUTH = ("authorizes_load", "authorizes_flash", "authorizes_vibrator_write",
        "authorizes_sysfs_write", "authorizes_evdev_write", "flashable")
INV = {"zero_e_off", "amplitude_clamp_quarentena", "duracao_teto_quarentena",
       "sem_repeticao_infinita", "ff_upload_vs_playback_separados",
       "led_vibrator_activate_duration_separados",
       "chip_identificado_antes_escrita", "atuador_erm_vs_lra",
       "frequencia_ressonancia_lra", "corrente_e_thermal_derating",
       "suspend_cancela_efeito", "requested_vs_actual",
       "permissao_evdev_sysfs", "waveform_ram_vs_rtp"}
FRONT = {"input_ff_evdev", "led_class_vibrator", "pmic_vibra",
         "i2c_haptic_driver", "audio_haptics_sincronia",
         "userspace_hal_vibrator"}
LIMITES = {"natureza": "quarentena_politica_nao_datasheet",
           "amplitude_normalizada_max": 0.5, "duracao_ms_max": 200,
           "duracao_ms_min": 1, "repeticoes_max": 1, "duty_cycle_max": 0.25,
           "provado_73": False, "fonte": "politica_offline_lane"}


def _no_dup(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError(f"chave duplicada: {k}")
        d[k] = v
    return d


def haptics9_load_bundle():
    return {k: json.loads((HERE / v).read_text(), object_pairs_hook=_no_dup)
            for k, v in FILES.items()}


def _get(o, parts):
    for p in parts:
        o = o[int(p)] if isinstance(o, list) else o[p]
    return o


def haptics9_apply_mutation(bundle, mut):
    if not isinstance(mut, dict) \
            or set(mut) - {"op", "caminho", "valor", "campo"} \
            or not isinstance(mut.get("caminho"), str) or not mut["caminho"]:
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


def haptics9_check(bundle):
    e = []
    if not isinstance(bundle, dict) or set(bundle) != set(FILES):
        return ["BUNDLE_INCOMPLETO"]
    for nome, doc in bundle.items():
        if not isinstance(doc, dict) or set(doc) != KEYS[nome]:
            e.append(f"SCHEMA_{nome}")
            continue
        if doc["lane"] != "w9-73-haptics9" or doc["kernel"] != "7.3":
            e.append(f"LANE_KERNEL_{nome}")
        if doc["rotulo"] != "NAO-FLASHABLE":
            e.append(f"ROTULO_{nome}")
        if doc["veredito"] != "NO_GO_HAPTICS9_VIBRATOR_HW":
            e.append(f"VEREDITO_{nome}")
        for k in AUTH:
            if doc[k] is not False:
                e.append(f"AUTORIZA_{k}_{nome}")
        if isinstance(doc["prova_hw"], bool) \
                or not isinstance(doc["prova_hw"], int) or doc["prova_hw"] != 0:
            e.append(f"PROVA_HW_{nome}")
    if e:
        return e
    c = bundle["contrato"]
    chip = c["chip"]
    if not isinstance(chip, dict) or set(chip) != {
            "nome", "vendor", "barramento", "endereco", "atuador", "status"} \
            or any(chip[k] is not None for k in
                   ("nome", "vendor", "barramento", "endereco", "atuador")) \
            or chip["status"] != "desconhecido_null_honesto":
        e.append("CHIP_NAO_NULL_HONESTO")
    ifs = c["interfaces"]
    if not isinstance(ifs, list) or len(ifs) != 2 \
            or {i.get("id") for i in ifs if isinstance(i, dict)} != {
                "input_force_feedback", "led_class_vibrator"} \
            or any(set(i) != {"id", "presente_73", "escrita_autorizada",
                              "leitura_provada_73"}
                   or i["presente_73"] is not None
                   or i["escrita_autorizada"] is not False
                   or i["leitura_provada_73"] is not False for i in ifs):
        e.append("INTERFACES_PROVA_OU_ESCRITA")
    if c["limites_quarentena"] != LIMITES:
        e.append("LIMITES_QUARENTENA_ALTERADOS")
    mod = c["efeito_modelo"]
    if not isinstance(mod, dict) or set(mod) != {"tipo", "provado_73", "exemplos"} \
            or mod["tipo"] != "hipotetico" or mod["provado_73"] is not False \
            or not haptics9_exemplos_validos(mod["exemplos"]):
        e.append("MODELO_EFEITO_INVALIDO")
    inv = bundle["invariantes"]["invariantes"]
    if not isinstance(inv, list) or len(inv) != len(INV) \
            or {i.get("id") for i in inv if isinstance(i, dict)} != INV:
        e.append("INVARIANTES_CONJUNTO")
    elif any(set(i) != {"id", "status", "fecha_gate", "evidencia"}
             or i["status"] != "nao_provado_73" or i["fecha_gate"] is not False
             or i["evidencia"] is not None for i in inv):
        e.append("INVARIANTE_FECHA_OU_PROVA")
    fr = bundle["fronteiras"]
    lst = fr["fronteiras"]
    if not isinstance(lst, list) or len(lst) != len(FRONT) \
            or {f.get("id") for f in lst if isinstance(f, dict)} != FRONT:
        e.append("FRONTEIRAS_CONJUNTO")
    elif any(set(f) != {"id", "dono_73", "escrita_autorizada",
                        "leitura_provada_73"}
             or f["dono_73"] != "desconhecido"
             or f["escrita_autorizada"] is not False
             or f["leitura_provada_73"] is not False for f in lst):
        e.append("FRONTEIRA_AUTORIZA_OU_PROVA")
    if any(fr[k] is not None for k in
           ("chip_73", "amplitude_max_hw_73", "duracao_max_hw_73")):
        e.append("HW_73_INVENTADO")
    return e


def main(argv):
    try:
        bundle = haptics9_load_bundle()
        if argv[:1] == ["--fixture"] and len(argv) == 2:
            fx = json.loads((HERE / argv[1]).read_text(),
                            object_pairs_hook=_no_dup)
            if set(fx) != {"esperado", "mutacao"} or fx["esperado"] != "FAIL":
                raise ValueError("fixture schema")
            bundle = haptics9_apply_mutation(bundle, fx["mutacao"])
        elif argv:
            raise ValueError("uso: [--fixture fixtures/x.json]")
    except Exception as exc:  # fail-closed: erro nunca vira PASS
        print(f"FAIL erro={exc} authorizes=false prova_hw=0")
        return 2
    erros = haptics9_check(bundle)
    if erros:
        print(f"FAIL {','.join(erros)} authorizes=false prova_hw=0")
        return 1
    print("PASS_NO_GO_HAPTICS9_VIBRATOR_HW NAO-FLASHABLE "
          "authorizes=false prova_hw=0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
