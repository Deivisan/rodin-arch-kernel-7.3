#!/usr/bin/env python3
# Fail closed: MT6899 SCP + sensorhub on rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  scp@1c400000 (mediatek,mt6899-scp) and the
# reg-less sensorhub node (mediatek,mt6899-sensorhub) in
# mt6899-scp-sensorhub.dtsi must stay status = "disabled", with no
# provider wiring, until the whole tinysys contract is ported and
# measured: firmware load address/format, IPI ids + shared buffer,
# mbox0-4 layout, watchdog/reset, clocks, scpsys power domain,
# reserved-memory carveouts (sram 0x240000 / dram 0x200000) and the
# hf_manager sensor path behind the SCP.  None of that exists in
# 7.3: the driver data probe validates shape and refuses -ENODEV,
# host_to_scp_reg/ipi_buf_offset are 0 (unproven), and there is no
# AP-side sensor node.  A one-line flip, provider prop, config
# enable or hardware call must not half-probe the coprocessor.
#
# The old check-scp-mt6899.sh never looked at DTS/configs beyond
# one fragment, stripped /*... to end-of-line (so /*x*/ writel
# passed), and banned only a fixed call list in the .c.  This
# checker is the gate; the .sh DTB check stays as a second layer.
#
# Usage: check-rodin-scp-sensorhub.py [tree-root]
# Exit 0 = PASS (fail-closed state intact), 1 = FAIL with reasons.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi"
SENSORS = "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
C = "drivers/remoteproc/mtk_scp_mt6899.c"
H = "drivers/remoteproc/mtk_scp_mt6899.h"
KCONFIG = "drivers/remoteproc/Kconfig.mt6899-scp"
MAKEFILE = "drivers/remoteproc/Makefile.mt6899-scp"
# IIO skeleton (lane09): compatible orfao mediatek,mt6899-rodin-
# sensors -- sem binding, sem no DTS, sem pin em config alguma;
# este checker nunca lia drivers/iio/sensors/* nem o header da
# decisao de probe (caca8/04: flip passava rc=0, provado). 
IIO_C = "drivers/iio/sensors/rodin-mt6899-sensors.c"
IIO_KCONFIG = "drivers/iio/sensors/Kconfig.fragment"
IIO_MAKEFILE = "drivers/iio/sensors/Makefile.fragment"
FAILCLOSED_H = "include/rodin/failclosed_probe.h"
CFG_DIR = "arch/arm64/configs"
FRAG = f"{CFG_DIR}/rodin-73-scp-sensorhub.config"
FRAG_DRV = f"{CFG_DIR}/rodin-73-scp-driver.config"
# Power fonte-unica seed is the second (and only other) mirror of
# MTK_SCP_MT6899=m; lane1919: checker orphaned out of CI drifted
# against it and failed the real tree undetected.
FRAG_POWER = f"{CFG_DIR}/rodin-73-power-fonte-unica.config"
SCP_M_MIRRORS = [FRAG_DRV, FRAG_POWER]

# Vendor-measured (stage16 0038/0039/0097): reg triples, IRQs.
REGS = [(0x1C400000, 0x340000), (0x1CB24000, 0x1000),
        (0x1CB21000, 0x1000)]
REG_NAMES = ["sram", "cfg", "clk"]
IRQS = list(range(835, 842))
IRQ_NAMES = ["ipc0", "ipc1", "mbox0", "mbox1", "mbox2", "mbox3",
             "mbox4"]
DEFINES = {
    "MT6899_SCP_SRAM_BASE": 0x1C400000, "MT6899_SCP_SRAM_SIZE":
    0x340000, "MT6899_SCP_CFG_BASE": 0x1CB24000,
    "MT6899_SCP_CLK_BASE": 0x1CB21000, "MT6899_SCP_REG_SIZE":
    0x1000, "MT6899_SCP_IRQ_FIRST": 835, "MT6899_SCP_IRQ_LAST": 841,
    "MT6899_SCP_NUM_IRQS": 7, "MT6899_SCP_NUM_MBOX": 5,
    "MT6899_SCP_CORE_NUMS": 1, "MT6899_SCP_TWOHART": 1,
    "MT6899_SCP_FW_SRAM_SIZE": 0x240000,
    "MT6899_SCP_FW_DRAM_SIZE": 0x200000,
}
# Provider wiring on either node = flip before the tinysys port.
PROVIDERS = ["clocks", "clock-names", "power-domains", "resets",
             "reset-names", "memory-region", "firmware-name",
             "mboxes", "mbox-names", "dmas", "dma-names", "iommus",
             "interconnects", "pinctrl-0", "pinctrl-names",
             "wakeup-source", "mediatek,scp-clk", "regulator",
             "vcore-supply", "sram-supply"]
