#!/usr/bin/env python3
"""Guard: patch 0121 (B7c dsi0) retarget disabled, rodin 7.3.

O 0121 PROPOSTO nomeava dsiphy0/phy@11e90000
"mediatek,mt6899-mipi-dphy" e panel@0 unico, inexistentes na
base 5579580. Retarget fail-closed: dsi@1420a000 ganha
clocks/phys do 0121 verbatim (engine=dispsys1 29,
digital=dispsys1 53, hs/dphy=PHY) apontando pros labels reais
dispsys1_config_clk + mipi_tx_config0, providers disabled,
dsi0/panel1/panel2 disabled, sem timing/panel inventado e
binding com status const disabled. Habilitar qualquer um sem
prova (driver+gate+OK) = FAIL. HW=0 NAO-FLASHABLE.
Lote 0443: so rodin/clocks/dphy/binding eram lidos; os ~20
outros .dtsi incluidos (transitivos) pelo rodin.dts nunca
eram escaneados e &dsi0{status="okay"} em qualquer um
flipava invisivel. main() resolve includes locais
transitivos e passa extra={nome:texto} c/ as mesmas
proibicoes do loop clocks/dphy. Nao escaneia todo o dir
mediatek: display-ports-shape.dts (standalone, fora da
cadeia de includes) tem dsi0 legitimo e daria falso +.
Uso: check-rodin-dsi-0121-retarget.py [--root DIR]
Exit 0 PASS, 1 violacao, 2 ilegivel.
"""
import re
import sys
from pathlib import Path

RODIN = "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts"
CLOCKS = "arch/arm64/boot/dts/mediatek/mt6899-clocks.dtsi"
DPHY = "arch/arm64/boot/dts/mediatek/mt6899-mipi-dphy.dtsi"
BIND = "Documentation/devicetree/bindings/display/mediatek,mt6899-dsi.yaml"
TIMING = ("display-timings", "hactive", "vactive", "hsync-len",
          "vsync-len", "clock-frequency", "panel-timing")


def _block(text, pattern):
    m = re.search(pattern + r"\s*\{(.*?)\n\t\t\};", text, re.S)
    return m.group(1) if m else None


