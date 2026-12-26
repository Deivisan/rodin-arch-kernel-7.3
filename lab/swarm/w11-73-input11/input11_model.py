"""input11 model: evdev capabilities design + touch IRQ-storm quarantine.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, HW=0, authorizes=false.

New axis vs touch1-6 / w1-keys: those covered subsystem/quarantine of
chip+DT, protocol/states, verification, binding/probe/PM, threats and
experimental metrology, plus key driver proposal. NOT repeated here.
This lane designs only (a) the evdev/input ABI surface a future driver
would advertise -- EV types, ABS_MT axes, BTN_TOUCH, SYN framing,
INPUT_PROP_*, absinfo, EVIOCG* capability queries, grab/clock/poll --
and (b) a quarantine state design for a touch IRQ storm, so a storm
can never be silently turned into dropped/synthesized events or a
masked IRQ. Buttons 114/115/116 appear ONLY as a 6.6 reference table:
nothing about them is asserted for 7.3 (no GPIO, PMIC owner, debounce
or wakeup). Candidate labels are abstract; no evdev node, capability
bit, axis range or storm threshold is asserted. The ~135 IRQ/s figure
is a 6.6 symptom (w45-66-touch17 via touch1/touch6), never a threshold,
expected rate or effect size.
"""
import copy

# surface -> (chip, note) ; chip stays null: no source in 7.3 repo.
SURFACES = [
    ("touch_mt_candidate", None),
    ("keys_ref66", None),
]

# facet -> (abstract candidates, trap, proof_required)
FACETS = [
    ("ev_types",
     ["ev_syn_abs_key_candidate", "ev_syn_abs_candidate",
      "ev_syn_key_candidate"],
     "ev_type_candidate_is_not_evbit_advertised_or_handler_bound_proof",
     "eviocgbit_ev_dump_hw"),
    ("abs_mt_axes",
     ["slot_tracking_position_candidate", "position_only_candidate",
      "slot_tracking_position_pressure_candidate"],
     "abs_mt_axis_named_is_not_slot_count_or_tracking_id_range_proof",
     "eviocgabs_mt_axes_dump_hw"),
    ("btn_touch",
     ["btn_touch_candidate", "btn_tool_finger_candidate",
      "no_btn_candidate"],
     "btn_touch_candidate_is_not_contact_state_or_palm_rejection_proof",
     "btn_touch_event_trace_hw"),
    ("key_codes",
     ["ref66_114_115_116_candidate", "subset_ref66_candidate",
      "no_key_candidate"],
     "ref66_key_code_is_not_73_key_advertised_or_wired_proof",
     "eviocgbit_key_dump_hw"),
    ("syn_framing",
     ["syn_report_per_frame_candidate", "syn_mt_report_candidate",
      "syn_dropped_recovery_candidate"],
     "syn_framing_candidate_is_not_atomic_frame_or_no_drop_proof",
     "syn_frame_trace_hw"),
    ("input_props",
     ["input_prop_direct_candidate", "no_prop_candidate",
      "input_prop_pointer_candidate"],
     "direct_prop_candidate_is_not_panel_geometry_or_orientation_proof",
     "eviocgprop_dump_hw"),
    ("absinfo_ranges",
     ["absinfo_from_dt_candidate", "absinfo_from_fw_candidate",
      "absinfo_unset_candidate"],
     "absinfo_source_candidate_is_not_min_max_resolution_value_proof",
     "eviocgabs_absinfo_dump_hw"),
    ("ioctl_caps_query",
     ["eviocgbit_eviocgabs_candidate", "sysfs_caps_candidate",
      "no_query_candidate"],
     "ioctl_named_is_not_node_present_or_caps_readable_proof",
     "evdev_caps_query_hw"),
    ("grab_clock_poll",
     ["grab_exclusive_candidate", "clock_monotonic_candidate",
      "poll_read_candidate"],
     "grab_or_clock_candidate_is_not_exclusivity_or_timestamp_proof",
     "grab_clock_poll_observed_hw"),
    ("repeat_ff_msc",
     ["ev_rep_candidate", "ev_ff_candidate", "ev_msc_candidate",
      "none_candidate"],
     "rep_ff_msc_candidate_is_not_repeat_delay_or_haptics_proof",
     "rep_ff_msc_caps_dump_hw"),
]

# Touch must not silently gain key codes; keys must not gain MT axes,
# BTN_TOUCH, direct prop or absinfo. Merging surfaces is forbidden:
# a combined node would need its own design + proof.
APPLICABLE = {
    "touch_mt_candidate": {"ev_types", "abs_mt_axes", "btn_touch",
                           "syn_framing", "input_props", "absinfo_ranges",
                           "ioctl_caps_query", "grab_clock_poll"},
    "keys_ref66": {"ev_types", "key_codes", "syn_framing",
                   "ioctl_caps_query", "grab_clock_poll", "repeat_ff_msc"},
}

# 6.6 reference ONLY. Codes are the standard input-event-codes values
# named in the lane brief; w1-73-keys proposed KEY_POWER/VOLUMEUP/
# VOLUMEDOWN without asserting wiring. Nothing here asserts 7.3.
BUTTONS_REF66 = [
    {"code": 114, "name": "KEY_VOLUMEDOWN"},
    {"code": 115, "name": "KEY_VOLUMEUP"},
    {"code": 116, "name": "KEY_POWER"},
]

