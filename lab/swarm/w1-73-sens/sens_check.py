"""w1-73-sens: calibracao/bias x evento de ciclo x armazenamento (7.3).

NAO-FLASHABLE, HW=0, fail-closed, authorizes=false. Nenhum valor de
calibracao, persistencia ou sobrevivencia e afirmado: tudo null/false
ate prova HW. Zero nao e valor neutro provado; arquivo existir nao
prova que o SCP o le; sobreviver a suspend nao prova reboot.
"""
import copy
import json
import pathlib
import sys

# sensor -> tipo de calibracao candidata (None = nao calibravel)
SENSORS = {
    "accel": "offset_xyz",
    "gyro": "bias_xyz",
    "mag": "hard_iron_xyz",
    "als": "gain_offset",
    "proximity": "threshold_hysteresis",
    "timestamp": None,
}
EVENTS = ["probe", "suspend", "resume", "scp_restart",
          "reboot", "ota_update", "factory_reset", "sensor_replace"]
STORES = ["none", "scp_ram", "iio_offset_attr",
          "vendor_nvram", "persist_partition", "userspace_file"]
# armadilhas por evento: inferencia proibida
EVENT_TRAP = {
    "probe": "probe_ok_nao_prova_calibracao_carregada",
    "suspend": "ram_viva_no_suspend_nao_prova_persistencia",
    "resume": "resume_ok_nao_prova_bias_restaurado",
    "scp_restart": "scp_restart_nao_equivale_reboot_nem_suspend",
    "reboot": "arquivo_presente_nao_prova_leitura_no_boot",
    "ota_update": "ota_preservar_particao_nao_prova_formato_compativel",
    "factory_reset": "factory_reset_nao_prova_apagar_nvram_vendor",
    "sensor_replace": "calibracao_do_chip_antigo_nao_transfere_ao_novo",
}
STORE_TRAP = {
    "none": "sem_store_bias_volatil_desconhecido",
    "scp_ram": "ram_scp_perde_ou_nao_por_evento_desconhecido",
    "iio_offset_attr": "attr_iio_existe_nao_prova_escrita_nem_leitura_scp",
    "vendor_nvram": "nvram_vendor_formato_e_dono_desconhecidos",
    "persist_partition": "persist_existe_nao_prova_sensorhub_le",
    "userspace_file": "arquivo_userspace_nao_prova_aplicacao_no_scp",
}
GATES = ["pose_hw", "unit_accel", "unit_gyro", "unit_mag",
         "als_cover_uncover", "proximity_chip", "calib_store_dono",
         "calib_formato_versao", "sobrevive_suspend_hw",
         "sobrevive_reboot_hw", "scp_restart_hw", "ok_deivison"]
REQUIREMENTS = ["valor_so_com_prova_hw", "zero_nao_e_neutro",
                "sem_heranca_entre_sensores", "sem_transferencia_chip",
                "persistencia_por_evento_provada_separado"]


def _cell(sensor, event, store):
    calib = SENSORS[sensor]
    applicable = calib is not None
    return {
        "sensor": sensor, "event": event, "store": store,
        "calibration_kind": calib,
        "role": "applicable" if applicable else "non_applicable",
        "event_trap": EVENT_TRAP[event], "store_trap": STORE_TRAP[store],
        "value": None, "selected_store": None, "survives": None,
        "applied": None, "zero_is_neutral": False,
        "file_exists_proves_read": False,
        "survival_infers_other_event": False,
        "transfers_to_new_chip": False,
        "proof": False, "authorizes": False,
    }


def build_contract():
    matrix = [_cell(s, e, st) for s in SENSORS for e in EVENTS
              for st in STORES]
    app = sum(c["role"] == "applicable" for c in matrix)
    return {
        "lane": "w1-73-sens", "kernel": "7.3", "flashable": False,
        "hw": 0, "selected": None, "unit": None, "authorizes": False,
        "enable": {"sensorhub_load": False, "calib_write": False,
                   "nvram_write": False, "persist_write": False},
        "actions": {"flash": False, "reboot": False, "ufs_write": False,
                    "dl0_playback": False, "merge": False},
        "matrix": matrix,
        "summary": {"sensors": len(SENSORS), "events": len(EVENTS),
                    "stores": len(STORES), "cells": len(matrix),
                    "applicable_cells": app,
                    "non_applicable_cells": len(matrix) - app,
                    "value": None, "selected_store": None,
                    "survives": None, "proof": False,
                    "authorizes": False},
        "gates": [{"id": g, "state": "pending", "evidence_ref": None}
                  for g in GATES],
        "requirements": [{"id": r, "state": "pending",
                          "evidence_ref": None} for r in REQUIREMENTS],
    }


def _strict_eq(a, b, path, errs):
    """Igualdade estrita: bool != int, 'false' != False, 0 != None."""
    if type(a) is not type(b):
        errs.append(f"{path}: tipo {type(a).__name__}!={type(b).__name__}")
        return
    if isinstance(b, dict):
        if set(a) != set(b):
            errs.append(f"{path}: chaves {sorted(set(a) ^ set(b))}")
            return
        for k in b:
            _strict_eq(a[k], b[k], f"{path}.{k}", errs)
    elif isinstance(b, list):
        if len(a) != len(b):
            errs.append(f"{path}: len {len(a)}!={len(b)}")
            return
        for i, (x, y) in enumerate(zip(a, b)):
            _strict_eq(x, y, f"{path}.{i}", errs)
    elif a != b:
        errs.append(f"{path}: {a!r}!={b!r}")


def validate(contract):
    """Fail-closed: qualquer desvio do recomputado rejeita."""
    if not isinstance(contract, dict) or not contract:
        return ["contrato vazio ou nao-dict"]
    errs = []
    _strict_eq(contract, build_contract(), "contract", errs)
    return errs


def apply_patch(contract, patch):
    out = copy.deepcopy(contract)
    for dotted, value in patch.items():
        parts = dotted.split(".")
        node = out
        for p in parts[:-1]:
            node = node[int(p)] if isinstance(node, list) else node[p]
        last = parts[-1]
        if isinstance(node, list):
            node[int(last)] = value
        else:
            node[last] = value
    return out


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    here = pathlib.Path(__file__).resolve().parent
    path = pathlib.Path(argv[0]) if argv else here / "contract.json"
    try:
        contract = json.loads(path.read_text())
    except Exception as exc:  # fail-closed em leitura/parse
        print(f"FAIL leitura: {exc}")
        return 1
    errs = validate(contract)
    if errs:
        print("FAIL " + "; ".join(errs[:20]))
        return 1
    s = contract["summary"]
    print(f"PASS w1-73-sens {s['cells']} celulas "
          f"({s['applicable_cells']} applicable + "
          f"{s['non_applicable_cells']} non_applicable) "
          f"value=null selected_store=null survives=null "
          f"authorizes=false NAO-FLASHABLE")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
