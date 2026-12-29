#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: rodin camera seq gate stays refused.

NAO-FLASHABLE, HW=0.  The complementary gate header must keep
refusing power/clock/reset sequencing, sensor-model assumption
and ISP/CAMSV start by construction, acquire nothing, and the
skeleton binding must stay status=disabled with bounded ports.
Usage: check-rodin-camera-seq-gate.py [repo-root]
Exit 0 = PASS, 2 = FAIL (unreadable input fails closed too).
Extra argv, non-allowlisted preprocessor directives (e.g. #if 0
smuggling or #define EPERM 0), comment-only/dead refusals and a
dead host test (include without asserts) all FAIL: bodies must
match the refusal contract exactly, comments stripped first.
"""
import pathlib
import re
import sys

GATE = ("drivers/media/platform/mediatek/mt6899-rodin-camera/"
        "rodin_camera_seq_gate.h")
BINDING = ("Documentation/devicetree/bindings/media/"
           "mediatek,mt6899-rodin-camera.yaml")
HOST_TEST = "tests/host_test_rodin_camera_seq_gate.c"

FORBIDDEN = re.compile(
    r"regulator_|clk_prepare|clk_enable|reset_control|gpio_|"
    r"gpiod_|ioremap|writel|readl|request_irq|v4l2_|"
    r"media_device_register|of_device_is_available|"
    r"compatible\s*=|status\s*=\s*\"okay\"|"
    r"\bimx\d|\bov\d{3}|\bs5k\w|\bgc\d{4}", re.I)


# Only these preprocessor directives may appear, in this order:
# anything else (#if 0 around the legit body, #define/#undef EPERM,
# an extra #include) can make the compiled header differ from the
# text this checker read.
ALLOWED_DIRECTIVES = [
    "#ifndef RODIN_CAMERA_SEQ_GATE_H",
    "#define RODIN_CAMERA_SEQ_GATE_H",
    "#ifdef __KERNEL__",
    "#include <linux/errno.h>",
    "#include <linux/types.h>",
    "#else",
    "#include <errno.h>",
    "#include <stdbool.h>",
    "#include <stddef.h>",
    "#endif",
    "#endif",
]

# Exact normalised bodies: a refusal that is merely present but
# dead (return (0); return -EPERM;) or preceded by return true
# must not pass, so presence checks are not enough.
EXPECTED_BODIES = {
    "rodin_cam_seq_authorized": "return false;",
    "rodin_cam_power_on": "return -EPERM;",
    "rodin_cam_clock_enable": "return -EPERM;",
    "rodin_cam_reset_release": "return -EPERM;",
    "rodin_cam_isp_start":
        "(void)described; (void)node_enabled; return -EPERM;",
    "rodin_cam_camsv_start":
        "(void)described; (void)node_enabled; return -EPERM;",
    "rodin_cam_sensor_identify":
        "(void)chip_id; (void)id_present; "
        "return RODIN_CAM_SENSOR_UNKNOWN;",
    "rodin_cam_sensor_model_name": "return NULL;",
    "rodin_cam_seq_validate":
        "unsigned int i; enum rodin_cam_seq_step prev = "
        "RODIN_CAM_STEP_NONE; if (n && !steps) return -EINVAL; "
        "for (i = 0; i < n; i++) { if (steps[i] <= "
        "RODIN_CAM_STEP_NONE || steps[i] >= RODIN_CAM_STEP_MAX) "
        "return -EINVAL; if (steps[i] <= prev) return -EINVAL; "
        "prev = steps[i]; } if (n) return -EPERM; return 0;",
}

# The host test must actually assert the refusals; an include in a
# comment plus main(){return 0;} is dead delegation, not proof.
HOST_ASSERTS = (
    "assert(!rodin_cam_seq_authorized());",
    "assert(rodin_cam_seq_validate(full,7)==-EPERM);",
    "assert(rodin_cam_seq_validate(reordered,2)==-EINVAL);",
    "assert(rodin_cam_power_on()==-EPERM);",
    "assert(rodin_cam_clock_enable()==-EPERM);",
    "assert(rodin_cam_reset_release()==-EPERM);",
    "assert(rodin_cam_sensor_identify(0xffffffffU,true)=="
    "RODIN_CAM_SENSOR_UNKNOWN);",
    "assert(rodin_cam_sensor_model_name()==NULL);",
    "assert(rodin_cam_isp_start(true,true)==-EPERM);",
    "assert(rodin_cam_camsv_start(true,true)==-EPERM);",
)


def strip_c_comments(text):
    """Remove /* */ and // comments, preserving string literals."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            if j < 0:
                return None
            out.append(" ")
            i = j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] in "\"'":
            quote, j = text[i], i + 1
            while j < n and text[j] != quote:
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def norm(text):
    return " ".join(text.split())


def fail(msg):
    print(f"FAIL: {msg}", file=sys.stderr)
    return 2


def body_of(text, name):
    m = re.search(r"\b" + name + r"\s*\([^)]*\)\s*\{(.*?)\n\}",
                  text, re.S)
    return m.group(1) if m else None


def main(argv):
    if len(argv) > 2:
        return fail(f"extra arguments not allowed: {argv[2:]!r}")
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    try:
        gate_raw = (root / GATE).read_text(encoding="utf-8")
        binding = (root / BINDING).read_text(encoding="utf-8")
        host_raw = (root / HOST_TEST).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return fail(f"unreadable input: {exc}")
    gate = strip_c_comments(gate_raw)
    host = strip_c_comments(host_raw)
    if gate is None or host is None:
        return fail("unterminated comment")
    directives = [norm(line) for line in gate.splitlines()
                  if line.lstrip().startswith("#")]
    if directives != ALLOWED_DIRECTIVES:
        return fail(f"preprocessor directives not allowlisted: "
                    f"{directives!r}")
    if FORBIDDEN.search(gate):
        return fail("gate acquires hardware or names a sensor model")
    if not re.search(r'#include\s+"\.\./drivers/media/platform/'
                     r'mediatek/mt6899-rodin-camera/'
                     r'rodin_camera_seq_gate\.h"', host):
        return fail("host test does not include the gate header")
    host_flat = re.sub(r"\s+", "", host)
    for needle in HOST_ASSERTS:
        if needle not in host_flat:
            return fail(f"host test missing assert: {needle}")
    for name, expected in EXPECTED_BODIES.items():
        if len(re.findall(r"\b" + name + r"\s*\(", gate)) != 1:
            return fail(f"{name} must be defined exactly once")
        body = body_of(gate, name)
        if body is None or norm(body) != expected:
            return fail(f"{name} body is not the exact refusal: "
                        f"{norm(body) if body else None!r}")
    if re.search(r"RODIN_CAM_SENSOR_(?!UNKNOWN\b)\w+", gate):
        return fail("a known sensor identity was invented")
    if len(re.findall(r"status:\s*\n\s*const:\s*disabled",
                      binding)) != 1 or \
            len(re.findall(r"(?m)^\s+status:", binding)) != 1:
        return fail("binding status must be exactly one const disabled")
    if binding.count("enum: [0, 1, 2, 3, 4, 5]") != 1:
        return fail("binding port reg must stay bounded to 6 CSI")
    if re.search(r"const:\s*okay|default:\s*okay", binding):
        return fail("binding must not allow status okay")
    print("check-rodin-camera-seq-gate PASS (HW=0, NAO-FLASHABLE)")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