STORM_STATES = ["normal_design", "suspect_design", "quarantined_design",
                "recovery_design"]
STORM_TRANSITIONS = [
    ("normal_design", "suspect_design"),
    ("suspect_design", "quarantined_design"),
    ("suspect_design", "normal_design"),
    ("quarantined_design", "recovery_design"),
    ("recovery_design", "normal_design"),
    ("recovery_design", "quarantined_design"),
]

GATES = [
    "evdev_node_enumerated_hw", "eviocgbit_ev_key_abs_dump_hw",
    "abs_mt_slot_tracking_dump_hw", "absinfo_ranges_measured_hw",
    "input_prop_dump_hw", "syn_framing_trace_hw",
    "keys_114_115_116_proven_73_hw", "storm_rate_measured_73_hw",
    "quarantine_entry_exit_proven_hw", "grab_clock_poll_proven_hw",
    "no_event_drop_or_synthesis_proven_hw", "ok_explicito_deivison",
]
REQUIREMENTS = [
    "caps_null_ate_dump_evdev_hw", "botoes_114_115_116_so_referencia_66",
    "storm_135_sintoma_66_nunca_limiar", "quarentena_sem_drop_nem_sintese",
    "sem_fusao_touch_keys_sem_prova", "sem_mascarar_irq_sem_ok_explicito",
]


def build_contract():
    cells = []
    for surface, chip in SURFACES:
        for facet, candidates, trap, proof in FACETS:
            applicable = facet in APPLICABLE[surface]
            cells.append({
                "surface": surface, "chip": chip, "facet": facet,
                "applicability": "applicable" if applicable else "non_applicable",
                "candidates": list(candidates) if applicable else [],
                "selected": None, "advertised": None, "node": None,
                "ev_bits": None, "key_bits": None, "abs_bits": None,
                "prop_bits": None, "slot_count": None,
                "tracking_id_max": None, "abs_min": None, "abs_max": None,
                "resolution": None, "fuzz": None, "flat": None,
                "pressure_max": None, "repeat_delay": None,
                "repeat_period": None, "clock_id": None,
                "registered": None, "enabled": False,
                "proof": False, "authorizes": False, "trap": trap,
                "proof_required": proof if applicable else None,
            })
    applicable = sum(1 for c in cells if c["applicability"] == "applicable")
    return {
        "schema": "input11-evdev-caps-storm-quarantine-design-v1",
        "lane": "w11-73-input11", "kernel": "7.3", "device": "rodin",
        "soc": "MT6899", "flashable": False, "hw_evidence": 0,
        "authorizes": False, "status": "disabled", "selected": None,
        "node": None, "advertised": None,
        # Device identity: nothing asserted (no name/phys/uniq/id).
        "identity": {"name": None, "phys": None, "uniq": None,
                     "bustype": None, "vendor": None, "product": None,
                     "version": None, "compatible": None, "chip": None,
                     "proof": False, "authorizes": False},
        # Buttons: 6.6 reference table only, zero 7.3 assertion.
        "buttons_ref66": {
            "scope": "reference_6.6_only", "asserted_73": False,
            "codes": [dict(b) for b in BUTTONS_REF66],
            "gpio": None, "pmic_owner": None, "debounce_ms": None,
            "active_low": None, "wakeup_source": None,
            "node": None, "advertised": None,
            "proof": False, "authorizes": False,
        },
        # Storm quarantine: symptom is 6.6, every threshold is null,
        # every containment action is locked false. Quarantine in this
        # design means "stop trusting/report", never drop, synthesize,
        # mask IRQ, reset or unregister anything on real hardware.
        "storm_quarantine": {
            "symptom_ref66": {"irq_per_sec_approx": 135,
                              "source": "w45-66-touch17_via_touch1_touch6",
                              "is_threshold": False, "is_expected": False,
                              "separates_hypotheses": False},
            "states": list(STORM_STATES),
            "transitions": [
                {"from": a, "to": b, "guard": None, "window_ms": None,
                 "rate_threshold": None, "authorizes": False,
                 "proof": False}
                for a, b in STORM_TRANSITIONS],
            "rate_threshold": None, "window_ms": None,
            "consecutive_windows": None, "cooldown_ms": None,
            "recovery_rate": None, "max_quarantine_ms": None,
            "entry_criterion": None, "exit_criterion": None,
            "auto_exit": False, "auto_recovery": False,
            "actions": {"disable_irq": False, "mask_irq": False,
                        "drop_events": False, "synthesize_events": False,
                        "unregister_input": False, "reset_touch": False,
                        "reload_fw": False, "grab_evdev": False},
            "proof": False, "authorizes": False,
        },
        "enable": {"enabled": False, "flip": False, "okay": False,
                   "input_register": False, "evdev_open": False},
        "actions": {"register_input": False, "open_evdev": False,
                    "uinput_create": False, "inject_event": False,
                    "write_sysfs": False, "dl0": False,
                    "write_rodin": False},
        "cells": cells,
        "summary": {"surfaces": len(SURFACES), "facets": len(FACETS),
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
