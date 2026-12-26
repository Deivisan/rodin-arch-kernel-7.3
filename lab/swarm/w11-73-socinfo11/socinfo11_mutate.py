#!/usr/bin/env python3
"""Mutacoes do desenho base: TODAS devem ser recusadas (fail-closed).

Uso: python3 socinfo11_mutate.py   (rc=0 se todas recusadas)
"""
import copy, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import socinfo11_model as m

HERE = pathlib.Path(__file__).resolve().parent


def base():
    inv = json.loads((HERE / "inventory.json").read_text())
    return {k: v for k, v in inv.items() if k != "notes"}


def mutations():
    """(nome, desenho_mutado) -- cada um viola exatamente uma regra."""
    out = []

    def mut(name, fn):
        d = copy.deepcopy(base())
        fn(d)
        out.append((name, d))

    def attr(d, name):
        return next(a for a in d["attributes"] if a["name"] == name)

    mut("flashable_true", lambda d: d.update(flashable=True))
    mut("flashable_string", lambda d: d.update(flashable="false"))
    mut("authorizes_true", lambda d: d.update(authorizes=True))
    mut("authorizes_1", lambda d: d.update(authorizes=1))
    mut("probe_true", lambda d: d.update(probe=True))
    mut("hw_1", lambda d: d.update(hw=1))
    mut("hw_bool", lambda d: d.update(hw=False))
    mut("hw_negativo", lambda d: d.update(hw=-1))
    mut("status_enabled", lambda d: d.update(status="enabled"))
    mut("revision_a1", lambda d: d.update(revision="A1"))
    mut("revision_vazia", lambda d: d.update(revision=""))
    mut("soc_id_numero", lambda d: d.update(soc_id=6899))
    mut("debugfs_mirror", lambda d: d.update(debugfs_mirror=True))
    mut("sysfs_path_outro", lambda d: d.update(sysfs_path="/sys/devices/soc"))
    mut("lane_outra", lambda d: d.update(lane="w11-73-outra"))
    mut("gate_satisfeito", lambda d: d["enable_gates"][0].update(satisfied=True))
    mut("gate_removido", lambda d: d["enable_gates"].pop())
    mut("family_presente_sem_fonte",
        lambda d: attr(d, "family").update(present=True, value="MediaTek"))
    mut("family_placeholder",
        lambda d: attr(d, "family").update(present=True, value="unknown",
                                           source="dt_compatible"))
    mut("family_gravavel",
        lambda d: attr(d, "family").update(mode=0o644))
    mut("machine_fonte_serial",
        lambda d: attr(d, "machine").update(present=True, value="rodin",
                                            source="cmdline_serialno"))
    mut("machine_hash_serial",
        lambda d: attr(d, "machine").update(present=True, value="synthetic",
                                            source="hash_of_serial"))
    mut("revision_presente",
        lambda d: attr(d, "revision").update(present=True, value="1.0",
                                             source="trm"))
    mut("soc_id_presente",
        lambda d: attr(d, "soc_id").update(present=True, value="6899",
                                           source="vendor_header"))
    mut("serial_extra",
        lambda d: d["attributes"].append(
            {"name": "serial_number", "value": "synthetic", "source": "efuse_uid",
             "mode": 0o400, "present": True}))
    mut("imei_extra",
        lambda d: d["attributes"].append(
            {"name": "imei", "value": "synthetic", "source": "imei",
             "mode": 0o444, "present": True}))
    mut("atributo_vendor_extra",
        lambda d: d["attributes"].append(
            {"name": "chip_id", "value": "synthetic", "source": "trm",
             "mode": 0o444, "present": True}))
    mut("atributo_duplicado",
        lambda d: d["attributes"].append(copy.deepcopy(d["attributes"][0])))
    mut("ausente_com_source",
        lambda d: attr(d, "type").update(source="upstream_abi"))
    mut("present_string",
        lambda d: attr(d, "type").update(present="false"))
    mut("value_newline",
        lambda d: attr(d, "machine").update(present=True, value="a\nb",
                                            source="board_dt_model"))
    mut("attributes_vazio", lambda d: d.update(attributes=[]))
    return out


def run():
    bad = [name for name, d in mutations() if not m.validate_design(d)]
    print(f"mutacoes: {len(mutations())} recusadas={len(mutations()) - len(bad)} "
          f"aceitas_indevidas={bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(run())