# Symbols that may never be =y/=m anywhere (driver-data =m is the
# exception, mirrored exactly in SCP_M_MIRRORS).  Lane1919 furo:
# IIO was only pin-off in FRAG, never a flip symbol, so CONFIG_IIO=y
# (or the LSM6DSX/MAGN drivers for the SCP-behind sensors, or the
# foreign CROS_EC sensor path) in any other fragment/defconfig
# passed this checker -- proven by mutation on 7f75f7f.
# MAILBOX e framework generico =y no defconfig, sem cliente/
# canal nao atua; flip e o cliente tinysys (IPI/SCP). SCP driver
# agora OFF em tudo (lote 1874-1929), nao mais =m espelhado.
FLIP_SYMBOLS = ["MTK_SCP", "MTK_SCP_MT6899", "REMOTEPROC",
                "REMOTEPROC_CDEV", "MTK_TINYSYS_IPI", "MTK_SCP_IPI",
                "HF_MANAGER", "MTK_SENSORHUB", "SENSORHUB",
                "IIO", "IIO_BUFFER", "IIO_KFIFO_BUF",
                "IIO_ST_LSM6DSX", "IIO_ST_LSM6DSX_I2C",
                "IIO_ST_LSM6DSX_SPI", "IIO_ST_LSM6DSX_I3C",
                "QMC6308", "TSL2772", "IIO_ST_MAGN_3AXIS",
                "IIO_CROS_EC_SENSORS", "IIO_CROS_EC_SENSORS_CORE",
                "IIO_CROS_EC_LIGHT_PROX", "IIO_CROS_EC_BARO",
                # Skeleton IIO rodin: pin-off no FRAG/defconfig mas
                # fora da lista, =y noutro fragmento passava (0453/07).
                # Camada sensorhub idem (lane4-1941: =y no FRAG
                # passava aqui, so o gate checker pegava).
                "RODIN_MT6899_SENSORS", "RODIN_MT6899_SENSORHUB"]
PINNED_OFF = [("REMOTEPROC", FRAG), ("REMOTEPROC_CDEV", FRAG),
              ("MTK_SCP_MT6899", FRAG), ("IIO", FRAG),
              ("IIO_BUFFER", FRAG), ("IIO_KFIFO_BUF", FRAG),
              ("IIO_ST_LSM6DSX", FRAG), ("IIO_ST_LSM6DSX_I2C", FRAG),
              ("IIO_ST_LSM6DSX_SPI", FRAG), ("IIO_ST_LSM6DSX_I3C", FRAG),
              ("QMC6308", FRAG), ("TSL2772", FRAG),
              ("RODIN_MT6899_SENSORS", FRAG),
              ("RODIN_MT6899_SENSORS",
               f"{CFG_DIR}/rodin_defconfig"),
              ("MTK_SCP", FRAG_DRV), ("MTK_SCP_MT6899", FRAG_DRV)]
BANNED = re.compile(
    r"\b(?:__raw_\w+|writel\w*|readl\w*|writeq\w*|readq\w*|"
    r"ioremap\w*|devm_ioremap\w*|of_iomap|request_firmware\w*|"
    r"firmware_request\w*|clk_\w+|reset_control\w*|pm_runtime\w*|"
    r"regulator_\w+|mbox_\w+|rproc_\w+|scp_ipi\w*|ipi_\w+|"
    r"of_platform_populate|platform_get_resource\w*|"
    r"devm_platform_ioremap\w*|dma_\w+|request_irq\w*|"
    r"devm_request_irq\w*|wakeup_source_\w+)\s*\(")


def strip_comments(text):
    """Remove /* */ and // comments, preserving string literals."""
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


