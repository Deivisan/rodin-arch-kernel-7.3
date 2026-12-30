#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Fail-closed: CMDQ/GCE MT6899 (rodin 7.3) disabled. NAO-FLASHABLE.

Furo que isto fecha (main 991ab3a): series 0038/0039/0074 descrevem
gce@1e980000/gce@1e990000 (#mbox-cells=<3>) so nos patches; na main
nao havia no DTS, binding mailbox, nem checker, mas o defconfig
tinha CONFIG_MAILBOX=y + CONFIG_MTK_CMDQ=m (divida FOREIGN-DRIVER
do roundtrip) e o canon power afirmava "nos disabled" sem no.

Ate clock provider + match mediatek,mt6899-gce + threads provados,
build na maquina de build local e OK do Deivison, e FAIL:
  * no gce/gce_m ausente, duplicado, reg/IRQ/#mbox-cells divergente
    do vendor (0039), status != disabled (okay sem clocks e o caso
    nomeado; okay com clocks tambem, provider nao provado), ou
    clocks= inventado no no disabled;
  * consumidor mboxes=<&gce|&gce_m ...> em qualquer mt6899*.dts*
    (display/mmsys so referencia; provider disabled nao serve);
  * reabertura fora da definicao unica: &gce/&gce_m (incl.
    fragment target=<&gce_m>), &{/soc/gce@...}, target-path ou
    merge bare gce@...{ status=okay } em dtsi/mt6899-rodin.dts/
    qualquer mt6899*.dts* -- o status=disabled da definicao nao
    vale se outro bloco reabre o no depois (merge DTS);
  * binding sem compatible/#mbox-cells=3/status const disabled
    obrigatorio/unevaluatedProperties false, ou exemplo com okay;
  * MTK_CMDQ/MTK_CMDQ_MBOX =y/=m, ou pin "is not set" ausente, em
    rodin_defconfig, seed-off.config ou rodin-73-cmdq-gce.config;
    MAILBOX != y exato nas tres fontes;
  * include do dtsi ausente/duplicado em mt6899-rodin.dts, ou
    include transitivo (qualquer nome, fora do glob mt6899*)
    puxado pelo rodin.dts/dtsi incluido reabrindo o no;
  * este checker nao chamado por scripts/ci/mini-build.sh.

Uso: check-rodin-cmdq-gce-disabled.py [--root DIR] | [DIR]
Exit 0 = PASS, 2 = FAIL (entrada ilegivel tambem: fail closed).
"""
import pathlib
import re
import sys

NODES = {  # label: (unit-addr, reg, GIC_SPI) -- vendor via 0039
    "gce": ("1e980000", "0x0 0x1e980000 0x0 0x4000", 666),
    "gce_m": ("1e990000", "0x0 0x1e990000 0x0 0x4000", 665),
}
OFF = ("MTK_CMDQ", "MTK_CMDQ_MBOX")
SET_RE = re.compile(r"^CONFIG_([A-Z0-9_]+)=(.+)$")
OFF_RE = re.compile(r"^# CONFIG_([A-Z0-9_]+) is not set$")


def strip_comments(text):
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
    depth, i = 1, open_brace + 1
    while i < len(text) and depth:
        depth += {"{": 1, "}": -1}.get(text[i], 0)
        i += 1
    return text[open_brace + 1:i - 1] if depth == 0 else None


def direct_body(body):
    """Corpo sem blocos filhos: prop em no filho nao e do pai.

    status="disabled" dentro de child { ... } passava lendo o
    corpo inteiro, mas o gce em si ficava sem status (nasce
    okay) com compatible/reg no topo. So prop direta vale;
    idem reg/IRQ/#mbox-cells/clocks escondidos em filho.
    """
    out, depth, i, n = [], 0, 0, len(body)
    while i < n:
        c = body[i]
        if c == '"':
            j = i + 1
            while j < n and body[j] != '"':
                j += 2 if body[j] == "\\" else 1
            if depth == 0:
                out.append(body[i:j + 1])
            i = j + 1
        elif c == "{":
            depth += 1
            i += 1
        elif c == "}":
            depth = max(0, depth - 1)
            i += 1
        else:
            if depth == 0:
                out.append(c)
            i += 1
    return "".join(out)


def check_dtsi(text, errors):
    clean = strip_comments(text)
    if clean.count('compatible = "mediatek,mt6899-gce"') != 2:
        errors.append("dtsi: compatible mediatek,mt6899-gce != 2 nos")
    for label, (addr, reg, spi) in NODES.items():
        m = re.search(rf"\b{label}:\s*gce@{addr}\s*{{", clean)
        if not m:
            errors.append(f"dtsi: no {label}: gce@{addr} ausente")
            continue
        body = block_body(clean, m.end() - 1)
        if body is not None:
            body = direct_body(body)
        if body is None:
            errors.append(f"dtsi: {label} bloco nao fecha")
            continue
        if f"reg = <{reg}>;" not in body:
            errors.append(f"dtsi: {label} reg divergente do vendor")
        if f"interrupts = <GIC_SPI {spi} IRQ_TYPE_LEVEL_HIGH>;" \
                not in body:
            errors.append(f"dtsi: {label} IRQ != GIC_SPI {spi}")
        if "#mbox-cells = <3>;" not in body:
            errors.append(f"dtsi: {label} #mbox-cells != <3> vendor")
        status = re.search(r'status\s*=\s*"([^"]+)"', body)
        if not status:
            errors.append(f"dtsi: {label} sem status (nasce okay)")
        elif status.group(1) != "disabled":
            if "clocks" not in body:
                errors.append(
                    f"dtsi: {label} status={status.group(1)} sem "
                    "clocks/mailbox provider provado (HW=0)")
            else:
                errors.append(
                    f"dtsi: {label} status={status.group(1)} com "
                    "clocks nao provado (flip sem prova, HW=0)")
        # Duplicata no mesmo no: dtc mantem a ultima, entao
        # status="disabled" seguido de status="okay" (idem reg/
        # IRQ/#mbox-cells/compatible movido p/ o outro no, total
        # segue 2) passava lendo so a primeira ocorrencia.
        for prop in ("compatible", "reg", "interrupts",
                     "#mbox-cells", "status"):
            n = len(re.findall(rf"(?<!\w){re.escape(prop)}\s*=",
                               body))
            if n != 1:
                errors.append(
                    f"dtsi: {label} {prop} x{n} (exige 1; "
                    "duplicata/ausente reabre ou diverge, HW=0)")
        if re.search(r"\bclocks\s*=", body):
            errors.append(
                f"dtsi: {label} clocks= inventado sem provider "
                "provado em arvore")
    if "/delete-property/" in clean or "/delete-node/" in clean:
        errors.append("dtsi: /delete-property|node/ apaga o "
                      "status=disabled apos a leitura (no nasce "
                      "okay, HW=0)")
    check_reopen("dtsi", clean, errors, allow_def=True)


def check_reopen(name, clean, errors, allow_def=False):
    """&label/&{/path}/merge bare reabrem o no apos o disabled."""
    for label, (addr, _reg, _spi) in NODES.items():
        msgs = []
        if re.search(rf"&{label}\b", clean):
            msgs.append(f"{name}: referencia &{label} fora da "
                        "definicao (reabre/consome GCE disabled, "
                        "HW=0)")
        n = clean.count(f"gce@{addr}")
        if n != (1 if allow_def else 0):
            msgs.append(f"{name}: gce@{addr} x{n} fora da "
                        "definicao unica (merge/overlay/"
                        "target-path reabre o no, HW=0)")
        for msg in msgs:
            if msg not in errors:
                errors.append(msg)


def check_consumers(texts, errors):
    for name, text in texts.items():
        clean = strip_comments(text)
        check_reopen(name, clean, errors)
        for label in NODES:
            if re.search(rf"mboxes\s*=\s*<&{label}\b", clean):
                msg = (f"{name}: consumidor mboxes=<&{label}> "
                       "com provider GCE disabled/sem clock "
                       "(HW=0)")
                if msg not in errors:
                    errors.append(msg)


def check_binding(text, errors):
    # Comentario YAML nao e schema: "# const: disabled" + const:
    # okay passava na busca por substring. Exige a const
    # ancorada sob a propria chave, fora de comentario.
    live = "\n".join(line for line in text.splitlines()
                      if not line.lstrip().startswith("#"))
    for pat, what in (
            (r"^  compatible:\n    const: mediatek,mt6899-gce\s*$",
             "compatible const mediatek,mt6899-gce"),
            (r'^  "#mbox-cells":\n    const: 3\s*$',
             "#mbox-cells const 3"),
            (r"^  status:\n    const: disabled\s*$",
             "status const disabled"),
            (r"^unevaluatedProperties: false\s*$",
             "unevaluatedProperties: false")):
        if not re.search(pat, live, re.M):
            errors.append(f"binding: sem {what}")
    if 'status = "disabled"' not in live:
        errors.append("binding: sem exemplo status disabled")
    if not re.search(r"^required:\n(?:  - .+\n)+", live, re.M) or \
            "  - status\n" not in live:
        errors.append("binding: status nao e required")
    if re.search(r'status\s*=\s*"okay"', live):
        errors.append("binding: exemplo com status okay")
    if re.search(r'"#mbox-cells":\s*\n\s*const: 2\b', live):
        errors.append("binding: #mbox-cells const 2 (upstream) "
                      "nao serve p/ vendor MT6899 <3>")


def check_cfg(text, label, errors):
    cfg = {}
    if not text.strip():
        errors.append(f"{label}: arquivo vazio")
        return
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        m = SET_RE.match(line) or OFF_RE.match(line)
        if not m:
            # "CONFIG_MTK_CMDQ =m" nao casa SET_RE e era ignorado
            # ao lado do pin "is not set"; merge de fragmento pode
            # le-lo. Simbolo vigiado fora do formato exato = FAIL.
            if re.search(r"CONFIG_(?:MTK_CMDQ(?:_MBOX)?|MAILBOX)"
                         r"\b", line):
                errors.append(
                    f"{label}:{lineno}: CONFIG vigiado fora do "
                    f"formato exato: {line!r}")
            continue
        sym = m.group(1)
        if sym in cfg and sym in OFF + ("MAILBOX",):
            errors.append(f"{label}:{lineno}: CONFIG_{sym} duplicado")
        cfg[sym] = m.group(2).strip() if SET_RE.match(line) else "n"
    if cfg.get("MAILBOX") != "y":
        errors.append(f"{label}: CONFIG_MAILBOX exige pin exato =y")
    for sym in OFF:
        if cfg.get(sym) != "n":
            errors.append(
                f"{label}: CONFIG_{sym} exige pin explicito "
                "'is not set' (sem provider/driver mt6899)")


def check_texts(dtsi, rodin_dts, binding, defconfig, seed,
                fragment, mini_build, consumers=None):
    """Return list of errors (empty = PASS). Pure, p/ mutacao."""
    errors = []
    check_dtsi(dtsi, errors)
    # rodin_dts tambem entra via consumers no check() real;
    # escanear o parametro fecha mutacao/chamada que o isole.
    check_consumers({"mt6899-rodin.dts": rodin_dts}, errors)
    check_consumers(consumers or {}, errors)
    check_binding(binding, errors)
    check_cfg(defconfig, "rodin_defconfig", errors)
    check_cfg(seed, "seed-off.config", errors)
    check_cfg(fragment, "rodin-73-cmdq-gce.config", errors)
    inc = '#include "mt6899-cmdq-gce.dtsi"'
    live_dts = strip_comments(rodin_dts)
    if sum(1 for line in live_dts.splitlines()
           if line.strip() == inc) != 1:
        errors.append("mt6899-rodin.dts: include cmdq-gce != 1x")
    # "checker.py ... || true" (idem || :/echo/printf/exit 0)
    # engole o FAIL e derrota o set -e do mini-build: a chamada
    # vira enfeite e o gate some sem o nome sair da linha.
    # Invocacao que engole a propria falha nao conta como fiacao.
    called = any(
        "check-rodin-cmdq-gce-disabled.py" in line
        and not line.lstrip().startswith("#")
        and not re.match(r"\s*(?:echo|printf|:|true)\b", line)
        and not re.search(
            r"\|\|\s*(?:true|:|echo|printf|exit\s+0|return\s+0)\b",
            line)
        for line in mini_build.splitlines())
    if not called:
        errors.append("mini-build.sh nao chama este checker "
                      "(checker orfao = furo original)")
    return errors


def check(root):
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    cfg_dir = root / "arch/arm64/configs"
    consumers = {p.name: p.read_text()
                 for p in sorted(dts_dir.glob("mt6899*.dts*"))
                 if p.name != "mt6899-cmdq-gce.dtsi"}
    # Include transitivo fora do glob mt6899*: o rodin.dts (ou
    # um dtsi incluido) puxava ex. "rodin-gce-reopen.dtsi" com
    # &gce { status = "okay"; } apos a definicao disabled; o
    # glob nao via o arquivo e o merge DTS reabria o no
    # (fail-open). Segue #include "..."/<...> e /include/ "..."
    # a partir do mt6899-rodin.dts e escaneia tudo que entrar
    # na arvore compilada. Include citado ilegivel = OSError =
    # FAIL fechado no main(); <...> so segue se resolver local
    # (dt-bindings pode vir da arvore upstream).
    seen, stack = set(), [dts_dir / "mt6899-rodin.dts"]
    while stack:
        path = stack.pop().resolve()
        if path in seen:
            continue
        seen.add(path)
        clean = strip_comments(path.read_text())
        for inc in re.finditer(
                r'^\s*(?:#\s*include\s*([<"])([^>"]+)[>"]'
                r'|/include/\s*"([^"]+)")', clean, re.M):
            quoted = inc.group(1) == '"' or bool(inc.group(3))
            name = inc.group(2) or inc.group(3)
            cands = [path.parent / name, dts_dir / name,
                     dts_dir.parent / name,
                     root / "include" / name, root / name]
            target = next((c for c in cands if c.is_file()),
                          None)
            if target is None:
                if quoted:
                    raise FileNotFoundError(
                        f"include citado nao resolvido: {name} "
                        f"(de {path.name})")
                continue
            target = target.resolve()
            if target.name != "mt6899-cmdq-gce.dtsi":
                text = target.read_text()
                key = target.name
                if consumers.get(key, text) != text:
                    key = str(target)
                consumers[key] = text
            stack.append(target)
    return check_texts(
        (dts_dir / "mt6899-cmdq-gce.dtsi").read_text(),
        (dts_dir / "mt6899-rodin.dts").read_text(),
        (root / "Documentation/devicetree/bindings/mailbox/"
         "mediatek,mt6899-gce.yaml").read_text(),
        (cfg_dir / "rodin_defconfig").read_text(),
        (cfg_dir / "seed-off.config").read_text(),
        (cfg_dir / "rodin-73-cmdq-gce.config").read_text(),
        (root / "scripts/ci/mini-build.sh").read_text(),
        consumers)


def main(argv):
    args = [a for a in argv[1:] if a != "--root"]
    root = pathlib.Path(args[0]) if args else \
        pathlib.Path(__file__).resolve().parent.parent
    try:
        errors = check(root)
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL cmdq-gce: entrada ilegivel: {exc}")
        return 2
    if errors:
        for err in errors:
            print(f"FAIL cmdq-gce: {err}")
        return 2
    print("PASS cmdq-gce: gce/gce_m disabled reg/IRQ/#mbox-cells=3 "
          "vendor, sem clocks/consumidor inventado, binding "
          "status const disabled, MTK_CMDQ(_MBOX) off pinado, "
          "MAILBOX=y, include+mini-build fiados (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