def _strip_comments(text):
    """Remove /* */ e // fora de string (decoy nao conta pin)."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text[i] == '"':
            j = i + 1
            while j < n and text[j] != '"':
                j += 2 if text[j] == "\\" else 1
            out.append(text[i:j + 1]); i = j + 1
        elif text.startswith("/*", i):
            j = text.find("*/", i + 2)
            i = n if j < 0 else j + 2
        elif text.startswith("//", i):
            j = text.find("\n", i)
            i = n if j < 0 else j
        else:
            out.append(text[i]); i += 1
    return "".join(out)


def check_texts(rodin, clocks, dphy, bind, extra=None):
    """Pure core (mutation-testable in memory)."""
    errs = []
    t = _strip_comments(rodin)
    # Overlay fragment flipa sem tocar bloco/label: proibido.
    for bad in ("__overlay__", "target-path", "target ="):
        if bad in t:
            errs.append(f"rodin com overlay proibido {bad!r}")
    dsi = _block(t, r"dsi0:\s*dsi@1420a000")
    if dsi is None:
        return ["rodin sem bloco dsi0: dsi@1420a000"]
    head = dsi.split("panel1@0")[0]
    for needle in ('compatible = "mediatek,mt6899-dsi";',
                   "reg = <0 0x1420a000 0 0x1000>;",
                   "interrupts = <GIC_SPI 488 IRQ_TYPE_LEVEL_HIGH>;",
                   "clocks = <&dispsys1_config_clk 29>,",
                   "<&dispsys1_config_clk 53>,",
                   "<&mipi_tx_config0>;",
                   'clock-names = "engine", "digital", "hs";',
                   "phys = <&mipi_tx_config0>;",
                   'phy-names = "dphy";',
                   'status = "disabled";'):
        if needle not in head:
            errs.append(f"dsi0 sem {needle!r} (0121 nao retargetado)")
    if head.count('status = "disabled";') != 1:
        errs.append("dsi0: status disabled ausente/duplicado")
    for bad in ('status = "okay"', 'status = "ok"', "dsiphy0", "panel@0 {",
                "dvdd-gpios", "vio18-supply", "vibr30-supply"):
        if bad in dsi:
            errs.append(f"dsi0 contem proibido {bad!r}")
    for bad in TIMING:
        if bad in dsi:
            errs.append(f"dsi0 com timing inventado {bad!r}")
    for panel in ("panel1@0", "panel2@1"):
        seg = dsi.split(panel, 1)
        if len(seg) < 2 or 'status = "disabled";' not in seg[1][:300]:
            errs.append(f"{panel} ausente ou nao disabled")
        elif 'status = "okay"' in seg[1][:300]:
            errs.append(f"{panel} com status okay")
    # Lane09 noite-2242: needle-presente nao basta. Propriedade
    # duplicada (2o clocks/phys/status trocando o pin) e override
    # externo &label { status = "okay"; } apos o bloco passavam.
    for prop in ("compatible", "reg", "interrupts", "clocks",
                 "clock-names", "phys", "phy-names", "status",
                 "#address-cells", "#size-cells"):
        n = len(re.findall(r"(?m)^\s*" + re.escape(prop) + r"\s*=", head))
        if n != 1:
            errs.append(f"dsi0 {prop}: want exatamente 1, achado {n}")
    if dsi.count('status = "disabled";') != 3:
        errs.append("dsi0+panel1+panel2: want 3 status disabled")
    for node in ("dsi@1420a000", "panel1@0", "panel2@1"):
        if t.count(node) != 1:
            errs.append(f"{node}: want exatamente 1 no rodin.dts")
    for ep in ("<&panel_in1>", "<&panel_in2>",
               "<&dsi_out>", "<&dsi_out2>"):
        if dsi.count("remote-endpoint = " + ep + ";") != 1:
            errs.append(f"endpoint {ep}: want exatamente 1 (troca?)")
    if "/delete-node/" in dsi or "/delete-property/" in dsi:
        errs.append("dsi0 com /delete-node/ ou /delete-property/")
    for label in ("dsi0", "rodin_42_02_0a_dsc_vdo",
                  "rodin_36_02_0b_dsc_vdo", "mipi_tx_config0"):
        # Final-word noite-0712: 1 override board so com status
        # disabled e legitimo; qualquer outro conteudo/contagem
        # (flip okay, prop nova, duplicado) segue proibido.
        blocks = re.findall(r"&" + label + r"\s*\{(.*?)\};",
                            t, re.S)
        if len(blocks) > 1 or any(
                b.strip() != 'status = "disabled";'
                for b in blocks):
            errs.append(f"override externo &{label} {{ }} proibido")
        if re.search(r"/delete-(?:node|property)/\s*&" + label + r"\b", t):
            errs.append(f"/delete-* &{label} proibido")
    if len(re.findall(r"&dispsys1_config_clk\s*\{", t)) != 1:
        errs.append("&dispsys1_config_clk: want so o mirror disabled")
    # Providers reais, disabled (consumer disabled nao probeia).
    c = _strip_comments(clocks)
    m = re.search(r"dispsys1_config_clk:\s*syscon@14200000\s*\{(.*?)\};",
                  c, re.S)
    if not m or 'status = "disabled";' not in m.group(1):
        errs.append("dispsys1_config_clk ausente/nao disabled")
    if "&dispsys1_config_clk {\n\tstatus = \"disabled\";\n};" not in t:
        errs.append("rodin sem mirror &dispsys1_config_clk disabled")
    d = _strip_comments(dphy)
    m = re.search(r"mipi_tx_config0:\s*mipi-tx-config0@11e90000\s*"
                  r"\{(.*?)\n\t\t\};", d, re.S)
    if not m:
        errs.append("mipi_tx_config0@11e90000 ausente")
    else:
        for needle in ('compatible = "mediatek,mt6899-mipi-tx";',
                       "#clock-cells = <0>;", "#phy-cells = <0>;",
                       'status = "disabled";'):
            if needle not in m.group(1):
                errs.append(f"mipi_tx_config0 sem {needle!r}")
        if 'status = "okay"' in m.group(1):
            errs.append("mipi_tx_config0 com status okay")
    extras = tuple((k, _strip_comments(v)) for k, v in
                   sorted((extra or {}).items()))
    for name, txt in (("clocks.dtsi", c),
                      ("mipi-dphy.dtsi", d)) + extras:
        # Lote 0420: mipi-dphy.dtsi e incluido DEPOIS do bloco
        # dsi0 no rodin.dts, entao &dsi0 { status = "okay"; }
        # (ou /delete-property/ status, ou &{/soc/dsi@...})
        # nesse arquivo flipava o no sem tocar o rodin.dts e
        # passava verde: so os providers eram barrados aqui.
        # Consumer/panel nao se referenciam nos providers.
        for label in ("dispsys1_config_clk", "mipi_tx_config0",
                      "dsi0", "rodin_42_02_0a_dsc_vdo",
                      "rodin_36_02_0b_dsc_vdo"):
            if re.search(r"&" + label + r"\s*\{", txt) or \
                    re.search(r"/delete-(?:node|property)/\s*&"
                              + label + r"\b", txt):
                errs.append(f"{name}: override &{label} {{ }} proibido")
        for node in ("dsi@1420a000", "panel1@0", "panel2@1"):
            if node in txt:
                errs.append(f"{name}: referencia a {node} proibida "
                            "(path-ref/reabertura fora do rodin.dts)")
    # O regex generico casava o status dos paineis (indent 6):
    # trocar o status PRINCIPAL (indent 2) p/ const okay passava
    # verde mascarado pelos filhos. Ancorar no nivel principal e
    # exigir exatamente um: duplicado/anyOf tambem falha fechado.
    if len(re.findall(r"(?m)^  status:[ \t]*$", bind)) != 1 or \
            not re.search(r"(?m)^  status:[ \t]*\n +const: disabled[ \t]*$",
                          bind):
        errs.append("binding mt6899-dsi sem status principal "
                    "const disabled (exatamente 1, indent 2)")
    # Idem filhos (panel1/panel2/panel@0, indent 6): o principal
    # nao pode mascarar flip de filho, nem filho mascarar o dele.
    if len(re.findall(r"(?m)^      status:[ \t]*$", bind)) != 3 or \
            len(re.findall(r"(?m)^      status:[ \t]*\n"
                           r" +const: disabled[ \t]*$", bind)) != 3:
        errs.append("binding mt6899-dsi: filhos sem status "
                    "const disabled (exatamente 3, indent 6)")
    return errs


def _local_includes(root, rodin_text):
    """Includes locais transitivos do rodin.dts: {nome: texto}.

    So alvo literal entre aspas, resolvido no dir do rodin.dts;
    <dt-bindings/...> fica fora. Ilegivel/ausente levanta
    OSError (main devolve 2, fail-closed). Rodin/clocks/dphy
    sao atravessados mas nao entram em extra (ja checados).
    """
    base = (root / RODIN).parent
    skip = {Path(p).name for p in (RODIN, CLOCKS, DPHY)}
    seen, extra, fila = set(), {}, [rodin_text]
    while fila:
        txt = _strip_comments(fila.pop())
        for alvo in re.findall(
                r'(?:#\s*include|/include/)\s*"([^"]+)"', txt):
            if alvo in seen:
                continue
            seen.add(alvo)
            corpo = (base / alvo).read_text()
            fila.append(corpo)
            if Path(alvo).name not in skip:
                extra[alvo] = corpo
    return extra


def main(argv):
    root = Path(".")
    if "--root" in argv:
        root = Path(argv[argv.index("--root") + 1])
    try:
        texts = [(root / p).read_text() for p in (RODIN, CLOCKS, DPHY, BIND)]
        extra = _local_includes(root, texts[0])
    except OSError as e:
        print(f"FAIL check-rodin-dsi-0121-retarget ilegivel: {e}")
        return 2
    errs = check_texts(*texts, extra=extra)
    if errs:
        print("FAIL check-rodin-dsi-0121-retarget")
        for e in errs:
            print(" -", e)
        return 1
    print("PASS check-rodin-dsi-0121-retarget (disabled, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
