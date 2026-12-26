#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed checker: MT6899 camera (seninf/camisp/cam-raw) stays
disabled in Linux 7.3 rodin. NAO-FLASHABLE, HW=0.

Why: no seninf/camisp/cam-raw/imgsensor driver is ported to 7.3 and
the providers (cam clock syscons, hfrpsys CAM_*/CSI_RX power
domains, disp_iommu, opp_table_cam, dvfsrc-vcore, CCD remoteproc,
GCE mboxes) are not in tree.  On 6.6 HW the 3 imgsensors had no
pipeline at all -- the only /dev/video0 was mml-m2m (mem2mem, not
capture) -- so there is no proven camera state to enable.

Therefore, until a driver lane lands with providers + deivihome
build proof + explicit OK from Deivison, ALL of these are FAIL:
  * any camera node missing, renamed, or status != "disabled"
    (a flip to "okay" fails even if clocks/power/iommu are added:
    there is still no driver to bind);
  * clocks/power-domains/iommus/operating-points/mboxes/*-supply/
    remote-endpoint references in the camera DTSI (pointing at
    unported providers = defer-forever or probe half-powered);
  * any imgsensor/camera_eeprom/VCM node or mediatek,imgsensor
    compatible in the mt6899 DTS set (no sensor may be invented;
    the 3 board sensors stay undescribed, without pipeline);
  * a board-level &seninf_top/&camisp/&cam_raw_a/&seninf_csi_*
    override that is not explicitly "disabled";
  * media/camera config enabled in rodin_defconfig or in the
    rodin-73-camera.config fragment (MEDIA_SUPPORT, camsys,
    seninf, generic sensor/CSI-2RX drivers that are not the rodin
    parts), or the explicit-off lines going missing.

Usage: check-rodin-camera-disabled.py [repo-root]
Exit 0 = PASS, 2 = FAIL (including unreadable input: fail closed).
"""
import pathlib
import re
import sys

# label -> (node name, compatible); vendor reg/IRQ live in the DTSI.
EXPECTED_NODES = {
    "seninf_top": ("seninf-top@1a300000", "mediatek,seninf-core"),
    "seninf_csi_0": ("seninf-csi@11c00000", "mediatek,seninf-csi"),
    "seninf_csi_1": ("seninf-csi@11c08000", "mediatek,seninf-csi"),
    "seninf_csi_2": ("seninf-csi@11c10000", "mediatek,seninf-csi"),
    "seninf_csi_3": ("seninf-csi@11c18000", "mediatek,seninf-csi"),
    "seninf_csi_4": ("seninf-csi@11c20000", "mediatek,seninf-csi"),
    "seninf_csi_5": ("seninf-csi@11c28000", "mediatek,seninf-csi"),
    "camisp": ("camisp@1a000000", "mediatek,mt6899-camisp"),
    "cam_raw_a": ("cam-raw-a@1a800000", "mediatek,cam-raw"),
}
PROVIDER_PROPS = ("clocks", "clock-names", "power-domains", "iommus",
                  "operating-points-v2", "operating-points", "mboxes",
                  "remote-endpoint", "interconnects", "resets")
FORBIDDEN_DTS = ("mediatek,imgsensor", "camera_eeprom", "imgsensor",
                 "seninf-endpoint", "vcm")
# Must never be =y/=m in defconfig or fragment.
HARD_OFF = frozenset("""
MEDIA_SUPPORT MEDIA_CAMERA_SUPPORT MEDIA_USB_SUPPORT VIDEO_DEV
VIDEO_V4L2 V4L_PLATFORM_DRIVERS SDR_PLATFORM_DRIVERS
V4L_MEM2MEM_DRIVERS USB_VIDEO_CLASS USB_GSPCA STAGING_MEDIA
VIDEO_MTK_CAMSYS MTK_SENINF VIDEO_MEDIATEK_VPU VIDEO_MEDIATEK_JPEG
VIDEO_MEDIATEK_VCODEC VIDEO_MEDIATEK_MDP3 VIDEO_CADENCE_CSI2RX
VIDEO_IMX219 VIDEO_IMX412 VIDEO_OV5640 VIDEO_OV5645 VIDEO_S5KJN1
VIDEO_MAX96712
""".split())
# Explicit "# CONFIG_X is not set" required in BOTH files, so the
# off state is reviewed, not an accident of savedefconfig omission.
EXPLICIT_OFF = frozenset("""
MEDIA_SUPPORT MEDIA_CAMERA_SUPPORT VIDEO_MTK_CAMSYS MTK_SENINF
VIDEO_IMX219 VIDEO_IMX412 VIDEO_OV5640 VIDEO_OV5645 VIDEO_S5KJN1
VIDEO_CADENCE_CSI2RX VIDEO_MAX96712
""".split())

SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def node_body(text, label):
    """Body of `label: name { ... }` (brace-counted) or None."""
    m = re.search(rf"\b{re.escape(label)}\s*:\s*[^{{]+\{{", text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def check_camera_dtsi(text, errors):
    body_all = strip_comments(text)
    if "NAO-FLASHABLE" not in text:
        errors.append("mt6899-camera.dtsi: NAO-FLASHABLE header missing")
    for label, (name, compat) in EXPECTED_NODES.items():
        if f"{label}: {name}" not in body_all:
            errors.append(f"camera: node {label}: {name} missing/renamed")
            continue
        body = node_body(body_all, label)
        if body is None:
            errors.append(f"camera: {label} body unparseable")
            continue
        # Only this node's own status: for seninf_top the first
        # status is its own (children follow it).
        st = re.search(r'status\s*=\s*"([^"]*)"', body)
        if not st:
            errors.append(f"camera: {label} has no status (implicit "
                          "okay is a flip without clocks/power/IOMMU)")
        elif st.group(1) != "disabled":
            errors.append(f"camera: {label} status={st.group(1)!r}, "
                          "want disabled (no driver/clocks/power/"
                          "IOMMU provider ported; HW=0)")
        if f'compatible = "{compat}"' not in body:
            errors.append(f"camera: {label} compatible != {compat}")
    # No extra camera-ish node may sneak in beside the expected set.
    for m in re.finditer(r'compatible\s*=\s*"([^"]*(?:seninf|camisp|'
                         r'cam-raw|camsys)[^"]*)"', body_all):
        if m.group(1) not in {c for _, c in EXPECTED_NODES.values()}:
            errors.append(f"camera: unexpected compatible {m.group(1)!r}")
    for prop in PROVIDER_PROPS:
        if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", body_all):
            errors.append(f"camera: provider property {prop!r} present "
                          "while providers are unported (fail closed)")
    if re.search(r"(?<![\w-])[\w-]+-supply\s*=", body_all):
        errors.append("camera: *-supply present while regulators/"
                      "sensors are undescribed (fail closed)")
    for bad in FORBIDDEN_DTS:
        if bad in body_all:
            errors.append(f"camera: forbidden {bad!r} described; the 3 "
                          "imgsensors stay undescribed, no pipeline")


def check_board_dts(dts_dir, errors):
    files = sorted(dts_dir.glob("mt6899*.dts*"))
    if not files:
        errors.append("board: no mt6899*.dts* found (fail closed)")
        return
    for f in files:
        if f.name == "mt6899-camera.dtsi":
            continue
        text = strip_comments(f.read_text())
        for bad in ("mediatek,imgsensor", "camera_eeprom"):
            if bad in text:
                errors.append(f"{f.name}: forbidden {bad!r} described")
        for m in re.finditer(
                r"&(seninf_top|seninf_csi_\d|camisp|cam_raw_a)\s*\{"
                r"([^}]*)\}", text):
            st = re.search(r'status\s*=\s*"([^"]*)"', m.group(2))
            if not st or st.group(1) != "disabled":
                errors.append(f"{f.name}: &{m.group(1)} override is "
                              "not explicitly disabled")


def parse_cfg(text, label, errors):
    cfg = {}
    if not text.strip():
        errors.append(f"{label}: empty file")
        return cfg
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or (line.startswith("#") and not OFF_RE.match(line)):
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            errors.append(f"{label}:{lineno}: malformed {line!r}")
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in cfg:
            errors.append(f"{label}:{lineno}: duplicate CONFIG_{sym}")
        if val not in ("y", "m", "n") and not re.fullmatch(
                r'"[^"]*"|-?[0-9]+|0x[0-9a-fA-F]+', val):
            errors.append(f"{label}:{lineno}: bad value "
                          f"CONFIG_{sym}={val!r}")
        cfg[sym] = val
    return cfg


def check_cfg(text, label, errors):
    cfg = parse_cfg(text, label, errors)
    for sym in sorted(HARD_OFF):
        if cfg.get(sym) in ("y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={cfg[sym]} media/"
                          "camera on without driver/pipeline (HW=0)")
    for sym, val in sorted(cfg.items()):
        if val in ("y", "m") and sym not in HARD_OFF and re.match(
                r"(VIDEO_|MEDIA_|V4L_|MTK_SENINF|.*CAMSYS)", sym):
            errors.append(f"{label}: CONFIG_{sym}={val} media/camera "
                          "family enabled (fail closed)")
    for sym in sorted(EXPLICIT_OFF):
        if cfg.get(sym) != "n":
            errors.append(f"{label}: CONFIG_{sym} must be explicit "
                          "'is not set'")
    return cfg


def check(root):
    errors = []
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    cfg_dir = root / "arch/arm64/configs"
    try:
        check_camera_dtsi((dts_dir / "mt6899-camera.dtsi").read_text(),
                          errors)
        check_board_dts(dts_dir, errors)
        check_cfg((cfg_dir / "rodin_defconfig").read_text(),
                  "rodin_defconfig", errors)
        check_cfg((cfg_dir / "rodin-73-camera.config").read_text(),
                  "rodin-73-camera.config", errors)
    except OSError as exc:
        errors.append(f"unreadable input: {exc} (fail closed)")
    return errors


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else \
        pathlib.Path(__file__).resolve().parent.parent
    if len(argv) > 2:
        print(__doc__, file=sys.stderr)
        return 2
    errors = check(root)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 2
    print("PASS: seninf/camisp/cam-raw disabled, no imgsensor node, "
          "media/camsys config off (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
