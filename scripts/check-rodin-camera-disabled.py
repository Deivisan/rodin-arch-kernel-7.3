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

Therefore, until a driver lane lands with providers + local build machine
build proof + explicit OK from Deivison, ALL of these are FAIL:
  * any of the 9 camera nodes missing, renamed, duplicated, or
    with own status != exactly one "disabled" (a flip to "okay"
    fails even with clocks/power/iommu added: no driver to bind;
    a child status must not pose as the parent's, a second status
    or /delete-property/ status is a flip: DTS merge, last wins);
  * reg/interrupts drift from the vendor values pinned below,
    or any drift from the exact own-property shape of a node
    (reg-names/interrupt-names order, mediatek,cam-id,
    #address-cells/#size-cells/ranges, a duplicated property,
    or an extra property such as interrupt-parent/dma-coherent:
    the bindings are unevaluatedProperties: false, but this
    offline checker is what runs without dt-schema, and a board
    override merging reg-names/cam-id/interrupt-parent into a
    disabled node rewrites that shape just the same; the only
    legitimate override is a bare status = "disabled", and
    / plus soc carry no property of their own either, so an
    inherited interrupt-parent cannot sneak in above the nodes);
  * any extra node/compatible/status in mt6899-camera.dtsi beside
    the expected 9 (no 7th seninf-csi, no second compatible);
  * provider references (clocks/assigned-clocks/power-domains/
    iommus/operating-points/mboxes/resets/pinctrl-*/interconnects/
    memory-region/firmware-name/*-supply/remote-endpoint) in the
    camera DTSI or in a board override, including hidden in a
    child node of the override (own-props blanking must not hide
    it), and any CSI graph (ports/port/endpoint child, data-lanes/
    link-frequencies/bus-type/clock-lane) anywhere in the camera
    DTSI or a board override: the bindings define no graph at
    all (unevaluatedProperties: false), so an unpaired endpoint
    or a lane description is invented pipeline, paired or not;
  * any imgsensor/eeprom/VCM/image-sensor node or sensor
    compatible (sony,imx*/ov*/s5k*...) in the mt6899 DTS set,
    including generic I2C calibration EEPROMs (atmel,24c64 --
    no "eeprom" word) and modern sensor naming the digit-count
    patterns missed (omnivision,ov50h40, galaxycore,gc13a0,
    smartsens,sc5000): no sensor may be invented, the 3 board
    sensors stay undescribed, without pipeline;
  * a board &label or &{/path} camera override that is not
    exactly one explicit "disabled", or the camera include
    dropping out of mt6899-rodin.dts; a camera label named
    anywhere else in a board file is likewise a flip
    (#define CAMREF camisp + &CAMREF { status = "okay"; }
    is expanded by CPP into &camisp past the &label scan
    above, so only the bare literal override may name a
    label), as is ## token-paste, which could build a label
    (cam##isp) no literal scan would ever see;
  * a camera node redefined by name outside mt6899-camera.dtsi
    (&soc { camisp@1a000000 { status = "okay"; }; } merges into
    the node with no &label/&{/path}/compatible for the scans
    above to see), or any *.dts* board file -- not mt6899* only,
    a rodin-*.dtsi include must not escape the scan; quoted
    #includes are followed recursively whatever the name or
    directory (#include "rodin-cam.h", "sub/cam.dtsi" and
    "../cam.dtsi" merge into the board DTS exactly like a
    *.dts* file, so a glob-only scan let &camisp okay hide in
    a header/subdir; dtc-native /include/ "rodin-cam.h" and
    angle #include <mediatek/rodin-cam.h> merge the same way
    and are followed too, and a macro #include RODIN_CAM_H
    fails closed as unscannable), an unresolved include fails
    closed (unscanned merged text is not proven disabled),
    and only the exact mt6899-camera.dtsi path is exempt --
    a same-named file elsewhere is scanned like any other;
  * media/camera config enabled in rodin_defconfig or in ANY
    arch/arm64/configs/*.config fragment, or the explicit-off
    lines going missing from defconfig/seed-off/camera fragment;
  * a board node for the skeleton compatible itself
    (mediatek,mt6899-rodin-camera, any status incl. absent):
    the skeleton has no DTS node at all until a driver lane
    lands, so describing one is inventing the pipeline root;
  * any imgsys/cam-mux node or compatible in the mt6899 DTS
    set, any status: the imgsys/camsys pipeline root and the
    cam mux are undescribed (no vendor reg census in tree)
    and must not be invented, with or without a mediatek,larb
    consumer phandle to a disabled SMI LARB (no IOMMU
    provider ported), an *IMGSYS*/*CAM_MUX* config enabled,
    or a driver binding an imgsys/cam-mux compatible;
  * any driver binding a camera compatible (seninf-core/csi,
    mt6899-camisp, cam-raw, imgsensor) anywhere under drivers/,
    or a second binder for mediatek,mt6899-rodin-camera: the
    only allowed binder is the fail-closed skeleton, whose
    probe policy must keep returning -ENODEV with no success
    path and no MMIO/clock/regulator/GPIO/IRQ/firmware or
    V4L2/media registration token (mirror of the NFC fence in
    check-rodin-nfc-ese.py invariant 9, which camera lacked);
  * any vcodec/venc/vdec/jpeg/mdp/mml node, compatible or
    &label/&{/path} override in the mt6899 DTS set, with no
    status, "okay" or invented "disabled" (no codec driver or
    provider ported; smi-mdp-comm/mdp-iommu SMI infra excepted);
    XILINX_VCU (foreign codec) on, or its pin missing.

Usage: check-rodin-camera-disabled.py [repo-root]
Exit 0 = PASS, 2 = FAIL (including unreadable input: fail closed).
"""
import collections
import pathlib
import re
import sys

# label -> (node name, compatible, reg, interrupts); reg/IRQ are
# vendor values verbatim, whitespace-normalised for comparison.
EXPECTED_NODES = {
    "seninf_top": ("seninf-top@1a300000", "mediatek,seninf-core",
                   "<0 0x1a300000 0 0x1000>,<0 0x1a301000 0 0x1000>,"
                   "<0 0x1a302000 0 0x1000>,<0 0x11c00f00 0 0x0100>,"
                   "<0 0x11c10f00 0 0x0100>",
                   "<0 400 4>,<0 401 4>,<0 402 4>,<0 403 4>,"
                   "<0 404 4>"),
    "seninf_csi_0": ("seninf-csi@11c00000", "mediatek,seninf-csi",
                     "<0 0x11c00000 0 0xf00>", None),
    "seninf_csi_1": ("seninf-csi@11c08000", "mediatek,seninf-csi",
                     "<0 0x11c08000 0 0xf00>", None),
    "seninf_csi_2": ("seninf-csi@11c10000", "mediatek,seninf-csi",
                     "<0 0x11c10000 0 0xf00>", None),
    "seninf_csi_3": ("seninf-csi@11c18000", "mediatek,seninf-csi",
                     "<0 0x11c18000 0 0xf00>", None),
    "seninf_csi_4": ("seninf-csi@11c20000", "mediatek,seninf-csi",
                     "<0 0x11c20000 0 0xf00>", None),
    "seninf_csi_5": ("seninf-csi@11c28000", "mediatek,seninf-csi",
                     "<0 0x11c28000 0 0xf00>", None),
    "camisp": ("camisp@1a000000", "mediatek,mt6899-camisp",
               "<0 0x1a000000 0 0x1000>,<0 0x1a430000 0 0x1000>,"
               "<0 0x1a440000 0 0x1000>,<0 0x1a0a0000 0 0x800>",
               "<0 372 4>,<0 373 4>,<0 379 4>"),
    "cam_raw_a": ("cam-raw-a@1a800000", "mediatek,cam-raw",
                  "<0 0x1a800000 0 0x8000>,<0 0x1a808000 0 0x8000>,"
                  "<0 0x1a810000 0 0x8000>,<0 0x1a818000 0 0x8000>,"
                  "<0 0x1a0b0000 0 0x400>",
                  "<0 353 4>"),
}
# Node names for the redefinition-merge scan in check_board_dts.
NODE_NAMES = tuple(spec[0] for spec in EXPECTED_NODES.values())
PROVIDER_RE = re.compile(
    r"(?<![\w-])(?:clocks|clock-names|assigned-clocks[\w-]*|"
    r"power-domains|power-domain-names|iommus|iommu-map|"
    r"mediatek,larb|mediatek,larb-names|"
    r"operating-points[\w-]*|mboxes|mbox-names|remote-endpoint|"
    r"interconnects|interconnect-names|resets|reset-names|"
    r"pinctrl-\d+|pinctrl-names|memory-region|firmware-name|"
    r"[\w-]+-supply)\s*=")
# CSI/media graph: no binding here defines ports/endpoints or
# lane properties, so any of these is invented pipeline.  Node
# headers are matched with their brace; display endpoints in
# board files are legitimate, so this only scans the camera
# DTSI and camera-label override bodies, never board files whole.
GRAPH_RE = re.compile(
    r"(?<![\w-])(?:ports|port|endpoint)(?:@[\w-]+)?\s*\{"
    r"|(?<![\w-])(?:data-lanes|link-frequencies|bus-type|"
    r"clock-lane|data-clock-lane|lane-polarities|"
    r"hs-settle-time-ns)\s*=")
FORBIDDEN_RE = re.compile(
    r"imgsensor|imgsys|cam-mux|eeprom|image-sensor|camera-sensor|"
    r"seninf-endpoint|"
    r"(?<![\w-])vcm(?![\w-])", re.I)
# A sensor compatible invented on the board (no sensor is known).
# Foreign families too (ar/mt9/hi/hm/sr/vd): they escaped the
# imx/ov/s5k/gc list, with status "okay" or no status at all
# (enabled by default), even though no sensor may be described.
# Foreign ISP platform too (ipu3/ipu6/rkisp/camss/dcmipp/...):
# enumerated, never bare "isp"/"csi" -- disp-pipeline is a
# legitimate compatible containing "isp".
# Any string in the compatible list counts, not just the first:
# compatible = "mediatek,mt6899-foo", "sony,imx766" must fail.
SENSOR_COMPAT_RE = re.compile(
    r'compatible\s*=\s*(?:"[^"]*"\s*,\s*)*"[^"]*(?:imx\d|'
    r'ov\d{3,}|s5k\w|gc\d{4}|'
    r"ar\d{4}|mt9\w|hi\d{3,}|hm\d{4}|sr\d{3}|vd\d{2}|"
    r"sensor(?!hub)|seninf|camisp|cam-raw|camsys|imgsys|cam-mux|"
    r"rodin-camera|camera|"
    # Vendor-qualified families the digit-count patterns above
    # missed (ov50h40 is ov+2 digits, gc13a0 is gc+2, smartsens
    # was absent) and generic I2C calibration EEPROMs: the fence
    # is name-based, so "atmel,24c64" used to enter with its
    # supplies/clocks/reset/endpoint and a colliding I2C address
    # (provider/graph scans do not run board-wide).  Bare sc\d is
    # NOT used: the real i2c10 charger is "sc,sc858x-standalone".
    r"omnivision,ov\w|galaxycore,gc\w|smartsens,sc\w|"
    r"24c\d|24lc\d|cat24\w|br24\w|fm24\w|"
    r"ipu[36]|rkisp|camss|dcmipp|csi2rx|sun6i|rcar-gen3-vin|"
    r"tegra210-vi|sama5d2-isc|dra7-cal|cam-isp)[^\"]*\"", re.I)
# Codec node/compatible/override invented on the board: no
# vcodec/venc/vdec/jpeg/mdp/mml driver or provider is ported,
# so any status (none/okay/invented disabled) fails closed.
# SMI infra is not codec: smi-mdp-comm and mt6899-mdp-iommu /
# mdp_iommu stay allowed (excluded below).
VCODEC_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:vcodec|venc|vdec|jpeg|mml)"
    r"(?![A-Za-z0-9_])|(?<![A-Za-z0-9_])mdp(?![A-Za-z0-9_])"
    r"(?!-iommu\b)(?!-comm\b)", re.I)
# Must never be =y/=m in defconfig or any fragment.
HARD_OFF = frozenset("""
MEDIA_SUPPORT MEDIA_CAMERA_SUPPORT MEDIA_USB_SUPPORT VIDEO_DEV
VIDEO_V4L2 V4L_PLATFORM_DRIVERS SDR_PLATFORM_DRIVERS
V4L_MEM2MEM_DRIVERS USB_VIDEO_CLASS USB_GSPCA STAGING_MEDIA
VIDEO_MTK_CAMSYS MTK_SENINF VIDEO_MT6899_RODIN_CAMERA
VIDEO_MEDIATEK_VPU VIDEO_MEDIATEK_JPEG
VIDEO_MEDIATEK_VCODEC VIDEO_MEDIATEK_MDP3 VIDEO_CADENCE_CSI2RX
VIDEO_IMX219 VIDEO_IMX412 VIDEO_OV5640 VIDEO_OV5645 VIDEO_S5KJN1
VIDEO_MAX96712
VIDEOBUF2_CORE VIDEOBUF2_V4L2 VIDEOBUF2_MEMOPS VIDEOBUF2_DMA_SG
VIDEOBUF2_DMA_CONTIG VIDEOBUF2_VMALLOC V4L2_MEM2MEM_DEV
V4L2_FWNODE V4L2_ASYNC USB_G_WEBCAM
VIDEO_IPU3_IMGU VIDEO_IPU3_CIO2 VIDEO_INTEL_IPU6 VIDEO_RKISP1
VIDEO_QCOM_CAMSS VIDEO_SUN6I_CSI VIDEO_STM32_DCMIPP VIDEO_ATMEL_ISC
VIDEO_IMX_MEDIA VIDEO_RCAR_VIN VIDEO_TEGRA_VI VIDEO_TI_CAL
VIDEO_XILINX_CSI2RXSS IPU_BRIDGE INTEL_SKL_INT3472 V4L2_CCI
V4L2_CCI_I2C
VIDEO_MAX96712 XILINX_VCU
""".split())
# Explicit "# CONFIG_X is not set" required in defconfig, seed-off and the
# camera fragment, so off is reviewed, not a savedefconfig accident.
EXPLICIT_OFF = frozenset("""
MEDIA_SUPPORT MEDIA_CAMERA_SUPPORT VIDEO_DEV VIDEO_V4L2
VIDEO_MEDIATEK_VPU VIDEO_MTK_CAMSYS MTK_SENINF
VIDEO_MT6899_RODIN_CAMERA
VIDEO_IMX219 VIDEO_IMX412 VIDEO_OV5640 VIDEO_OV5645 VIDEO_S5KJN1
VIDEO_CADENCE_CSI2RX VIDEO_MAX96712
VIDEOBUF2_CORE VIDEOBUF2_V4L2 VIDEOBUF2_MEMOPS VIDEOBUF2_DMA_SG
VIDEOBUF2_DMA_CONTIG VIDEOBUF2_VMALLOC V4L2_MEM2MEM_DEV
V4L2_FWNODE V4L2_ASYNC USB_G_WEBCAM
VIDEO_DEV VIDEO_V4L2 VIDEO_IPU3_IMGU VIDEO_IPU3_CIO2
VIDEO_INTEL_IPU6 VIDEO_RKISP1 VIDEO_QCOM_CAMSS VIDEO_SUN6I_CSI
VIDEO_STM32_DCMIPP VIDEO_ATMEL_ISC VIDEO_IMX_MEDIA VIDEO_RCAR_VIN
VIDEO_TEGRA_VI VIDEO_TI_CAL VIDEO_XILINX_CSI2RXSS IPU_BRIDGE
INTEL_SKL_INT3472 V4L2_CCI V4L2_CCI_I2C
VIDEO_MEDIATEK_VCODEC VIDEO_MEDIATEK_JPEG VIDEO_MEDIATEK_MDP3
XILINX_VCU
""".split())
FAMILY_RE = re.compile(
    r"(VIDEO_|VIDEOBUF2_|MEDIA_|V4L2?_|MTK_SENINF|.*CAMSYS|"
    r".*IMGSENSOR|.*IMGSYS.*|.*CAM_MUX.*|USB_G_WEBCAM|"
    r".*CAMISP|.*CAMERA.*|"
    r"IPU_BRIDGE|INTEL_SKL_INT3472|V4L2_CCI|.*VCODEC|.*VCU|"
    r".*JPEG|.*MDP.*)")

SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def strip_comments(text):
    """Remove /* */ and // comments, preserving string literals.

    Line splices go first (CPP phase 2, before comments and
    tokens): &cam\\<newline>isp and #inc\\<newline>lude are
    &camisp/#include to dtc, so scanning the raw text saw no
    label/directive at all and passed the flip (fail-open).
    """
    text = re.sub(r"\\\r?\n", "", text)
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        elif text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1])
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def block_body(text, open_brace):
    """Body after text[open_brace] == '{' (brace-counted) or None."""
    depth, i = 1, open_brace + 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[open_brace + 1:i - 1] if depth == 0 else None


def own_props(body):
    """Body with child node blocks blanked: only own properties.

    A child header (label: name) stays, its block does not, so a
    child status/compatible can never pose as the parent's.
    """
    out, depth = [], 0
    for ch in body:
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        elif depth == 0:
            out.append(ch)
    return "".join(out)


def prop_values(own, prop):
    """All values of `prop = ...;` in own-props text."""
    return re.findall(rf"(?<![\w-]){re.escape(prop)}\s*=\s*([^;]*);",
                      own)


def norm_stmt(stmt):
    """Whitespace outside string literals is not shape; inside
    quotes it is (a reg-name "seninf top" is not "seninf-top")."""
    out, in_str = [], False
    for ch in stmt:
        if ch == '"':
            in_str = not in_str
            out.append(ch)
        elif in_str or not ch.isspace():
            out.append(ch)
    return "".join(out)


def own_statements(body):
    """Own statements of a node body: properties plus child
    headers (own_props blanks child blocks, keeps headers).
    Sorted by the caller: property order is not semantic, but
    the multiset is exact, so duplicates/extras fail."""
    return [norm_stmt(s) for s in own_props(body).split(";")
            if s.strip()]


# Exact own-property shape per node, mirroring the bindings
# (unevaluatedProperties: false) and the vendor DTSI values.
# reg/interrupts reuse EXPECTED_NODES so the pin cannot drift
# from the drift check above; everything else the old checker
# never read (reg-names order maps reg windows, cam-id is a
# binding const, cells/ranges define child reg parsing).
def _expected_own():
    def reg(label):
        return f"reg={EXPECTED_NODES[label][2]}"

    def irqs(label):
        return f"interrupts={EXPECTED_NODES[label][3]}"

    own = {
        "seninf_top": [
            'compatible="mediatek,seninf-core"',
            "#address-cells=<2>", "#size-cells=<2>", "ranges",
            reg("seninf_top"),
            'reg-names="seninf-top","seninf-async-top",'
            '"seninf-tm","csi-top-0","csi-top-1"',
            irqs("seninf_top"),
            'interrupt-names="seninf-top-irq",'
            '"seninf-dev0-irq","seninf-dev1-irq",'
            '"seninf-dev2-irq","seninf-dev3-irq"',
            'status="disabled"',
        ] + [f"seninf_csi_{n}:{EXPECTED_NODES[f'seninf_csi_{n}'][0]}"
             for n in range(6)],
        "camisp": [
            'compatible="mediatek,mt6899-camisp"',
            reg("camisp"),
            'reg-names="base","adlwr","adlrd","qof_base"',
            irqs("camisp"),
            'interrupt-names="adlrd_rdone","adlrd","qoftop"',
            'status="disabled"',
        ],
        "cam_raw_a": [
            'compatible="mediatek,cam-raw"',
            reg("cam_raw_a"),
            'reg-names="base","inner_base","dmatop_base",'
            '"inner_dmatop_base","qof_base"',
            "mediatek,cam-id=<0>",
            irqs("cam_raw_a"),
            'status="disabled"',
        ],
    }
    for n in range(6):
        label = f"seninf_csi_{n}"
        own[label] = ['compatible="mediatek,seninf-csi"',
                      reg(label), 'status="disabled"']
    return {label: sorted(norm_stmt(s) for s in stmts)
            for label, stmts in own.items()}


EXPECTED_OWN = _expected_own()


def check_node(label, spec, body_all, errors):
    name, compat, reg, irqs = spec
    defs = list(re.finditer(
        rf"\b{re.escape(label)}\s*:\s*{re.escape(name)}\s*\{{",
        body_all))
    if len(defs) != 1:
        errors.append(f"camera: node {label}: {name} defined "
                      f"{len(defs)}x, want exactly 1")
        return
    body = block_body(body_all, defs[0].end() - 1)
    if body is None:
        errors.append(f"camera: {label} body unparseable")
        return
    own = own_props(body)
    if "/delete-property/" in own or "/delete-node/" in own:
        errors.append(f"camera: {label} /delete-*/ is a flip")
    status = [v.strip().strip('"')
              for v in prop_values(own, "status")]
    if status != ["disabled"]:
        errors.append(f"camera: {label} own status={status}, want "
                      "exactly ['disabled'] (no driver/clocks/"
                      "power/IOMMU provider ported; HW=0)")
    compats = []
    for v in prop_values(own, "compatible"):
        compats += re.findall(r'"([^"]*)"', v)
    if compats != [compat]:
        errors.append(f"camera: {label} compatible={compats}, "
                      f"want exactly [{compat!r}]")
    for prop, want in (("reg", reg), ("interrupts", irqs)):
        got = ["".join(v.split()) for v in prop_values(own, prop)]
        want_list = [] if want is None else [want.replace(" ", "")]
        # reg pin above keeps single spaces inside <...>; compare
        # with all whitespace removed on both sides.
        if got != want_list:
            errors.append(f"camera: {label} {prop} drift: {got}, "
                          f"want vendor {want_list}")
    got_own = sorted(own_statements(body))
    if got_own != EXPECTED_OWN[label]:
        extra = sorted((collections.Counter(got_own) -
                        collections.Counter(
                            EXPECTED_OWN[label])).elements())
        missing = sorted((collections.Counter(
            EXPECTED_OWN[label]) -
            collections.Counter(got_own)).elements())
        errors.append(f"camera: {label} own-property shape "
                      f"drift: extra={extra} missing={missing}, "
                      "want exact binding shape (fail closed)")


def check_camera_dtsi(text, errors):
    body_all = strip_comments(text)
    if "NAO-FLASHABLE" not in text:
        errors.append("mt6899-camera.dtsi: NAO-FLASHABLE header "
                      "missing")
    for label, spec in EXPECTED_NODES.items():
        check_node(label, spec, body_all, errors)
    # / and soc carry no property of their own: an inherited
    # interrupt-parent/#address-cells above the camera nodes
    # rewrites their shape without touching any node body.
    for what, pat, want in (
            ("/", r"/\s*\{", ["soc"]),
            ("soc", r"\bsoc\s*\{",
             sorted(norm_stmt(f"{label}:{EXPECTED_NODES[label][0]}")
                    for label in ("seninf_top", "camisp",
                                  "cam_raw_a")))):
        m = re.search(pat, body_all)
        body = block_body(body_all, m.end() - 1) if m else None
        got = sorted(own_statements(body)) if body else None
        if got != want:
            errors.append(f"camera: {what} own statements {got}, "
                          f"want exactly {want} (fail closed)")
    # Exact set: no extra labelled node, compatible or status may
    # sneak in beside the expected 9 (e.g. a 7th seninf-csi okay).
    labels = re.findall(r"(?m)^\s*(\w+)\s*:\s*[\w@.-]+\s*\{",
                        body_all)
    if sorted(labels) != sorted(EXPECTED_NODES):
        errors.append(f"camera: labelled nodes {sorted(labels)}, "
                      f"want exactly {sorted(EXPECTED_NODES)}")
    compats = collections.Counter()
    for v in re.findall(r'compatible\s*=\s*([^;]*);', body_all):
        compats.update(re.findall(r'"([^"]*)"', v))
    want = collections.Counter(c for _, c, _, _
                               in EXPECTED_NODES.values())
    if compats != want:
        errors.append(f"camera: compatibles {dict(compats)}, want "
                      f"exactly {dict(want)}")
    statuses = re.findall(r'status\s*=\s*"([^"]*)"', body_all)
    if statuses != ["disabled"] * len(EXPECTED_NODES):
        errors.append(f"camera: statuses {statuses}, want 9x "
                      "disabled and nothing else")
    if "/delete-property/" in body_all or \
            "/delete-node/" in body_all:
        errors.append("camera: /delete-*/ in dtsi is a flip")
    for m in PROVIDER_RE.finditer(body_all):
        errors.append(f"camera: provider property {m.group(0)!r} "
                      "present while providers are unported "
                      "(fail closed)")
    for m in GRAPH_RE.finditer(body_all):
        errors.append(f"camera: CSI graph {m.group(0)!r} "
                      "described; bindings define no ports/"
                      "endpoints/lanes (fail closed)")
    # Exact node set by brace count: / { soc { + the 9 camera
    # nodes.  An unlabelled child (port@0, foo@0) has no label,
    # compatible or status for the scans above to count, so
    # only the brace total sees it.
    if body_all.count("{") != len(EXPECTED_NODES) + 2:
        errors.append(f"camera: {body_all.count('{')} node "
                      f"braces, want {len(EXPECTED_NODES) + 2} "
                      "(/, soc, 9 camera nodes; extra child "
                      "node is invented pipeline)")
    for m in FORBIDDEN_RE.finditer(body_all):
        errors.append(f"camera: forbidden {m.group(0)!r} "
                      "described; the 3 imgsensors stay "
                      "undescribed, no pipeline")
    for m in VCODEC_RE.finditer(body_all):
        errors.append(f"camera: codec {m.group(0)!r} "
                      "described; no vcodec/venc/vdec/jpeg/"
                      "mdp/mml driver/provider ported "
                      "(fail closed)")


def check_board_dts(dts_dir, errors):
    # ALL *.dts* in the dir, not mt6899* only: an include named
    # rodin-*.dtsi carrying &camisp { status = "okay"; } would
    # otherwise never be scanned (fail closed).
    files = sorted(dts_dir.glob("*.dts*"))
    if not files:
        errors.append("board: no *.dts* found (fail closed)")
        return
    # Follow quoted #includes recursively, whatever the name or
    # directory: CPP merges #include "rodin-cam.h" (or
    # "sub/cam.dtsi", "../cam.dtsi") into the board DTS exactly
    # like a *.dts* file, so a glob-only scan let
    # &camisp { status = "okay"; }; hide in a header/subdir.
    # Includes of mt6899-camera.dtsi itself are followed too;
    # only that exact path is exempt from the scan below, a
    # same-named file elsewhere is not.  A quoted include that
    # does not resolve beside its includer fails closed:
    # unscanned merged text is not proven disabled.
    # The other include spellings merge just the same and were
    # not followed: dtc-native /include/ "rodin-cam.h", angle
    # #include <mediatek/rodin-cam.h> (resolved via the dtc -I
    # arch/arm64/boot/dts and include/ search paths), and a
    # macro #include RODIN_CAM_H (CPP expands it before dtc).
    # Follow the first two; a non-literal include cannot be
    # resolved offline, so it fails closed instead of passing
    # unscanned.
    root = dts_dir.parents[4]
    seen = {f.resolve() for f in files}
    queue = list(files)
    while queue:
        src = queue.pop()
        for m in re.finditer(
                # #import/#include_next merge like #include in
                # CPP; following only #include let
                # #import "rodin-cam.h" hide &camisp okay in a
                # header the scan never opened (fail-open).
                r"(?m)^[ \t]*(?:#\s*(?:include_next|include|"
                r"import)|/include/)[ \t]*"
                r"([^\n]*)", strip_comments(src.read_text())):
            rest = m.group(1).strip()
            quoted = re.match(r'"([^"]+)"', rest)
            angle = re.match(r"<([^>]+)>", rest)
            if quoted:
                inc = quoted.group(1)
                candidates = [src.parent / inc]
            elif angle:
                inc = angle.group(1)
                candidates = [src.parent / inc,
                              dts_dir.parent / inc,
                              root / "include" / inc]
            else:
                errors.append(f"{src.name}: non-literal include "
                              f"{rest!r} unscanned (fail closed)")
                continue
            target = next((c for c in candidates
                           if c.is_file()), None)
            if target is None:
                # Narrow exception: angle <dt-bindings/.../*.h>
                # is an upstream constants header (e.g.
                # dt-bindings/pinctrl/mt6899-pinfunc.h); when it
                # exists in this tree it is resolved and scanned
                # above, when absent (partial fixture / upstream
                # header not in the overlay) it carries only
                # #defines, no DT nodes.  Every other unresolved
                # include still fails closed.
                if angle and re.fullmatch(
                        r"dt-bindings/(?:[a-z0-9_.-]+/)*"
                        r"[a-z0-9_.-]+\.h", inc) and \
                        ".." not in inc.split("/"):
                    continue
                errors.append(f"{src.name}: #include {inc!r} "
                              "unresolved (fail closed)")
                continue
            if target.resolve() not in seen:
                seen.add(target.resolve())
                files.append(target)
                queue.append(target)
    rodin = dts_dir / "mt6899-rodin.dts"
    if rodin not in files:
        errors.append("board: mt6899-rodin.dts missing")
    elif strip_comments(rodin.read_text()).count(
            '#include "mt6899-camera.dtsi"') != 1:
        errors.append("board: mt6899-rodin.dts must include "
                      "mt6899-camera.dtsi exactly once")
    camera = (dts_dir / "mt6899-camera.dtsi").resolve()
    for f in files:
        if f.resolve() == camera:
            continue
        text = strip_comments(f.read_text())
        # Node-redefinition merge: &soc { camisp@1a000000 {
        # status = "okay"; }; } merges into the camera node
        # without &label, &{/path} or compatible, so no scan
        # below sees it.  Any camera node name redefined
        # outside mt6899-camera.dtsi is a flip, any status.
        for name in NODE_NAMES:
            if re.search(rf"(?<![\w@.-]){re.escape(name)}\s*\{{",
                         text):
                errors.append(f"{f.name}: camera node {name} "
                              "redefined outside "
                              "mt6899-camera.dtsi (merge flip, "
                              "fail closed)")
        for m in FORBIDDEN_RE.finditer(text):
            errors.append(f"{f.name}: forbidden {m.group(0)!r} "
                          "described (no invented sensor)")
        for m in VCODEC_RE.finditer(text):
            errors.append(f"{f.name}: codec {m.group(0)!r} "
                          "described; no vcodec/venc/vdec/jpeg/"
                          "mdp/mml driver/provider ported, any "
                          "status (fail closed)")
        for m in SENSOR_COMPAT_RE.finditer(text):
            errors.append(f"{f.name}: sensor/camera compatible "
                          f"{m.group(0)!r} described on board")
        if re.search(r"&\{[^}]*(?:camisp|seninf|cam-raw)",
                     text):
            errors.append(f"{f.name}: &{{/path}} camera override "
                          "is a flip (use no override at all)")
        if re.search(r"/delete-node/\s*&(?:seninf_top|"
                     r"seninf_csi_\d|camisp|cam_raw_a)\b", text):
            errors.append(f"{f.name}: /delete-node/ camera node")
        override_labels = []
        for m in re.finditer(
                r"&(seninf_top|seninf_csi_\d|camisp|cam_raw_a)"
                r"\s*\{", text):
            override_labels.append(m.span(1))
            body = block_body(text, m.end() - 1)
            own = own_props(body) if body is not None else ""
            status = [v.strip().strip('"')
                      for v in prop_values(own, "status")]
            # Full body, not own-props: a child node of the
            # override (port@0/endpoint wiring remote-endpoint
            # to a board endpoint, or foo { clocks = ...; })
            # is blanked out of own-props, so scanning own only
            # let the graph/provider hide one level down.  The
            # only legitimate override is a bare disabled: any
            # other own statement (reg-names, mediatek,cam-id,
            # interrupt-parent, ...) merges into the node and
            # rewrites its exact shape while staying disabled.
            if status != ["disabled"] or \
                    "/delete-property/" in own or \
                    body is None or "{" in body or \
                    sorted(own_statements(body)) != \
                    ['status="disabled"'] or \
                    PROVIDER_RE.search(body) or \
                    GRAPH_RE.search(body):
                errors.append(
                    f"{f.name}: &{m.group(1)} override own "
                    f"status={status}, want exactly ['disabled'] "
                    "with no child node/provider/graph/delete "
                    "(fail closed)")
        # Indirect label reference: CPP expands a macro naming a
        # camera label (#define CAMREF camisp, then &CAMREF)
        # into the &label override above, but the literal scan
        # never sees &camisp, so the flip passed.  Only the
        # bare literal override may name a label; any other
        # occurrence (macro definition, macro argument, ...)
        # fails closed.  Strings are blanked first (offsets
        # preserved) so a quoted mention is not a reference.
        # ## token-paste could build camisp/seninf_top with no
        # literal label at all, and has no legitimate use in
        # the scanned board set, so it fails closed too.
        blanked = re.sub(r'"(?:\\.|[^"\\])*"',
                         lambda m: " " * len(m.group(0)), text)
        for m in re.finditer(
                r"\b(?:seninf_top|seninf_csi_\d|camisp|"
                r"cam_raw_a)\b", blanked):
            if m.span() not in override_labels:
                errors.append(
                    f"{f.name}: camera label {m.group(0)!r} "
                    "named outside a bare &label override "
                    "(macro/indirect flip, fail closed)")
        if "##" in blanked:
            errors.append(f"{f.name}: ## token-paste in board "
                          "DTS can build a camera label unseen "
                          "(fail closed)")


# Driver census (oracle: EXPECTED_NODES compatibles + skeleton).
# No driver may bind a real camera block; the skeleton is the
# single allowed binder and must stay a refusal, not a driver.
CAMERA_DRIVER_COMPATS = (
    "mediatek,seninf-core", "mediatek,seninf-csi",
    "mediatek,mt6899-camisp", "mediatek,cam-raw",
    "mediatek,imgsensor",
    "mediatek,mt6899-imgsys", "mediatek,imgsys",
    "mediatek,cam-mux", "mediatek,mt6899-camsys",
)
SKELETON = ("drivers/media/platform/mediatek/"
            "mt6899-rodin-camera/rodin_camera.c")
SKELETON_POLICY = ("drivers/media/platform/mediatek/"
                   "mt6899-rodin-camera/rodin_camera_policy.h")
# Compile-only fail-closed skeleton from noite-0621 (probe
# -ENODEV, no Makefile/Kconfig wiring): the only other file
# allowed to name mediatek,mt6899-camsys. Any new binder FAILs.
SKELETON_CAMSYS = ("drivers/media/platform/mediatek/rodin/"
                   "rodin_camera.c")
SKELETON_FORBIDDEN = (
    "v4l2_register", "media_device_register", "video_register",
    "devm_ioremap", "ioremap", "clk_get", "clk_prepare",
    "regulator_", "gpiod_", "gpio_", "request_irq",
    "request_firmware", "pm_runtime",
)


def _c_string_normalized(txt):
    """C spelling of a compatible, as the compiler sees it.

    Adjacent string literals concatenate in C, so
    .compatible = "mediatek," "seninf-core" binds seninf-core
    while a raw substring scan for the compatible saw nothing
    and passed a second driver (fail-open).  Line splices
    (phase 2) and hex/octal/universal escapes inside the
    literal spell the same string too.  Normalise all three
    and scan the result beside the raw text; comments between
    the literals are whitespace to the compiler as well.
    """
    txt = re.sub(r"\\\r?\n", "", txt)
    txt = re.sub(r"\\x([0-9a-fA-F]{1,2})(?![0-9a-fA-F])",
                 lambda m: chr(int(m.group(1), 16)), txt)
    txt = re.sub(r"\\u([0-9a-fA-F]{4})",
                 lambda m: chr(int(m.group(1), 16)), txt)
    txt = re.sub(r"\\([0-7]{1,3})",
                 lambda m: chr(int(m.group(1), 8)), txt)
    prev = None
    while prev != txt:
        prev = txt
        txt = re.sub(
            r'"(?:\s|/\*.*?\*/|//[^\n]*\n)+"', "", txt,
            flags=re.S)
    return txt


def check_drivers(root, errors):
    drivers = root / "drivers"
    if not drivers.is_dir():
        errors.append("drivers: missing (fail closed)")
        return
    for f in sorted(drivers.rglob("*")):
        if not f.is_file() or not (
                f.suffix in (".c", ".h")
                or f.name in ("Kconfig", "Makefile")):
            continue
        rel = str(f.relative_to(root))
        txt = f.read_text(encoding="utf-8", errors="strict")
        # Raw + C-normalised: concatenation/escapes must not
        # hide a binder from the census (see helper above).
        txt = txt + "\n" + _c_string_normalized(txt)
        for compat in CAMERA_DRIVER_COMPATS:
            if compat in txt and rel not in (SKELETON,
                                             SKELETON_CAMSYS):
                errors.append(
                    f"{rel}: driver binds {compat} with no "
                    "ported provider/pipeline (fail closed)")
        if "mediatek,mt6899-rodin-camera" in txt and rel != SKELETON:
            errors.append(
                f"{rel}: second binder for "
                "mediatek,mt6899-rodin-camera (fail closed)")
        # O 2o skeleton binda xiaomi,rodin-camera, mas o censo
        # so pinava a contagem dentro dele: um segundo driver
        # com esse compatible passava (fail-open lote-0376).
        if "xiaomi,rodin-camera" in txt and rel != SKELETON_CAMSYS:
            errors.append(
                f"{rel}: second binder for "
                "xiaomi,rodin-camera (fail closed)")
    try:
        skel = (root / SKELETON).read_text()
        policy = (root / SKELETON_POLICY).read_text()
    except OSError as exc:
        errors.append(f"skeleton unreadable: {exc} (fail closed)")
        return
    if skel.count("mediatek,mt6899-rodin-camera") != 1:
        errors.append("skeleton: compatible must appear exactly once")
    bad = [tok for tok in SKELETON_FORBIDDEN if tok in skel]
    if bad:
        errors.append(
            f"skeleton: hardware/registration tokens {bad} "
            "(probe must stay a refusal, fail closed)")
    if "return -ENODEV;" not in policy or "return 0" in policy:
        errors.append(
            "skeleton policy: probe result must be exactly "
            "-ENODEV with no success return (fail closed)")
    # 2o skeleton (camsys): isento do censo acima, mas nunca era
    # lido -- probe return 0 + ioremap + compatible imgsys
    # passavam. Pinar conteudo igual ao skeleton principal.
    try:
        camsys = (root / SKELETON_CAMSYS).read_text()
    except OSError as exc:
        errors.append(f"camsys skeleton unreadable: {exc} "
                      "(fail closed)")
        return
    for compat in ("mediatek,mt6899-camsys",
                   "xiaomi,rodin-camera"):
        if camsys.count(compat) != 1:
            errors.append(f"camsys skeleton: {compat} must "
                          "appear exactly once (fail closed)")
    for compat in CAMERA_DRIVER_COMPATS:
        if compat != "mediatek,mt6899-camsys" and compat in camsys:
            errors.append(f"camsys skeleton: binds {compat} "
                          "with no provider (fail closed)")
    bad = [tok for tok in SKELETON_FORBIDDEN if tok in camsys]
    if bad:
        errors.append(f"camsys skeleton: hardware/registration "
                      f"tokens {bad} (fail closed)")
    if "return -ENODEV;" not in camsys or "return 0" in camsys:
        errors.append("camsys skeleton: probe must return "
                      "-ENODEV with no success return "
                      "(fail closed)")
    # Build gate exato (noite-1035 lane06): Makefile/Kconfig do
    # skeleton nao eram lidos; obj-y extra ou default y passavam
    # com a config off. Sem flip: objeto so gated, default n.
    skel_dir = root / pathlib.Path(SKELETON).parent
    try:
        mk = (skel_dir / "Makefile").read_text()
        kc = (skel_dir / "Kconfig").read_text()
    except OSError as exc:
        errors.append(f"skeleton build files unreadable: {exc} "
                      "(fail closed)")
        return
    obj_lines = [ln.strip() for ln in mk.splitlines()
                 if re.match(r"[\w$(){}-]+\s*[-+:]?=",
                             ln.strip())]
    if obj_lines != [
            "obj-$(CONFIG_VIDEO_MT6899_RODIN_CAMERA) += "
            "rodin_camera.o"]:
        errors.append(f"skeleton Makefile: linhas obj exatas "
                      f"gated/composite: {obj_lines} (fail closed)")
    kc_code = [ln.strip() for ln in kc.splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    if kc_code.count("config VIDEO_MT6899_RODIN_CAMERA") != 1 or \
            not any(ln.startswith("tristate ") for ln in kc_code) or \
            [ln for ln in kc_code
             if ln.startswith("depends on")] != [
                "depends on VIDEO_DEV",
                "depends on MEDIA_PLATFORM_SUPPORT",
                "depends on OF"] or \
            [ln for ln in kc_code
             if ln.startswith("default")] != ["default n"] or \
            any(ln.startswith(("select", "imply"))
                for ln in kc_code):
        errors.append("skeleton Kconfig: tristate unico, depends "
                      "exatos, default n, sem select/imply "
                      "(fail closed)")
    # Guard de probe (lane18): sensor remote-endpoint, CSI-2 PHY,
    # clocks e supplies nomeados antes de qualquer registro
    # V4L2/media (os tokens proibidos acima garantem que registro
    # nenhum existe); remover o guard = grafo fantasma = FAIL.
    for tok in ("RODIN_CAMERA_MISSING_SENSOR",
                "RODIN_CAMERA_MISSING_PHY",
                "RODIN_CAMERA_MISSING_CLOCKS",
                "RODIN_CAMERA_MISSING_SUPPLIES",
                "of_graph_get_remote_endpoint",
                '"phys"', '"clocks"', '"-supply"',
                "sensor remote-endpoint", "CSI-2 PHY"):
        if tok not in skel:
            errors.append(f"skeleton guard: {tok!r} ausente "
                          "(probe sem guard sensor/PHY/provider, "
                          "fail closed)")
    for tok in ("RODIN_CAMERA_MISSING_SENSOR",
                "RODIN_CAMERA_MISSING_PHY",
                "RODIN_CAMERA_MISSING_CLOCKS",
                "RODIN_CAMERA_MISSING_SUPPLIES"):
        if tok not in policy:
            errors.append(f"skeleton policy: {tok} ausente "
                          "(mascara do guard, fail closed)")
    # Wiring compile-only (lane18): cp + inject + objeto em
    # OBJECTS + assert anti-CONFIG no defconfig; sem isto o .c
    # nunca compila e o pin not-set passa por ausencia. Checker
    # direto no mini-build exatamente 1x (sem duplicar teste).
    try:
        mini = (root / "scripts/ci/mini-build.sh").read_text()
        inject = (root / "scripts/ci/inject_mt6899_overlay.py") \
            .read_text()
    except OSError as exc:
        errors.append(f"mini-build/inject ilegivel: {exc} "
                      "(fail closed)")
        return
    for tok in ("drivers/media/platform/mediatek/"
                "mt6899-rodin-camera/rodin_camera.o",
                "mt6899-rodin-camera/rodin_camera.c",
                "mt6899-rodin-camera/rodin_camera_policy.h",
                "mt6899-rodin-camera/Makefile",
                'grep -qxF "# CONFIG_VIDEO_MT6899_RODIN_CAMERA '
                'is not set" "$DEFCONFIG"'):
        if tok not in mini:
            errors.append(f"mini-build: {tok!r} ausente "
                          "(camera sem objeto compile-only/"
                          "assert anti-CONFIG, fail closed)")
    if mini.count('python3 "$ROOT/scripts/'
                  'check-rodin-camera-disabled.py"') != 1:
        errors.append("mini-build: checker camera direto != 1x "
                      "(orfo ou duplicado, fail closed)")
    for tok in ("VIDEO_MT6899_RODIN_CAMERA",
                "obj-y += mt6899-rodin-camera/"):
        if tok not in inject:
            errors.append(f"inject: {tok!r} ausente (camera "
                          "fora do overlay, fail closed)")


def parse_cfg(text, label, errors):
    cfg = {}
    if not text.strip():
        errors.append(f"{label}: empty file")
        return cfg
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or (line.startswith("#")
                        and not OFF_RE.match(line)):
            continue
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            errors.append(f"{label}:{lineno}: malformed {line!r}")
            continue
        sym = m.group(1)
        val = m.group(2).strip() if SET_RE.match(line) else "n"
        if sym in cfg:
            errors.append(f"{label}:{lineno}: duplicate "
                          f"CONFIG_{sym}")
        if val not in ("y", "m", "n") and not re.fullmatch(
                r'"[^"]*"|-?[0-9]+|0x[0-9a-fA-F]+', val):
            errors.append(f"{label}:{lineno}: bad value "
                          f"CONFIG_{sym}={val!r}")
        cfg[sym] = val
    return cfg


def check_cfg(text, label, errors, explicit=False):
    cfg = parse_cfg(text, label, errors)
    for sym in sorted(HARD_OFF):
        if cfg.get(sym) in ("y", "m"):
            errors.append(f"{label}: CONFIG_{sym}={cfg[sym]} "
                          "media/camera on without driver/"
                          "pipeline (HW=0)")
    for sym, val in sorted(cfg.items()):
        if val in ("y", "m") and sym not in HARD_OFF and \
                FAMILY_RE.match(sym):
            errors.append(f"{label}: CONFIG_{sym}={val} media/"
                          "camera family enabled (fail closed)")
    if explicit:
        for sym in sorted(EXPLICIT_OFF):
            if cfg.get(sym) != "n":
                errors.append(f"{label}: CONFIG_{sym} must be "
                              "explicit 'is not set'")
    return cfg


def check(root):
    errors = []
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    cfg_dir = root / "arch/arm64/configs"
    try:
        check_camera_dtsi((dts_dir / "mt6899-camera.dtsi")
                          .read_text(), errors)
        check_board_dts(dts_dir, errors)
        check_drivers(root, errors)
        # Every fragment is a merge input: media resurrected in
        # any rodin-73-*.config is the same flip as in defconfig.
        frags = sorted(cfg_dir.glob("*.config"))
        if not frags:
            errors.append("configs: no *.config fragment found "
                          "(fail closed)")
        check_cfg((cfg_dir / "rodin_defconfig").read_text(),
                  "rodin_defconfig", errors, explicit=True)
        for frag in frags:
            check_cfg(frag.read_text(), frag.name, errors,
                      explicit=frag.name in (
                          "rodin-73-camera.config",
                          "seed-off.config"))
        for req in ("rodin-73-camera.config", "seed-off.config"):
            if req not in {f.name for f in frags}:
                errors.append(f"configs: {req} missing "
                              "(fail closed)")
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
    print("PASS: seninf/camisp/cam-raw disabled, no imgsensor "
          "node, media/camsys/vcodec config off (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv))
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL: entrada ilegivel/nao-UTF8 (fail-closed): {exc}")
        sys.exit(1)