def strip_strings(text):
    """Empty every string/char literal, keeping the quotes.

    Decoy tokens inside "..." (e.g. (void)"return -ENODEV;")
    must not count as code: substring needles and return scans
    run on this, never on the raw body (produtividade-1941
    lane4: probe/decide/IIO-call decoys all passed rc=0)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] in "\"'":
            q, j = text[i], i + 1
            while j < n and text[j] != q:
                j += 2 if text[j] == "\\" else 1
            out.append(q + q)
            i = j + 1
        else:
            out.append(text[i])
            i += 1
    return "".join(out)


def blocks(text, header_re):
    """Bodies of every block whose header matches header_re.

    Brace matching is string-aware: a "}" inside a literal
    (dev_info(dev, "}")) used to truncate the extracted probe
    body and hide a real `return 0;` after it (rc=0, lane4)."""
    res = []
    for m in re.finditer(header_re, text):
        j = text.find("{", m.start())
        depth, i, quote = 0, j, None
        while i < len(text):
            ch = text[i]
            if quote:
                if ch == "\\":
                    i += 1
                elif ch == quote:
                    quote = None
            elif ch in "\"'":
                quote = ch
            elif ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    res.append(text[j + 1:i])
                    break
            i += 1
    return res


def returns_of(body):
    """Every return statement, string literals emptied first."""
    return [" ".join(r.split()) for r in re.findall(
        r"\breturn\b[^;]*;", strip_strings(body))]


def _depth0(body):
    """(statements, child headers) at depth 0, string-aware.

    ; { } inside a string literal are data, not syntax: they
    must not split a statement, fake a child node or hide one."""
    stmts, headers, depth, cur, i, quote = [], [], 0, "", 0, None
    while i < len(body):
        ch = body[i]
        if quote:
            if depth == 0:
                cur += ch
                if ch == "\\" and i + 1 < len(body):
                    cur += body[i + 1]
            if ch == "\\":
                i += 1
            elif ch == quote:
                quote = None
        elif ch == '"':
            quote = ch
            if depth == 0:
                cur += ch
        elif ch == "{":
            if depth == 0:
                headers.append(" ".join(cur.split()))
                cur = ""
            depth += 1
        elif ch == "}":
            depth -= 1
            cur = ""
        elif depth == 0:
            cur += ch
            if ch == ";":
                stmts.append(cur)
                cur = ""
        i += 1
    return stmts, headers


def top_props(body):
    """Property names at depth 0 of a node body (children excluded)."""
    props = []
    for stmt in _depth0(body)[0]:
        m = re.match(r"\s*([#\w,.-]+)\s*(?:=|;)", stmt)
        if m:
            props.append(m.group(1))
    return props


def child_headers(body):
    """Headers of direct child nodes (depth-0 `... {` openings)."""
    return _depth0(body)[1]


def top_status(body):
    """status values at depth 0 only (children excluded).

    Anchored per statement: a decoy `foo-status = "disabled";`
    or `mediatek,status = ...` is not the status property and
    must not satisfy the disabled pin (lane4: both passed rc=0
    with no real status, i.e. node defaults to okay)."""
    vals = []
    for stmt in _depth0(body)[0]:
        m = re.match(r'\s*status\s*=\s*"([^"]*)"', stmt)
        if m:
            vals.append(m.group(1))
    return vals


def compatibles(text):
    """Every string of every compatible = "a", "b"; (fallbacks too)."""
    out = []
    for m in re.finditer(r'compatible\s*=\s*([^;]+);', text):
        out += re.findall(r'"([^"]+)"', m.group(1))
    return out


def check_node(body, label, errors):
    sts = top_status(body)
    if sts != ["disabled"]:
        errors.append(f"{label}: status {sts}, want exactly "
                      f'["disabled"]')
    if "/delete-" in body:
        errors.append(f"{label}: /delete-* is a flip")
    for p in top_props(body):
        if p in PROVIDERS or p.startswith("pinctrl-"):
            errors.append(f"{label}: provider prop {p} before "
                          "tinysys port")


def main():
    root = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else \
        pathlib.Path(__file__).resolve().parents[1]
    errors = []

    def read(rel):
        p = root / rel
        if not p.is_file():
            errors.append(f"missing file: {rel}")
            return ""
        return p.read_text()

    dtsi = strip_comments(read(DTSI))
    sensors = strip_comments(read(SENSORS))
    rodin = strip_comments(read(RODIN))
    c = strip_comments(read(C))
    h = strip_comments(read(H))
    kconfig = read(KCONFIG)
    makefile = read(MAKEFILE)
    iio_c = strip_comments(read(IIO_C))
    iio_kconfig = read(IIO_KCONFIG)
    iio_makefile = read(IIO_MAKEFILE)
    failclosed_h = strip_comments(read(FAILCLOSED_H))

    # --- DTS nodes: exactly one scp + one sensorhub, disabled ---
    scp = blocks(dtsi, r"\bscp\s*:\s*scp@1c400000\s*\{")
    hub = blocks(dtsi, r"\bsensorhub\s*:\s*sensorhub\s*\{")
    if len(scp) != 1:
        errors.append(f"dtsi: {len(scp)} scp nodes, want 1")
    if len(hub) != 1:
        errors.append(f"dtsi: {len(hub)} sensorhub nodes, want 1")
    if scp:
        b = scp[0]
        check_node(b, "scp", errors)
        # Allowlist (vigia-1833 lane7): a denylist PROVIDERS
        # deixava passar rc=0 fallback compatible
        # "mediatek,scp", mediatek,ipi-id, #mbox-cells,
        # interrupts-extended e reg-names duplicado (provado
        # por mutacao em 5ba6784). No reservado so tem as
        # props auditadas, exatamente uma vez, nesta ordem;
        # qualquer prop nova exige port medido + revisar aqui.
        want_props = ["compatible", "reg", "reg-names",
                      "interrupts", "interrupt-names",
                      "mediatek,core-nums", "mediatek,twohart",
                      "mediatek,mbox-count", "status"]
        if top_props(b) != want_props:
            errors.append(f"scp: props {top_props(b)}, want "
                          f"exactly {want_props} (allowlist, "
                          "sem IPI/#mbox-cells/fallback)")
        if compatibles(b) != ["mediatek,mt6899-scp"]:
            errors.append(f"scp: compatible "
                          f"{compatibles(b)}, want exactly "
                          "['mediatek,mt6899-scp'] (sem fallback)")
        regs = [(int(a, 0), int(s, 0)) for a, s in re.findall(
            r"<0x0\s+(0x[0-9a-fA-F]+)\s+0x0\s+(0x[0-9a-fA-F]+)>", b)]
        if regs != REGS:
            errors.append(f"scp: reg {regs}, want {REGS}")
        names = re.findall(r'reg-names\s*=\s*([^;]+);', b)
        if not names or re.findall(r'"([^"]+)"', names[0]) != REG_NAMES:
            errors.append("scp: reg-names drift")
        irqs = [int(x) for x in re.findall(
            r"GIC_SPI\s+(\d+)\s+IRQ_TYPE_LEVEL_HIGH", b)]
        if irqs != IRQS:
            errors.append(f"scp: interrupts {irqs}, want {IRQS}")
        inames = re.findall(r'interrupt-names\s*=\s*([^;]+);', b)
        if not inames or re.findall(r'"([^"]+)"', inames[0]) != IRQ_NAMES:
            errors.append("scp: interrupt-names drift")
        for prop, want in [("mediatek,core-nums", 1),
                           ("mediatek,twohart", 1),
                           ("mediatek,mbox-count", 5)]:
            m = re.search(rf"{re.escape(prop)}\s*=\s*<\s*(\d+)\s*>", b)
            if not m or int(m.group(1)) != want:
                errors.append(f"scp: {prop} drift, want <{want}>")
        if "{" in b:
            errors.append("scp: unexpected child node")
    if hub:
        b = hub[0]
        check_node(b, "sensorhub", errors)
        if compatibles(b) != ["mediatek,mt6899-sensorhub"]:
            errors.append(f"sensorhub: compatible "
                          f"{compatibles(b)}, want exactly "
                          "['mediatek,mt6899-sensorhub'] "
                          "(sem fallback)")
        # Reg-less on purpose: no AP reg is proven for hf_manager.
        for p in top_props(b):
            if p not in ("compatible", "status"):
                errors.append(f"sensorhub: unexpected prop {p} "
                              "(reg-less reserved node)")
        if "{" in b:
            errors.append("sensorhub: unexpected child node")

    # --- sensors.dtsi: AP pin mirror (lane1919: scl/sda gpio-ids
    # had no mirror in any checker; drift passed silently).  Pins
    # are vendor-measured; reset/pinctrl wiring stays out until the
    # pinctrl lane ports its provider.
    for prop, want in (("scl-gpio-id", 159), ("sda-gpio-id", 160)):
        vals = [int(x) for x in re.findall(
            rf"\b{prop}\s*=\s*<\s*(\d+)\s*>", sensors)]
        if vals != [want]:
            errors.append(f"sensors: {prop} {vals}, want [{want}] "
                          "(pin mirror drift)")
    for prop in ("reset-gpios", "reset-gpio"):
        if re.search(rf"\b{prop}\s*=", sensors):
            errors.append(f"sensors: {prop} wiring before "
                          "pinctrl port")
    if re.search(r"\bpinctrl-\d+\s*=", sensors):
        errors.append("sensors: pinctrl wiring before pinctrl port")

    # --- sensors.dtsi inventory (0453/07 furo provado rc=0): so
    # pin mirror era checado; flip i2c11/led/irtx p/ okay, no AP
    # accel/gyro/light/prox inventado sob i2c11 e override no
    # rodin.dts passavam. Sensores reais estao atras do SCP: o
    # inventario AP e exatamente estes 3 nos, todos disabled
    # (bindings ja sao status const disabled; gate e este).
    allowed = {"mediatek,mt6989-i2c": 1, "awinic,aw21024_led": 1,
               "mediatek,irtx-pwm": 1}
    # noite-0829/08 furo provado rc=0: inventory read only the
    # first compatible string and never child nodes, so an inline
    # accel@30 child (duplicate i2c addr, no compatible), a
    # fallback "st,lsm6dsvq" second string, a child inside
    # irtx-pwm, an AP accel node appended to rodin.dts and
    # dropping the sensors include all passed.  Count every
    # fallback string, pin the child inventory + bus identity,
    # and scan rodin.dts for the SCP-behind sensor compatibles.
    got = {}
    for comp in compatibles(sensors):
        got[comp] = got.get(comp, 0) + 1
    if got != allowed:
        errors.append(f"sensors: compatible inventory {got}, "
                      f"want exactly {allowed} (no AP sensor node "
                      "before SCP/sensorhub port)")
    if re.search(r"&\w+\s*\{", sensors):
        errors.append("sensors: &label override in fragment is "
                      "a flip shape")
    for label, header in (
            ("i2c11", r"\bi2c11\s*:\s*i2c@11281000\s*\{"),
            ("aw21024_led", r"\baw21024_led\s*:\s*led@30\s*\{"),
            ("irtx_pwm", r"\birtx_pwm\s*:\s*irtx-pwm\s*\{")):
        found = blocks(sensors, header)
        if len(found) != 1:
            errors.append(f"sensors {label}: {len(found)} nodes, "
                          "want exactly 1")
            continue
        b = found[0]
        if top_status(b) != ["disabled"]:
            errors.append(f"sensors {label}: status "
                          f"{top_status(b)}, want exactly "
                          '["disabled"]')
        if "/delete-" in b:
            errors.append(f"sensors {label}: /delete-* is a flip")
        for prop in top_props(b):
            if prop in PROVIDERS or prop.startswith("pinctrl-"):
                errors.append(f"sensors {label}: provider prop "
                              f"{prop} before provider port")
    # Child inventory + bus identity: i2c11 has exactly the
    # led@30 child (a second child is a duplicate-addr or
    # invented AP sensor, compatible or not); led/irtx are leaves.
    want_children = {"i2c11": ["aw21024_led: led@30"],
                     "aw21024_led": [], "irtx_pwm": []}
    for label, header in (
            ("i2c11", r"\bi2c11\s*:\s*i2c@11281000\s*\{"),
            ("aw21024_led", r"\baw21024_led\s*:\s*led@30\s*\{"),
            ("irtx_pwm", r"\birtx_pwm\s*:\s*irtx-pwm\s*\{")):
        found = blocks(sensors, header)
        if len(found) == 1 and \
                child_headers(found[0]) != want_children[label]:
            errors.append(f"sensors {label}: children "
                          f"{child_headers(found[0])}, want "
                          f"{want_children[label]} (no AP sensor "
                          "child before SCP/sensorhub port)")
    led = blocks(sensors, r"\baw21024_led\s*:\s*led@30\s*\{")
    if led:
        regs = [int(x, 0) for x in re.findall(
            r"\breg\s*=\s*<\s*(0x[0-9a-fA-F]+|\d+)\s*>", led[0])]
        if regs != [0x30]:
            errors.append(f"sensors aw21024_led: reg {regs}, "
                          "want [0x30] (unit-address mirror)")
    bus = blocks(sensors, r"\bi2c11\s*:\s*i2c@11281000\s*\{")
    if bus:
        irqs = [int(x) for x in re.findall(
            r"GIC_SPI\s+(\d+)\s+IRQ_TYPE_LEVEL_HIGH", bus[0])]
        if irqs != [575]:
            errors.append(f"sensors i2c11: interrupts {irqs}, "
                          "want [575] (vendor mirror)")
        if "0x11281000" not in bus[0] or "0x11300c80" not in bus[0]:
            errors.append("sensors i2c11: reg drift, want "
                          "0x11281000 + 0x11300c80")
    if rodin.count('#include "mt6899-sensors.dtsi"') != 1:
        errors.append("rodin: sensors include count != 1")
    # SCP-behind sensors must not reappear as AP nodes in the
    # board file (any fallback position), nor duplicate the
    # three fragment compatibles there.
    banned_rodin = {"awinic,aw21024_led", "mediatek,irtx-pwm",
                    "mediatek,mt6989-i2c"}
    for comp in compatibles(rodin):
        low = comp.lower()
        if comp in banned_rodin or any(
                k in low for k in ("lsm6", "qmc6308", "tsl2522",
                                   "tsl2772", "sensorhub",
                                   "mt6899-scp")):
            errors.append(f"rodin: AP sensor compatible {comp} "
                          "before SCP/sensorhub port")
    # rodin.dts: override destes labels so pode re-fixar disabled.
    for label in ("i2c11", "aw21024_led", "irtx_pwm"):
        for b in blocks(rodin, rf"&{label}\s*\{{"):
            if top_status(b) != ["disabled"] or \
                    [x for x in top_props(b) if x != "status"] or \
                    "{" in b:
                errors.append(f"rodin &{label}: override may "
                              "only pin status disabled")
    # No AP inventado p/ sensor atras do SCP: compatible orfao do
    # esqueleto IIO (sem binding), sensorhub fora do dtsi proprio,
    # wakeup/mount-matrix sem driver+posicao medidos = flip.
    for bad in ("mediatek,mt6899-rodin-sensors",
                "mediatek,mt6899-sensorhub", "wakeup-source",
                "mount-matrix", "accel-mount-matrix",
                "gyro-mount-matrix", "mag-mount-matrix"):
        if bad in sensors:
            errors.append(f"sensors: {bad} sem binding/driver "
                          "medido (no AP orfao)")

    # --- rodin.dts: include once; redundant disabled mirror for
    # both nodes is mandatory (dtsi header promises it; lane1919
    # found it missing, so a fragment flip had no board mirror).
    if rodin.count('#include "mt6899-scp-sensorhub.dtsi"') != 1:
        errors.append("rodin: scp-sensorhub include count != 1")
    for label in ("scp", "sensorhub"):
        mirrors = blocks(rodin, rf"&{label}\s*\{{")
        if len(mirrors) != 1:
            errors.append(f"rodin &{label}: {len(mirrors)} status "
                          "mirrors, want exactly 1")
        for b in mirrors:
            check_node(b, f"rodin &{label}", errors)
            extra = [p for p in top_props(b) if p != "status"]
            if extra or "{" in b:
                errors.append(f"rodin &{label}: override may only "
                              f"pin status, got {extra}")
        if re.search(rf"\b{label}\s*:\s*{label}[@\s{{]", rodin):
            errors.append(f"rodin: duplicate {label} node definition")
    if "/delete-node/" in rodin and re.search(
            r"/delete-node/\s*&?(scp|sensorhub)", rodin):
        errors.append("rodin: /delete-node of scp/sensorhub")

    # --- driver data: defines, unproven fields 0, refuse probe --
    for name, want in DEFINES.items():
        m = re.search(rf"#define {name}\s+(0x[0-9a-fA-F]+|\d+)U", h)
        if not m or int(m.group(1), 0) != want:
            errors.append(f"h: {name} drift, want {want:#x}")
    if DEFINES["MT6899_SCP_FW_SRAM_SIZE"] > \
            DEFINES["MT6899_SCP_SRAM_SIZE"]:
        errors.append("h: fw sram exceeds sram window")
    for field in ("host_to_scp_reg", "ipi_buf_offset"):
        vals = re.findall(rf"\.{field}\s*=\s*([^,]+),", c)
        if vals != ["0"]:
            errors.append(f"c: {field} {vals}, want exactly [0] "
                          "(unproven, must stay unset)")
    if '"mediatek,mt6899-scp"' not in c:
        errors.append("c: compatible drift")
    if re.search(r'\.compatible\s*=\s*"mediatek,mt6899-sensorhub"',
                 c):
        errors.append("c: sensorhub must not bind before hf port")
    # Return inventory, strings emptied (lane4 decoys rc=0):
    # substring "return -ENODEV;" counted inside a string
    # literal while the probe really returned x=0, and a "}"
    # literal truncated the body hiding `return 0;`.  Only
    # dev_err_probe(ret) under if(ret) + final -ENODEV may
    # return, and ret comes only from validate().
    probe = blocks(c, r"mt6899_scp_probe\s*\([^)]*\)\s*\{")
    if len(probe) != 1:
        errors.append("c: probe count drift, want exactly 1")
    else:
        body = strip_strings(probe[0])
        rets = returns_of(probe[0])
        assigns = [" ".join(a.split()) for a in re.findall(
            r"(?m)^\s*(?:int\s+)?ret\s*=[^=][^;]*;", body)]
        if len(rets) != 2 or not rets[0].startswith(
                "return dev_err_probe(&pdev->dev, ret,") or \
                rets[1] != "return -ENODEV;":
            errors.append(f"c: probe returns {rets}, want only "
                          "dev_err_probe(ret) + return -ENODEV "
                          "(decoy em string nao conta)")
        if assigns != ["ret = mt6899_scp_validate(&pdev->dev, "
                        "data);"] or "if (ret)" not in body or \
                re.search(r"\bret\s*(?:\+\+|--|\+=|-=|\*=)", body):
            errors.append("c: probe ret must come only from "
                          "validate() under if (ret)")
    # validate(): shape audit may not short-circuit to success;
    # -ENODEV exactly once, 0 only as the last return (lane4:
    # early `return 0;` bypassed the audit, rc=0).
    validate = blocks(c, r"mt6899_scp_validate\s*\([^)]*\)\s*\{")
    if len(validate) != 1:
        errors.append("c: validate count drift, want exactly 1")
    else:
        rets = returns_of(validate[0])
        if not rets or rets[-1] != "return 0;" or \
                rets.count("return 0;") != 1 or \
                rets.count("return -ENODEV;") != 1 or \
                any(r not in ("return -EINVAL;", "return -ENODEV;",
                              "return 0;") for r in rets):
            errors.append(f"c: validate returns {rets}, want "
                          "-EINVAL/-ENODEV only + final return 0")
    # Lote B: auditoria read-only de shape no validate() le
    # base/size via platform_get_resource (sem ioremap: segue
    # banido) e o shape_gate confere os 3 regs exatos antes do
    # -ENODEV. So essa chamada exata, 1x, e permitida; qualquer
    # outra platform_get_resource* (byname, 2a chamada, indice
    # fora do loop auditado) continua banned call.
    # platform_resource_count nao existe no 7.3 (ci-build 529ef39):
    # a contagem auditada e o while sobre platform_get_resource.
    audited = re.findall(
        r"struct resource \*r = platform_get_resource\(pdev,\s*"
        r"IORESOURCE_MEM, i\);", c)
    counted = re.findall(
        r"while \(platform_get_resource\(pdev, IORESOURCE_MEM,\s*"
        r"shape\.num_regs\)\)\s*shape\.num_regs\+\+;", c)
    if "platform_resource_count" in c:
        errors.append("c: platform_resource_count nao existe no 7.3")
    for needle in ("shape.num_regs++;",
                   "shape.base[i] = r->start;",
                   "shape.size[i] = resource_size(r);",
                   "if (mt6899_scp_shape_gate(&shape))"):
        if c.count(needle) != 1:
            errors.append(f"c: auditoria shape sem {needle!r} "
                          "exatamente 1x (lote B)")
    if len(audited) != 1 or len(counted) != 1:
        errors.append(f"c: platform_get_resource auditado "
                      f"{len(audited)}+{len(counted)}x, want 1+1x")
    for rel, text in ((C, c), (H, h)):
        for m in BANNED.finditer(text):
            if rel == C and m.group(0).startswith(
                    "platform_get_resource") and len(audited) == 1 \
                    and len(counted) == 1 \
                    and text.count("platform_get_resource") == 2:
                continue
            errors.append(f"{rel}: banned call {m.group(0)} "
                          "in fail-closed driver data")

    # --- Kconfig/Makefile fragments ---
    if not re.search(r"^config MTK_SCP_MT6899$", kconfig, re.M):
        errors.append("kconfig: MTK_SCP_MT6899 missing")
    if not re.search(r"^\s*tristate\b", kconfig, re.M):
        errors.append("kconfig: must stay tristate")
    if re.search(r"^\s*default\s+[ym]\b", kconfig, re.M):
        errors.append("kconfig: default y/m is a flip")
    if re.search(r"^\s*select\s+(REMOTEPROC|MAILBOX)\b",
                 kconfig, re.M):
        errors.append("kconfig: select REMOTEPROC/MAILBOX is a flip")
    objs = [ln.strip() for ln in makefile.splitlines()
            if ln.strip().startswith("obj-")]
    if objs != ["obj-$(CONFIG_MTK_SCP_MT6899) += mtk_scp_mt6899.o"]:
        errors.append(f"makefile: obj lines {objs}, want only "
                      "obj-$(CONFIG_MTK_SCP_MT6899)")

    # --- esqueleto IIO local: fail-closed ou nada ---
    if iio_c.count('"mediatek,mt6899-rodin-sensors"') != 1:
        errors.append("iio: compatible orfao drift (sem binding, "
                      "sem no DTS: exatamente 1 match)")
    for m in BANNED.finditer(iio_c):
        errors.append(f"{IIO_C}: banned call {m.group(0)} "
                      "in fail-closed skeleton")
    if "rodin_sensors_probe_decide(enabled, foreign, false, false)" \
            not in strip_strings(iio_c):
        errors.append("iio: probe must decide with gates closed")
    # Forma DT exata tambem no orfao: scan + foreign so de
    # !shape_ok; forjar foreign=false aceitaria prop inventada.
    if "rodin_dt_shape_scan(" not in iio_c or \
            iio_c.count("foreign = !shape_ok;") != 1:
        errors.append("iio: forma DT exata ausente/forjavel")
    # Probe IIO: inventario de retorno (furo reposicao-1126/03:
    # "if (enabled) return 0;" antes do decide passava invisivel,
    # pois so o probe SCP e o decide() tinham guarda de return 0).
    # Unico retorno permitido: "return ret;", com ret atribuido
    # uma unica vez (pelo decide de gates fechados acima).
    iio_probe = blocks(iio_c, r"rodin_sensors_probe\s*\([^)]*\)\s*\{")
    if len(iio_probe) != 1:
        errors.append("iio: probe count drift, want exactly 1")
    else:
        # Strings emptied + RHS pinned (lane4 rc=0): the
        # decide() call inside a string literal counted while
        # ret was really assigned 0.
        returns = returns_of(iio_probe[0])
        assigns = [" ".join(a.split()) for a in re.findall(
            r"(?m)^\s*(?:int\s+)?ret\s*=[^=][^;]*;",
            strip_strings(iio_probe[0]))]
        if returns != ["return ret;"] or assigns != [
                "int ret = rodin_sensors_probe_decide(enabled, "
                "foreign, false, false);"]:
            errors.append(
                f"iio: probe returns {returns} assigns={assigns}, "
                "want only 'return ret;' from decide() "
                "(return 0/ret=0/decoy em string is a flip)")
    decide = blocks(failclosed_h,
                    r"rodin_sensors_probe_decide\s*\([^)]*\)\s*\{")
    if len(decide) != 1 or returns_of(decide[0]) != \
            ["return -EINVAL;", "return -ENODEV;"]:
        errors.append("failclosed.h: sensors decide must refuse "
                      "foreign -EINVAL / forma exata -ENODEV "
                      "(decoy em string nao conta)")
    if not re.search(r"^config RODIN_MT6899_SENSORS$",
                     iio_kconfig, re.M):
        errors.append("iio kconfig: RODIN_MT6899_SENSORS missing")
    if not re.search(r"^\s*depends on IIO\b", iio_kconfig, re.M):
        errors.append("iio kconfig: sem depends on IIO o "
                      "esqueleto arma com IIO off")
    if not re.search(r"^\s*default n$", iio_kconfig, re.M) or \
            re.search(r"^\s*default\s+[ym]\b", iio_kconfig, re.M):
        errors.append("iio kconfig: must stay default n")
    iio_objs = [ln.strip() for ln in iio_makefile.splitlines()
                if ln.strip().startswith("obj-")]
    if iio_objs != ["obj-$(CONFIG_RODIN_MT6899_SENSORS) += "
                    # Makefile.fragment injeta em drivers/iio/Makefile,
                    # obj leva prefixo sensors/ (mini-build.sh:427);
                    # sem prefixo o pristino real reprovava.
                    "sensors/rodin-mt6899-sensors.o"]:
        errors.append(f"iio makefile: obj lines {iio_objs}")

    # --- configs: scan every fragment + defconfig ---
    cfg_files = sorted((root / CFG_DIR).glob("*.config")) + \
        [root / CFG_DIR / "rodin_defconfig"]
    seen_m = {pathlib.Path(r).name: 0 for r in SCP_M_MIRRORS}
    for p in cfg_files:
        if not p.is_file():
            errors.append(f"missing config: {p.name}")
            continue
        for ln in p.read_text().splitlines():
            m = re.match(r"CONFIG_([A-Z0-9_]+)=([ym])$", ln.strip())
            if not m:
                continue
            sym, val = m.groups()
            if sym in FLIP_SYMBOLS:
                errors.append(f"{p.name}: CONFIG_{sym}={val} is a "
                              "flip before tinysys port")
    for sym, rel in PINNED_OFF:
        if f"# CONFIG_{sym} is not set" not in read(rel):
            errors.append(f"{rel}: CONFIG_{sym} must pin off")

    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("check-rodin-scp-sensorhub: PASS (scp+sensorhub "
          "disabled, no providers, probe refuses -ENODEV, "
          "NAO-FLASHABLE HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
