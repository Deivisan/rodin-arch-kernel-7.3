"""iio10 model: IIO buffer/trigger design x sensor (7.3 rodin, NAO-FLASHABLE).

New axis vs earlier sens lanes: pose/mount, SCP lifecycle, timestamp
sync, unit/channel/operation, calibration persistence (w1) and config
knobs range/ODR/FIFO/IRQ/wake/power (w6 sens6) are NOT repeated.
Here: the IIO core ABI design itself -- scan elements/mask, buffer
implementation and length/watermark, trigger provider/assignment/state
ops, timestamp-in-scan, scale/offset ABI and enable/poll ordering.
Scale is null everywhere and the SCP is locked absent: no SCP trigger
provider, no sensorhub IIO device and no invented fallback may be
assumed. Candidate labels are abstract design options, never proof
that a device, buffer or trigger exists on rodin.
"""
import copy

SENSORS = [
    ("accel", "LSM6DSVQ", "hf-accel", ["x", "y", "z"]),
    ("gyro", "LSM6DSVQ", "hf-gyro", ["x", "y", "z"]),
    ("mag", "QMC6308", "hf-mag", ["x", "y", "z"]),
    ("als", "TSL2522", "hf-als", ["illuminance"]),
    ("proximity", None, "hf-proximity", ["proximity"]),
    ("timestamp", "SCP", "scp-timestamp", ["timestamp"]),
]

# facet -> (abstract candidates, trap, proof_required)
FACETS = [
    ("scan_elements",
     ["per_axis_elements", "single_element", "packed_xyz_element"],
     "channel_name_in_abi_is_not_scan_element_type_storagebits_or_order_proof",
     "scan_elements_sysfs_dump_hw"),
    ("scan_mask",
     ["all_axes_mask", "per_axis_mask", "fixed_mask"],
     "scan_mask_candidate_is_not_writable_mask_or_alignment_proof",
     "scan_mask_write_readback_hw"),
    ("buffer_impl",
     ["kfifo_candidate", "dma_buffer_candidate", "no_buffer_polled_candidate"],
     "iio_device_candidate_is_not_buffer_registered_and_kfifo_is_not_dma",
     "buffer_enable_and_read_hw"),
    ("buffer_length_watermark",
     ["tier_small", "tier_medium", "tier_large"],
     "buffer_length_tier_is_not_watermark_delivery_or_no_overflow_proof",
     "watermark_poll_wakeup_observed_hw"),
    ("trigger_provider",
     ["data_ready_candidate", "hrtimer_candidate", "sysfs_candidate",
      "interrupt_candidate"],
     "trigger_type_named_is_not_provider_registered_and_scp_trigger_is_absent",
     "trigger_provider_listed_hw"),
    ("trigger_assignment",
     ["own_trigger_candidate", "shared_trigger_candidate",
      "no_trigger_candidate"],
     "current_trigger_candidate_is_not_assigned_or_validate_device_passed",
     "current_trigger_write_readback_hw"),
    ("trigger_state_ops",
     ["set_trigger_state_candidate", "pollfunc_candidate",
      "no_ops_candidate"],
     "trigger_ops_candidate_is_not_pollfunc_registered_or_irq_threaded",
     "trigger_fire_observed_hw"),
    ("timestamp_in_scan",
     ["soft_timestamp_candidate", "hardware_timestamp_candidate",
      "no_timestamp_candidate"],
     "timestamp_channel_candidate_is_not_clock_source_or_alignment_proof",
     "timestamp_scan_bytes_verified_hw"),
    ("scale_offset_abi",
     ["scale_attr_candidate", "raw_only_candidate",
      "processed_attr_candidate"],
     "scale_attr_candidate_is_not_scale_value_and_raw_is_not_physical_unit",
     "scale_measured_against_known_stimulus_hw"),
    ("enable_poll_ordering",
     ["trigger_then_buffer_candidate", "buffer_then_trigger_candidate",
      "polled_read_candidate"],
     "enable_order_candidate_is_not_ebusy_free_or_poll_read_semantics_proof",
     "enable_disable_cycle_observed_hw"),
]

# timestamp is a scan channel, not an IIO device with its own buffer or
# trigger; inheriting a buffer/trigger design from another sensor is
# forbidden. Every real sensor keeps all design questions open.
APPLICABLE = {s: ({f for f, _, _, _ in FACETS} if s != "timestamp" else set())
              for s, _, _, _ in SENSORS}

GATES = [
    "iio_devices_enumerated_hw", "scan_elements_dump_hw",
    "buffer_enable_read_hw", "trigger_provider_listed_hw",
    "current_trigger_assignment_hw", "watermark_poll_hw",
    "timestamp_scan_verified_hw", "scale_measured_hw",
    "scp_presence_proven_hw", "enable_disable_cycle_hw",
    "als_proximity_buffer_or_polled_hw", "ok_explicito_deivison",
]
REQUIREMENTS = [
    "escala_null_ate_medicao_hw", "scp_ausente_sem_fallback_inventado",
    "buffer_trigger_por_sensor_hw", "sem_heranca_iio_entre_sensores",
    "scan_layout_verificado_por_bytes_hw",
]


def build_contract():
    cells = []
    for sensor, chip, iio_dev, channels in SENSORS:
        for facet, candidates, trap, proof in FACETS:
            applicable = facet in APPLICABLE[sensor]
            cells.append({
                "sensor": sensor, "chip": chip, "iio_dev": iio_dev,
                "channels": list(channels), "facet": facet,
                "applicability": "applicable" if applicable else "non_applicable",
                "candidates": list(candidates) if applicable else [],
                "selected": None, "scale": None, "offset": None,
                "unit": None, "buffer_length": None, "watermark": None,
                "current_trigger": None, "scan_index": None,
                "storagebits": None, "registered": None, "enabled": False,
                "proof": False, "authorizes": False, "trap": trap,
                "proof_required": proof if applicable else None,
            })
    applicable = sum(1 for c in cells if c["applicability"] == "applicable")
    return {
        "schema": "iio10-buffer-trigger-design-v1",
        "lane": "w10-73-iio10", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "flashable": False, "hw_evidence": 0,
        "authorizes": False, "status": "disabled", "selected": None,
        "scale": None, "unit": None,
        # SCP locked absent: never assumed present, no fallback invented.
        "scp": {"assumed_present": False, "provider": None,
                "trigger_provider": None, "iio_device": None,
                "registered": False, "fallback_allowed": False,
                "proof": False, "authorizes": False},
        "enable": {"enabled": False, "flip": False, "okay": False,
                   "buffer_enable": False, "trigger_enable": False},
        "actions": {"load_firmware": False, "register_iio_device": False,
                    "write_sysfs": False, "dl0": False,
                    "write_rodin": False},
        "chips": {s: chip for s, chip, _, _ in SENSORS},
        "cells": cells,
        "summary": {"sensors": len(SENSORS), "facets": len(FACETS),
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
