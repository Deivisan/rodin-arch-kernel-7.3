"""sens6 model: sensor x config-knob matrix (7.3 rodin, NAO-FLASHABLE).

New axis vs earlier sens lanes: pose/mount (sens3-5,9), SCP lifecycle
and timestamp (sens7-8), unit/channel/operation null propagation
(sens10-11) and calibration persistence (w1 sens) are NOT repeated.
Here: full-scale/ODR/FIFO/watermark/interrupt/wakeup/power/self-test
configuration per sensor. Every knob is unconfigured and unproven:
candidate tiers are abstract labels, never register encodings.
"""
import copy

SENSORS = [
    ("accel", "LSM6DSVQ", "hf-accel"),
    ("gyro", "LSM6DSVQ", "hf-gyro"),
    ("mag", "QMC6308", "hf-mag"),
    ("als", "TSL2522", "hf-als"),
    ("proximity", None, "hf-proximity"),
    ("timestamp", "SCP", "scp-timestamp"),
]

# knob -> (abstract candidates, trap, proof_required)
KNOBS = [
    ("full_scale_range", ["tier_low", "tier_mid", "tier_high", "tier_max"],
     "tier_label_is_not_register_encoding_and_datasheet_range_is_not_configured_range",
     "register_readback_plus_known_stimulus_hw"),
    ("odr", ["tier_low", "tier_mid", "tier_high", "tier_max"],
     "requested_odr_is_not_delivered_rate_and_batch_can_decimate",
     "measured_sample_interval_hw"),
    ("fifo_mode", ["bypass", "fifo", "continuous", "stream_to_fifo"],
     "fifo_on_chip_is_not_fifo_enabled_via_sensorhub",
     "fifo_fill_drain_observed_hw"),
    ("fifo_watermark", ["tier_low", "tier_mid", "tier_high"],
     "watermark_level_is_not_interrupt_delivery_proof",
     "watermark_interrupt_observed_hw"),
    ("interrupt_route", ["data_ready", "watermark", "wake_event", "none_candidate"],
     "pin_named_in_dt_is_not_routed_or_unmasked_interrupt",
     "interrupt_line_observed_hw"),
    ("wakeup_source", ["wake_on_motion", "significant_motion", "tilt", "none_candidate"],
     "wake_event_candidate_is_not_ap_wakeup_from_suspend_proof",
     "suspend_wake_observed_hw"),
    ("power_mode", ["off", "low_power", "normal", "high_performance"],
     "low_power_label_is_not_suspend_behaviour_or_current_proof",
     "current_and_resume_measured_hw"),
    ("self_test", ["not_run", "positive_stimulus", "negative_stimulus"],
     "self_test_candidate_is_not_pass_and_must_not_be_run_offline",
     "self_test_result_hw_with_ok_deivison"),
]

APPLICABLE = {
    "accel": {k for k, _, _, _ in KNOBS},
    "gyro": {k for k, _, _, _ in KNOBS} - {"wakeup_source"},
    "mag": {k for k, _, _, _ in KNOBS} - {"wakeup_source"},
    "als": {"full_scale_range", "odr", "interrupt_route", "power_mode"},
    "proximity": {"full_scale_range", "odr", "interrupt_route",
                  "wakeup_source", "power_mode"},
    "timestamp": set(),
}

GATES = [
    "accel_range_odr_readback_hw", "gyro_range_odr_readback_hw",
    "mag_range_odr_readback_hw", "als_gain_integration_hw",
    "proximity_chip_range_hw", "fifo_watermark_interrupt_hw",
    "wakeup_from_suspend_hw", "power_current_resume_hw",
    "self_test_hw", "ok_explicito_deivison",
]
REQUIREMENTS = [
    "config_readback_por_sensor_hw", "odr_entregue_medido_hw",
    "fifo_interrupt_observados_hw", "wakeup_power_observados_hw",
    "sem_heranca_config_entre_sensores",
]


def build_contract():
    cells = []
    for sensor, chip, iio_dev in SENSORS:
        for knob, candidates, trap, proof in KNOBS:
            applicable = knob in APPLICABLE[sensor]
            cells.append({
                "sensor": sensor, "chip": chip, "iio_dev": iio_dev,
                "knob": knob,
                "applicability": "applicable" if applicable else "non_applicable",
                "candidates": list(candidates) if applicable else [],
                "selected": None, "register_address": None,
                "register_value": None, "configured": None,
                "delivered": None, "enabled": False, "proof": False,
                "authorizes": False, "trap": trap,
                "proof_required": proof if applicable else None,
            })
    applicable = sum(1 for c in cells if c["applicability"] == "applicable")
    return {
        "schema": "sens6-config-matrix-v1",
        "lane": "w6-73-sens6", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "flashable": False, "hw_evidence": 0,
        "authorizes": False, "status": "disabled", "selected": None,
        "sensorhub": {"owner": None, "transport": None, "loaded": None,
                      "proof": False, "authorizes": False},
        "enable": {"enabled": False, "flip": False,
                   "sensorhub_load": False, "okay": False},
        "actions": {"load_firmware": False, "write_register": False,
                    "run_self_test": False, "dl0": False,
                    "write_rodin": False},
        "chips": {s: chip for s, chip, _ in SENSORS},
        "cells": cells,
        "summary": {"sensors": len(SENSORS), "knobs": len(KNOBS),
                    "cells": len(cells), "applicable": applicable,
                    "non_applicable": len(cells) - applicable},
        "gates": [{"id": g, "status": "pending", "evidence_ref": None,
                   "authorizes": False} for g in GATES],
        "requirements": [{"id": r, "status": "pending",
                          "evidence_ref": None, "authorizes": False}
                         for r in REQUIREMENTS],
    }


def fresh_contract():
    return copy.deepcopy(build_contract())
