#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin camera seq gate stays refused.

NAO-FLASHABLE, HW=0.  The complementary gate header must keep
refusing power/clock/reset sequencing, sensor-model assumption
and ISP/CAMSV start by construction, acquire nothing, and the
skeleton binding must stay status=disabled with bounded ports.
Usage: check-rodin-camera-seq-gate.py [repo-root]
Exit 0 = PASS, 2 = FAIL (unreadable input fails closed too).
"""
import pathlib
import re
import sys

GATE = ("drivers/media/platform/mediatek/mt6899-rodin-camera/"
        "rodin_camera_seq_gate.h")
BINDING = ("Documentation/devicetree/bindings/media/"
           "mediatek,mt6899-rodin-camera.yaml")
HOST_TEST = "tests/host_test_rodin_camera_seq_gate.c"

# Each refusal function must exist and return exactly -EPERM.
REFUSALS = ("rodin_cam_power_on", "rodin_cam_clock_enable",
            "rodin_cam_reset_release", "rodin_cam_isp_start",
            "rodin_cam_camsv_start")
FORBIDDEN = re.compile(
    r"regulator_|clk_prepare|clk_enable|reset_control|gpio_|"
    r"gpiod_|ioremap|writel|readl|request_irq|v4l2_|"
    r"media_device_register|of_device_is_available|"
    r"compatible\s*=|status\s*=\s*\"okay\"|"
    r"\bimx\d|\bov\d{3}|\bs5k\w|\bgc\d{4}", re.I)


def fail(msg):
    print(f"FAIL: {msg}", file=sys.stderr)
    return 2


def body_of(text, name):
    m = re.search(r"\b" + name + r"\s*\([^)]*\)\s*\{(.*?)\n\}",
                  text, re.S)
    return m.group(1) if m else None


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    try:
        gate = (root / GATE).read_text()
        binding = (root / BINDING).read_text()
        host = (root / HOST_TEST).read_text()
    except OSError as exc:
        return fail(f"unreadable input: {exc}")
    if FORBIDDEN.search(gate):
        return fail("gate acquires hardware or names a sensor model")
    if "rodin_camera_seq_gate.h" not in host:
        return fail("host test does not include the gate header")
    if re.search(r"rodin_cam_seq_authorized\s*\([^)]*\)\s*\{[^}]*"
                 r"return\s+true", gate, re.S):
        return fail("sequencing authorised")
    if "return false;" not in (body_of(gate,
                                       "rodin_cam_seq_authorized")
                               or ""):
        return fail("rodin_cam_seq_authorized must return false")
    for name in REFUSALS:
        body = body_of(gate, name)
        if body is None:
            return fail(f"{name} missing")
        if "return -EPERM;" not in body or "return 0" in body:
            return fail(f"{name} must return -EPERM only")
    validate = body_of(gate, "rodin_cam_seq_validate") or ""
    if "return -EPERM;" not in validate or \
            "return -EINVAL;" not in validate:
        return fail("seq_validate must refuse -EPERM/-EINVAL")
    if not re.search(r"if\s*\(n\)\s*\n\s*return -EPERM;", validate):
        return fail("non-empty plan must be refused -EPERM")
    identify = body_of(gate, "rodin_cam_sensor_identify") or ""
    if "return RODIN_CAM_SENSOR_UNKNOWN;" not in identify:
        return fail("sensor identity must stay UNKNOWN")
    if re.search(r"RODIN_CAM_SENSOR_(?!UNKNOWN\b)\w+", gate):
        return fail("a known sensor identity was invented")
    model = body_of(gate, "rodin_cam_sensor_model_name") or ""
    if "return NULL;" not in model:
        return fail("sensor model name must stay NULL")
    if not re.search(r"status:\s*\n\s*const:\s*disabled", binding):
        return fail("binding status must stay const disabled")
    if "enum: [0, 1, 2, 3, 4, 5]" not in binding:
        return fail("binding port reg must stay bounded to 6 CSI")
    if re.search(r"const:\s*okay|default:\s*okay", binding):
        return fail("binding must not allow status okay")
    print("check-rodin-camera-seq-gate PASS (HW=0, NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
