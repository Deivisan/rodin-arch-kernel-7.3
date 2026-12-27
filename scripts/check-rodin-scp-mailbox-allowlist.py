#!/usr/bin/env python3
# Fail closed: allowlist dos nos reservados SCP mailbox/rpmsg
# (MT6899/rodin, Linux 7.3). NAO-FLASHABLE, HW=0.
#
# Furo que isto fecha (HEAD 39a3205): check-rodin-scp-rpmsg.py
# usa denylist fechada -- PROVIDERS no DTS e 4 props banidas
# no binding. Fora da lista passava verde (provado por
# mutacao em memoria contra o checker do HEAD):
#   * binding mediatek,mt6899-scp-mailbox definindo reg:,
#     interrupts:, clocks: e power-domains: (a descricao do
#     binding diz que sao deliberadamente nao definidos);
#   * no scp-mailbox com mediatek,ipi-id = <3>,
#     interrupts-extended e memory-region-names (IPI id
#     inventado, contrato tinysys nao portado);
#   * required do binding sem status (no sem status e
#     enabled por padrao em DT);
#   * filho channel@3 com mediatek,ipi-id dentro do mailbox;
#   * reg = <...> no exemplo do binding.
# Allowlist inverte o padrao: no reservado so tem
# compatible+status=disabled e nenhum filho; binding so
# define compatible+status, required exatamente os dois,
# unevaluatedProperties false e exemplo sem provider.
# Qualquer prop nova (IPI, canal, provider) exige revisar
# este checker junto com o port medido + OK do Deivison.
#
# Uso: check-rodin-scp-mailbox-allowlist.py [tree-root]
# Exit 0 = PASS, 1 = FAIL.
import pathlib
import re
import sys

DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scp-rpmsg.dtsi"
BINDINGS = {
    "Documentation/devicetree/bindings/mailbox/"
    "mediatek,mt6899-scp-mailbox.yaml":
        "mediatek,mt6899-scp-mailbox",
    "Documentation/devicetree/bindings/rpmsg/"
    "mediatek,mt6899-scp-rpmsg.yaml":
        "mediatek,mt6899-scp-rpmsg",
}
NODES = {
    "scp_mailbox": "mediatek,mt6899-scp-mailbox",
    "scp_rpmsg": "mediatek,mt6899-scp-rpmsg",
}
ALLOWED = {"compatible", "status"}
# Provider/IPI no exemplo do binding = flip disfarcado.
EXAMPLE_BAN = ("reg", "interrupts", "interrupts-extended",
               "clocks", "power-domains", "resets", "mboxes",
               "memory-region", "firmware-name", "#mbox-cells")


def strip_comments(text):
    return re.sub(r"/\*.*?\*/", "", text, flags=re.S)


def node_body(text, label):
    """Corpo do no `label: nome { ... };`, ou None."""
    m = re.search(rf"(?<![\w-]){label}\s*:\s*[\w@.-]+\s*\{{",
                  text)
    if not m:
        return None
    depth, i = 1, m.end()
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[m.end():i - 1] if depth == 0 else None


def check_dtsi(text, errors):
    if not text:
        errors.append(f"{DTSI}: ausente/vazio (fail-closed)")
        return
    clean = strip_comments(text)
    for label, compat in NODES.items():
        body = node_body(clean, label)
        if body is None:
            errors.append(f"{DTSI}: no {label} ausente")
            continue
        if "{" in body:
            errors.append(f"{DTSI}: {label} com no filho "
                          "(canal/IPI nao portado, HW=0)")
        props = re.findall(r"(?m)^\s*([#\w,.-]+)\s*(?:=|;)",
                           body)
        if set(props) != ALLOWED or len(props) != 2:
            errors.append(
                f"{DTSI}: {label} props {sorted(props)} fora "
                "da allowlist [compatible, status]")
        if f'compatible = "{compat}";' not in body:
            errors.append(f"{DTSI}: {label} compatible != "
                          f"{compat}")
        if 'status = "disabled";' not in body:
            errors.append(f"{DTSI}: {label} sem status "
                          "disabled exato")


def binding_props(text):
    """Chaves de `properties:` (indent 2), ou None."""
    m = re.search(r"(?ms)^properties:\n(.*?)(?=^\S|\Z)", text)
    if not m:
        return None
    return re.findall(r"(?m)^  ([\w#,-]+):\s*$", m.group(1))


def check_binding(path, compat, text, errors):
    if not text:
        errors.append(f"{path}: binding ausente")
        return
    props = binding_props(text)
    if props is None or set(props) != ALLOWED or \
            len(props) != 2:
        errors.append(
            f"{path}: properties {props} fora da allowlist "
            "[compatible, status] (reg/interrupts/clocks/"
            "power-domains/IPI exigem port medido)")
    req = re.search(r"(?m)^required:\n((?:  - .+\n)+)", text)
    items = re.findall(r"(?m)^  - (\S+)$",
                       req.group(1)) if req else []
    if items != ["compatible", "status"]:
        errors.append(f"{path}: required {items} != "
                      "[compatible, status] (sem status no "
                      "required, no sem status = enabled)")
    for needle in (f"const: {compat}",
                   "status:\n    const: disabled",
                   "unevaluatedProperties: false",
                   "NAO-FLASHABLE"):
        if needle not in text:
            errors.append(f"{path}: falta {needle!r}")
    ex = text.split("examples:", 1)[-1] \
        if "examples:" in text else ""
    for prop in EXAMPLE_BAN:
        if re.search(rf"(?<![\w-]){re.escape(prop)}\s*=", ex):
            errors.append(f"{path}: exemplo com {prop}= "
                          "(provider nao portado, HW=0)")
    if "mediatek," in ex.replace(compat, ""):
        errors.append(f"{path}: exemplo com prop mediatek,* "
                      "fora do compatible (IPI inventado?)")


def check_files(files):
    """Nucleo puro: dict path->texto, lista de erros."""
    errors = []
    check_dtsi(files.get(DTSI, ""), errors)
    for path, compat in BINDINGS.items():
        check_binding(path, compat, files.get(path, ""),
                      errors)
    return errors


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    root = pathlib.Path(argv[0]) if argv else \
        pathlib.Path(__file__).resolve().parent.parent
    files = {}
    for rel in [DTSI, *BINDINGS]:
        p = root / rel
        files[rel] = p.read_text() if p.is_file() else ""
    errors = check_files(files)
    if errors:
        for e in errors:
            print(f"FAIL: {e}", file=sys.stderr)
        return 1
    print("PASS: scp mailbox/rpmsg allowlist (so "
          "compatible+status disabled, sem filho/IPI/"
          "provider, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
