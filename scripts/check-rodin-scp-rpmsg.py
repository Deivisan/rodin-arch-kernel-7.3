#!/usr/bin/env python3
# Fail closed: MT6899 SCP mailbox + rpmsg on rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  Gap closed (noite-0650 lane08): the SCP
# node (mbox0-4 IRQs) and sensorhub were described disabled,
# but the tinysys mailbox provider and any rpmsg transport had
# no node, no binding and no checker -- an rpmsg node could
# flip to status = "okay" with no mailbox channel (mboxes) and
# no reserved-memory carveout (memory-region) behind it, and
# CONFIG_RPMSG / CONFIG_RPMSG_QCOM_GLINK were pinned off in
# rodin_defconfig + seed-off.config yet absent from the
# fonte-unica canon (family("RPMSG") was None: only the RPMSG_
# prefix was classified), so =y passed --effective green.
# ADSP/SSPM have no proven AP reg/IRQ in the audited facts and
# MTK_ADSP_MBOX/IPC stay off; no node is invented for them.
#
# Rules: scp-mailbox/scp-rpmsg exist exactly once, reg-less,
# disabled in the dtsi and redundantly in mt6899-rodin.dts,
# with zero provider wiring (reg/interrupts/clocks/
# power-domains/resets/#mbox-cells/mboxes/memory-region/
# firmware-name); bindings pin status const disabled with
# unevaluatedProperties false; rpmsg/remoteproc/ADSP config
# pins stay off in defconfig+seed-off+fragment (MAILBOX=y is
# the generic framework only, no channel); fonte-unica canon
# carries RPMSG + RPMSG_QCOM_GLINK; mini-build runs this
# checker.  No firmware blob may be referenced.
#
# Usage: check-rodin-scp-rpmsg.py [tree-root]
# Exit 0 = PASS (fail-closed state intact), 1 = FAIL.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scp-rpmsg.dtsi"
RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
BIND_MBOX = ("Documentation/devicetree/bindings/mailbox/"
             "mediatek,mt6899-scp-mailbox.yaml")
BIND_RPMSG = ("Documentation/devicetree/bindings/rpmsg/"
              "mediatek,mt6899-scp-rpmsg.yaml")
CFG = "arch/arm64/configs"
DEFCONFIG = f"{CFG}/rodin_defconfig"
SEED_OFF = f"{CFG}/seed-off.config"
FRAG = f"{CFG}/rodin-73-scp-sensorhub.config"
FONTE = "scripts/check-rodin-power-fonte-unica.py"
MINI = "scripts/ci/mini-build.sh"
FILES = [DTSI, RODIN, BIND_MBOX, BIND_RPMSG, DEFCONFIG,
         SEED_OFF, FRAG, FONTE, MINI]

NODES = [("scp_mailbox", "scp-mailbox",
          "mediatek,mt6899-scp-mailbox"),
         ("scp_rpmsg", "scp-rpmsg",
          "mediatek,mt6899-scp-rpmsg")]
# Provider wiring on either reserved node = flip before the
# tinysys port is measured.  firmware-name also bans blobs.
PROVIDERS = ["reg", "interrupts", "interrupt-names", "clocks",
             "clock-names", "power-domains", "resets",
             "reset-names", "#mbox-cells", "mboxes",
             "mbox-names", "memory-region", "firmware-name",
             "dmas", "iommus", "wakeup-source"]
OFF_PINS = ["RPMSG", "RPMSG_QCOM_GLINK", "RPMSG_CHAR",
            "RPMSG_CTRL", "RPMSG_VIRTIO", "RPMSG_QCOM_GLINK_RPM",
            "CROS_EC_RPMSG", "MTK_ADSP_MBOX", "MTK_ADSP_IPC",
            "REMOTEPROC", "REMOTEPROC_CDEV", "MTK_SCP",
            "MTK_SCP_MT6899"]
FRAG_PINS = ["RPMSG", "RPMSG_QCOM_GLINK", "RPMSG_CHAR",
             "RPMSG_CTRL", "MTK_ADSP_MBOX", "MTK_ADSP_IPC"]


def strip_comments(text):
    """Remove /* */ and // comments, preserving strings."""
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


def blocks(text):
    """Yield (header, body) for each brace block, nested too."""
    stack = []
    start = 0
    for i, ch in enumerate(text):
        if ch == "{":
            stack.append((text[start:i].strip(), i))
            start = i + 1
        elif ch == "}" and stack:
            header, open_i = stack.pop()
            # Header util e a ultima linha nao-vazia antes do
            # "{" (descarta #include/propriedades anteriores).
            lines = [ln.strip() for ln in
                     header.rsplit(";", 1)[-1].splitlines()
                     if ln.strip()]
            yield (lines[-1] if lines else ""), \
                text[open_i + 1:i]
            start = i + 1
        elif ch == ";" and not stack:
            start = i + 1


