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
A backslash-newline splice also FAILs: translation phase 2
splices before comments are recognised, so a spliced */ can
end a comment for the compiler while this checker still reads
the next lines (e.g. #define EPERM 0) as commented out.
Extra definitions next to the refusals (a parallel *_v2
authoriser / start-success function, global flag, prototype or
constructor) also FAIL via an inventory census of the stripped
header, plus exact signatures and enum blocks: exact bodies
alone left that parallel path wide open.  The binding is
censused too: status must stay required (an absent status is
okay in DT), compatible exact, every level unevaluated, no
hardware property smuggled in.  The host test may only carry
its five includes (no NDEBUG / assert redefinition / #if 0),
no dead-code wrapper around the asserts, and the asserts as
code, not text inside a string literal.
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

# Exact signatures: body_of() alone ignores the return type, so
# e.g. bool rodin_cam_isp_start() { return -EPERM; } (nonzero,
# hence true) or a widened parameter list must not pass either.
EXPECTED_SIGNATURES = (
    "static inline bool rodin_cam_seq_authorized(void)",
    "static inline int rodin_cam_seq_validate("
    "const enum rodin_cam_seq_step *steps, unsigned int n)",
    "static inline int rodin_cam_power_on(void)",
    "static inline int rodin_cam_clock_enable(void)",
    "static inline int rodin_cam_reset_release(void)",
    "static inline enum rodin_cam_sensor_identity "
    "rodin_cam_sensor_identify(unsigned int chip_id, "
    "bool id_present)",
    "static inline const char *rodin_cam_sensor_model_name(void)",
    "static inline int rodin_cam_isp_start(bool described, "
    "bool node_enabled)",
    "static inline int rodin_cam_camsv_start(bool described, "
    "bool node_enabled)",
)

# Exact enum blocks: step order/values and the sole UNKNOWN
# identity are part of the refusal contract, not free to drift.
EXPECTED_ENUMS = (
    "enum rodin_cam_seq_step { RODIN_CAM_STEP_NONE = 0, "
    "RODIN_CAM_STEP_POWER, RODIN_CAM_STEP_CLOCK, "
    "RODIN_CAM_STEP_RESET_RELEASE, RODIN_CAM_STEP_SENSOR_ID, "
    "RODIN_CAM_STEP_ISP_START, RODIN_CAM_STEP_CAMSV_START, "
    "RODIN_CAM_STEP_STREAM, RODIN_CAM_STEP_MAX, };",
    "enum rodin_cam_sensor_identity { "
    "RODIN_CAM_SENSOR_UNKNOWN = 0, };",
)


# The host test must actually assert the refusals; an include in a
# comment plus main(){return 0;} is dead delegation, not proof.
# Only these directives may appear in the host test: anything
# else (#define NDEBUG before <assert.h>, redefining assert or
# EPERM, #if 0 around the asserts) neuters every assert while
# leaving their text in place for a presence check to find.
HOST_DIRECTIVES = [
    "#include <assert.h>",
    "#include <errno.h>",
    "#include <stdbool.h>",
    "#include <stdio.h>",
    '#include "../drivers/media/platform/mediatek/'
    'mt6899-rodin-camera/rodin_camera_seq_gate.h"',
]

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


def strip_literals(text):
    """Blank string/char literal contents, keeping the quotes.

    Presence checks must see code, not text: asserts spelled
    inside a puts("assert(...);...") string execute nothing,
    yet a needle search over the raw host test finds them and
    passes a dead test.  Unterminated literal fails closed.
    """
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] in "\"'":
            quote, j = text[i], i + 1
            while j < n and text[j] != quote:
                j += 2 if text[j] == "\\" else 1
            if j >= n:
                return None
            out.append(quote * 2)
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
    # No legit gate/host line ends in a backslash; refuse any
    # splice outright rather than model phase 2 here.
    if re.search(r"\\[ \t]*\r?\n", gate_raw) or \
            re.search(r"\\[ \t]*\r?\n", host_raw):
        return fail("line splice (backslash-newline) in gate/"
                    "host test can hide code from this checker")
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
    # Inventory census of the comment-stripped header: exactly
    # 2 enums + 9 static inline refusals (+ validate's for block)
    # = 12 brace pairs and 26 semicolons, 9x static, no
    # __attribute__ (constructor).  Any extra definition, global,
    # prototype or typedef next to the refusals breaks the census
    # and must update it consciously, with HW facts + OK.
    if gate.count("{") != 12 or gate.count("}") != 12 or \
            gate.count(";") != 26 or \
            len(re.findall(r"\bstatic\b", gate)) != \
            len(EXPECTED_BODIES) or "__attribute__" in gate:
        return fail("gate inventory is not exactly 2 enums + "
                    "9 refusals (extra definition/global/"
                    "prototype/constructor next to the gate?)")
    flat = norm(gate)
    for sig in EXPECTED_SIGNATURES:
        if flat.count(sig) != 1:
            return fail(f"gate signature not exact/unique: {sig}")
    for enum in EXPECTED_ENUMS:
        if flat.count(enum) != 1:
            return fail(f"gate enum not exact/unique: {enum}")
    host_directives = [norm(line) for line in host.splitlines()
                       if line.lstrip().startswith("#")]
    if host_directives != HOST_DIRECTIVES:
        return fail(f"host test directives not allowlisted "
                    f"(NDEBUG/assert redefinition/#if 0?): "
                    f"{host_directives!r}")
    # Dead-assert census: exactly main + 5 plan arrays = 6 brace
    # pairs, one return (the final one) and no control flow that
    # could skip the asserts (early return, if (0) wrapper, a
    # never-called helper holding them).  Literals are blanked
    # first (directives above already read the quoted include
    # path): assert text inside a string is not an assert.
    host = strip_literals(host)
    if host is None:
        return fail("host test has an unterminated literal")
    # Termination calls match as substrings, not \bexit\b: "_"
    # is a word character, so _exit/quick_exit/__builtin_exit
    # evade a word-boundary search yet end main (exit 0) before
    # any assert runs, leaving a dead test that still PASSes.
    if host.count("{") != 6 or host.count("}") != 6 or \
            len(re.findall(r"\breturn\b", host)) != 1 or \
            re.search(r"\b(if|while|for|goto|switch)\b|"
                      r"exit|abort|raise|longjmp|"
                      r"__builtin_(trap|unreachable)", host):
        return fail("host test asserts may be dead code "
                    "(early return / conditional / helper?)")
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
    # Binding census: const disabled alone is not enough.  If
    # status drops out of required, a node omitting it is okay
    # by DT default; if a level loses unevaluatedProperties or
    # gains a hardware property (reg/clocks/... at node level),
    # undescribed hardware validates against the skeleton.
    if len(re.findall(r"(?m)^\s+const: "
                      r"mediatek,mt6899-rodin-camera$",
                      binding)) != 1:
        return fail("binding compatible must stay the exact "
                    "rodin camera skeleton")
    if not re.search(r"(?m)^required:\n  - compatible\n"
                     r"  - status\n", binding):
        return fail("binding must require compatible and status "
                    "(absent status defaults to okay)")
    if binding.count("unevaluatedProperties: false") != 4:
        return fail("binding must stay unevaluated at all "
                    "4 levels (node/ports/port/endpoint)")
    if re.search(r"(?m)^\s+(clocks|clock-names|interrupts|"
                 r"resets|power-domains|iommus|dmas|phys|"
                 r"assigned-clocks|assigned-clock-rates|"
                 r"[\w-]+-supply):", binding) or \
            re.search(r"(?m)^  reg:", binding):
        return fail("binding gained an undescribed hardware "
                    "property (reg/clocks/supply/...)")
    if binding.count("maxItems: 4") != 1 or \
            binding.count("enum: [1, 2, 3, 4]") != 1:
        return fail("binding data-lanes must stay bounded to "
                    "the 4 CSI-2 lanes")
    if 'status = "okay"' in binding or \
            binding.count('status = "disabled"') != 1:
        return fail("binding example must stay status disabled")
    print("check-rodin-camera-seq-gate PASS (HW=0, NAO-FLASHABLE)")
    return 0

if __name__ == "__main__":
    sys.exit(main(sys.argv))
