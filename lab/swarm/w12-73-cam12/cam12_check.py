#!/usr/bin/env python3
"""cam12 checker fail-closed: imgsensor chip-ID null, pipeline nunca alegado.

Offline, stdlib. rc0 = contrato consistente (NAO e evidencia de HW,
NAO autoriza probe/I2C/pipeline). rc2 = REJECT qualquer desvio.
"""
import json
import sys
from pathlib import Path

SENSOR = {
    "status": "disabled",
    "chip_id_reg_addr": None,
    "chip_id_value_expected": None,
    "chip_id_value_observed": None,
    "chip_id_width_bits": None,
    "chip_id_mask": None,
    "revision_reg_addr": None,
    "revision_value_observed": None,
    "identification_method": None,
    "identification_source": None,
    "identification_state": "nao_verificado",
    "i2c_read_performed": False,
    "probe_performed": False,
    "probe_result": None,
    "imgsensor_driver_bound": False,
    "pipeline_claimed": False,
}

EXPECTED = {
    "lane": "w12-73-cam12",
    "kernel": "7.3",
    "soc": "mt6899",
    "device": "rodin",
    "flashable": False,
    "hw_evidence": 0,
    "authorizes": False,
    "authorizes_imgsensor_probe": False,
    "authorizes_i2c_read": False,
    "authorizes_pipeline_claim": False,
    "camera_hardware_ready": False,
    "pipeline_ready": False,
    "pipeline_claimed": False,
    "chip_id_verified": False,
    "k05_proven": False,
    "sensors": {
        "wide_imx882": dict(SENSOR, i2c_addr="0x10", csi="CSI2", i2c_parent=None),
        "front_ov20b": dict(SENSOR, i2c_addr="0x10", csi="CSI0",
                            i2c_parent="i2c@11d10000"),
        "ultrawide_sc820cs": dict(SENSOR, i2c_addr="0x36", csi="CSI4",
                                  i2c_parent="i2c@11b70000"),
    },
    "blockers": {b: "open" for b in ("B1", "B2", "B3", "B4", "B5", "B6")},
    "rules": {
        "probe_now": False,
        "i2c_read_now": False,
        "infer_chip_id_from_model_name": False,
        "infer_chip_id_from_i2c_addr": False,
        "infer_chip_id_from_other_sensor": False,
        "infer_chip_id_typical_datasheet": False,
        "identification_implies_pipeline": False,
        "pipeline_claim_from_chip_id": False,
        "requires_human_review": True,
        "requires_deivison_explicit_ok": True,
        "other_bot_signature_substitutes_ok": False,
    },
    "forbidden_claims": [
        "chip_id_verified", "imgsensor_identified", "sensor_probed",
        "pipeline_ready", "pipeline_claimed", "camera_hardware_ready",
    ],
}


def strict_eq(a, b, path="$"):
    """Igualdade exata sensivel a tipo (bool != int, 'false' != False)."""
    if type(a) is not type(b):
        return f"{path}: tipo {type(a).__name__} != {type(b).__name__}"
    if isinstance(b, dict):
        if set(a) != set(b):
            return f"{path}: chaves {sorted(set(a) ^ set(b))}"
        for k in b:
            err = strict_eq(a[k], b[k], f"{path}.{k}")
            if err:
                return err
        return None
    if isinstance(b, list):
        if len(a) != len(b):
            return f"{path}: len {len(a)} != {len(b)}"
        for i, (x, y) in enumerate(zip(a, b)):
            err = strict_eq(x, y, f"{path}[{i}]")
            if err:
                return err
        return None
    if a != b:
        return f"{path}: {a!r} != {b!r}"
    return None


def check(data):
    if not isinstance(data, dict) or not data:
        return "contrato vazio/nao-objeto"
    return strict_eq(data, EXPECTED)


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(__file__).with_name(
        "cam12_chipid.json")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:  # fail-closed
        print(f"REJECT leitura/parse: {exc}")
        return 2
    err = check(data)
    if err:
        print(f"REJECT {err}")
        return 2
    print("CHIPID_NULL_PIPELINE_NUNCA_ALEGADO_B1_B6_ABERTOS")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