def check_dts(files, errors):
    dtsi = strip_comments(files.get(DTSI, ""))
    rodin = strip_comments(files.get(RODIN, ""))
    if not dtsi:
        errors.append(f"{DTSI}: ausente/vazio (fail-closed)")
        return
    for label, name, compat in NODES:
        hits = [(h, b) for h, b in blocks(dtsi)
                if compat in b and name in h]
        if len(hits) != 1:
            errors.append(f"{DTSI}: no {name} ({compat}) x"
                          f"{len(hits)}, want exatamente 1")
            continue
        header, body = hits[0]
        if label not in header:
            errors.append(f"{DTSI}: {name} sem label {label}:")
        if 'status = "disabled"' not in body:
            errors.append(f"{DTSI}: {name} sem status disabled "
                          "(rpmsg/mailbox okay sem mailbox + "
                          "reserved-memory provider = FAIL)")
        if 'status = "okay"' in body:
            errors.append(f"{DTSI}: {name} status okay sem "
                          "mboxes/memory-region provados")
        for prop in PROVIDERS:
            if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=",
                         body):
                errors.append(f"{DTSI}: {name} com provider "
                              f"{prop}= antes da porta tinysys")
    # Generic guard: ANY rpmsg-ish node okay without both a
    # mailbox channel and a reserved-memory region fails,
    # wherever it is described (dtsi or board file).
    for path, text in ((DTSI, dtsi), (RODIN, rodin)):
        for header, body in blocks(text):
            if header.strip() in ("", "/"):
                continue
            if "rpmsg" not in header and "rpmsg" not in body:
                continue
            if 'status = "okay"' not in body:
                continue
            if "mboxes" not in body or \
                    "memory-region" not in body:
                errors.append(
                    f"{path}: no rpmsg okay sem mailbox "
                    f"(mboxes) e/ou reserved-memory "
                    f"(memory-region): {header[:60]!r}")
    if rodin.count('#include "mt6899-scp-rpmsg.dtsi"') != 1:
        errors.append(f"{RODIN}: include mt6899-scp-rpmsg.dtsi "
                      "ausente/duplicado (no orfao nao gateia)")
    for label, name, _ in NODES:
        mirrors = [b for h, b in blocks(rodin)
                   if h.strip() == f"&{label}"]
        if len(mirrors) != 1 or \
                'status = "disabled"' not in mirrors[0]:
            errors.append(f"{RODIN}: espelho &{label} disabled "
                          "ausente/duplicado/okay")


def check_bindings(files, errors):
    for path, compat in ((BIND_MBOX, NODES[0][2]),
                         (BIND_RPMSG, NODES[1][2])):
        text = files.get(path, "")
        if not text:
            errors.append(f"{path}: binding ausente")
            continue
        for needle in (f"const: {compat}",
                       "status:\n    const: disabled",
                       "unevaluatedProperties: false",
                       "NAO-FLASHABLE"):
            if needle not in text:
                errors.append(f"{path}: falta {needle!r}")
        for prop in ("firmware-name:", "mboxes:",
                     "memory-region:", "#mbox-cells:"):
            if prop in text:
                errors.append(f"{path}: define {prop} antes da "
                              "porta medida (fail-closed)")


def check_configs(files, errors):
    for path in (DEFCONFIG, SEED_OFF):
        lines = files.get(path, "").splitlines()
        if not lines:
            errors.append(f"{path}: ausente/vazio")
            continue
        for sym in OFF_PINS:
            if lines.count(f"# CONFIG_{sym} is not set") != 1:
                errors.append(f"{path}: pin CONFIG_{sym} off "
                              "ausente/duplicado")
            if any(ln.startswith(f"CONFIG_{sym}=")
                   for ln in lines):
                errors.append(f"{path}: CONFIG_{sym} ligado "
                              "sem provider mailbox/rpmsg")
        if lines.count("CONFIG_MAILBOX=y") != 1:
            errors.append(f"{path}: CONFIG_MAILBOX=y (framework "
                          "generico) ausente/duplicado")
    frag = files.get(FRAG, "").splitlines()
    for sym in FRAG_PINS:
        if frag.count(f"# CONFIG_{sym} is not set") != 1:
            errors.append(f"{FRAG}: pin CONFIG_{sym} off "
                          "ausente/duplicado (espelho lane08)")
    fonte = files.get(FONTE, "")
    if 'sym == "RPMSG"' not in fonte:
        errors.append(f"{FONTE}: family(RPMSG) nao classifica "
                      "o simbolo exato (so prefixo RPMSG_)")
    if "RPMSG RPMSG_QCOM_GLINK" not in fonte:
        errors.append(f"{FONTE}: RPMSG/RPMSG_QCOM_GLINK fora "
                      "do canon OFF fonte-unica")
    mini = files.get(MINI, "")
    if 'python3 "$ROOT/scripts/check-rodin-scp-rpmsg.py"' \
            not in mini:
        errors.append(f"{MINI}: checker scp-rpmsg nao chamado "
                      "(orfao nao gateia)")


def check_files(files):
    """Pure core: dict path->text in, list of errors out."""
    errors = []
    check_dts(files, errors)
    check_bindings(files, errors)
    check_configs(files, errors)
    return errors


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = pathlib.Path(argv[0]) if argv else \
        pathlib.Path(__file__).resolve().parent.parent
    files = {}
    for rel in FILES:
        p = root / rel
        files[rel] = p.read_text() if p.is_file() else ""
    errors = check_files(files)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: scp mailbox/rpmsg fail-closed (disabled, sem "
          "provider, sem firmware, pins off, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
