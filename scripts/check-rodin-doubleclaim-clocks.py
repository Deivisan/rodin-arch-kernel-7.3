#!/usr/bin/env python3
"""Lane 09 DTS extra: double-claim gpio/pio + clocks disabled (MT6899, 7.3).
Read-only textual/arithmetic audit of the consolidado base. NAO-FLASHABLE.
Exit 0 = all hard invariants hold; WARN lines are latent risks, not failures.
"""
import pathlib, re, sys
B = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else pathlib.Path(__file__).resolve().parent.parent
D = B / "arch/arm64/boot/dts/mediatek"
def rd(p):
    # strip comments: lane02 header quotes the gpio label/node, which
    # otherwise shadows the real (nested under &pio) definition
    txt = (D / p).read_text()
    txt = re.sub(r"/\*.*?\*/", "", txt, flags=re.S)
    return re.sub(r"//[^\n]*", "", txt)
gpio, clocks, hwccf = rd("mt6899-gpio-eint.dtsi"), rd("mt6899-clocks.dtsi"), rd("mt6899-hw-ccf-voter.dtsi")
soc, rodin, connsys = rd("mt6899.dtsi"), rd("mt6899-rodin.dts"), rd("mt6899-connsys.dtsi")

def strip_c_comments(txt):
    # Comentario nao e codigo: sem isto, um decoy em /* */ com o texto
    # exato esperado (ex. parents_registered retornando false) mascara
    # o retorno/ordem reais e o gate passa fail-open. Strings/chars
    # sao respeitados (// ou /* dentro de literal nao abre comentario);
    # newlines preservados p/ checks multi-linha e indices de ordem.
    out, i, n = [], 0, len(txt)
    while i < n:
        c, nxt = txt[i], txt[i + 1] if i + 1 < n else ""
        if c == "/" and nxt in "/*":
            end = txt.find("*/", i + 2) if nxt == "*" else txt.find("\n", i)
            end = n if end < 0 else end + (2 if nxt == "*" else 0)
            out.append("".join(ch if ch == "\n" else " " for ch in txt[i:end]))
            i = end
        elif c in "\"'":
            j = i + 1
            while j < n and txt[j] != c:
                j += 2 if txt[j] == "\\" else 1
            out.append(txt[i:j + 1]); i = j + 1
        else:
            out.append(c); i += 1
    return "".join(out)

top = strip_c_comments((B / "drivers/clk/mediatek/clk-mt6899.c").read_text())
apm = strip_c_comments((B / "drivers/clk/mediatek/clk-mt6899-apmixedsys.c").read_text())
pin = strip_c_comments((B / "drivers/pinctrl/mediatek/pinctrl-mt6899.c").read_text())
fails, warns = [], []
def chk(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond: fails.append(name)
def node(txt, label):
    m = re.search(label + r": [^{]+\{(.*?)\n\t*\};", txt, re.S)
    return m.group(1) if m else ""

# --- double-claim window 0x10005000/0x1000: three describers, all disabled
g = node(gpio, "gpio")
chk("gpio@10005000 mediatek,gpio reg 0x10005000/0x1000 disabled",
    'compatible = "mediatek,gpio"' in g and "0x10005000 0 0x1000" in g and 'status = "disabled"' in g)
pio = node(soc, "pio")
chk("pio pinctrl@10005000 reg[0] same window, 16 windows, 235 pins, disabled",
    "0x10005000 0 0x1000" in pio and pio.count("0x1000>") >= 16
    and "gpio-ranges = <&pio 0 0 235>" in pio and 'status = "disabled"' in pio)
chk("rodin re-disables &pio explicitly", re.search(r"&pio \{\s*status = \"disabled\";", rodin) is not None)
chk("connsys 3rd claimant reg 0x10005000/0xa7c + iocfg 0x11b50000, disabled",
    "0x10005000 0 0xa7c" in connsys and "0x11b50000" in connsys and connsys.count('status = "disabled"') >= 4)
# overlap arithmetic: gpio/pio identical; connsys subset
chk("overlap arithmetic: connsys [0x10005000,+0xa7c) subset of gpio/pio [0x10005000,+0x1000)",
    0x10005000 + 0xa7c <= 0x10005000 + 0x1000)
# no driver binds mediatek,gpio in the narrow driver dirs present in base.
# Sole allowed occurrence: the negated child guard in pinctrl-mt6899.c
# (ff917a2), which refuses any compatible child that is not the single
# disabled vendor record -- the opposite of binding it.  Strip exactly
# that one conjunct; an inverted guard, a dead string or a real binding
# entry anywhere else still hits.
gpio_guard = re.compile(r'!of_device_is_compatible\(child,\s*"mediatek,gpio"\)')
hits = []
for d in ("drivers/clk/mediatek", "drivers/pinctrl/mediatek"):
    for p in (B / d).glob("*.c"):
        txt = strip_c_comments(p.read_text())
        if p.name == "pinctrl-mt6899.c":
            txt = gpio_guard.sub("", txt, count=1)
        if '"mediatek,gpio"' in txt:
            hits.append(str(p))
chk(f"no mediatek,gpio driver in clk/pinctrl dirs (hits={hits})", not hits)
chk("pinctrl probe: no ioremap/request_mem, terminal -ENODEV",
    "ioremap(" not in pin and "request_mem" not in pin and "return -ENODEV;" in pin)

# --- clocks: every provider/voter disabled, no invented rate
for label, compat in [("topckgen_clk", "mt6899-topckgen"), ("infra_infracfg_ao_reg_clk", "infra_infracfg"),
                      ("apmixedsys_clk", "mt6899-apmixedsys"), ("pericfg_ao_clk", "mt6899-pericfg_ao")]:
    n = node(clocks, label)
    chk(f"{label} ({compat}) disabled, #clock-cells=1", compat in n and 'status = "disabled"' in n)
for label in ("hw_ccf", "mm_hw_ccf"):
    chk(f"{label} syscon disabled", 'status = "disabled"' in node(hwccf, label))
# exatamente 2 phandles, um por no (topckgen spi*_b_sel + apmixedsys
# PLLs), ambos <&hw_ccf> e ambos os nos disabled (acima): phandle
# extra/removido/alvo trocado = FAIL (antes: so apmixedsys, defasado)
chk("hardware-voter = <&hw_ccf> x2 (topckgen+apmixedsys, nenhum outro)",
    clocks.count("mediatek,hardware-voter =") == 2
    and clocks.count("mediatek,hardware-voter = <&hw_ccf>;") == 2
    and "mediatek,hardware-voter = <&hw_ccf>;" in node(clocks, "topckgen_clk")
    and "mediatek,hardware-voter = <&hw_ccf>;" in node(clocks, "apmixedsys_clk"))
chk("no assigned-clock-rates/clock-frequency invented in clocks+hwccf+gpio files",
    not re.search(r"assigned-clock|clock-frequency", clocks + hwccf + gpio))
chk("rodin re-disables &pericfg_ao_clk explicitly",
    re.search(r"&pericfg_ao_clk \{\s*status = \"disabled\";", rodin) is not None)
# rodin.dts e a ultima palavra (merge DTS: ultimo override vence).
# Checar so o dtsi (+ existencia de &pio/&pericfg) deixava flip de
# 1 palavra no rodin (&gpio/&topckgen_clk/... = "okay", ou um
# segundo override no fim do arquivo) passar verde com o no
# habilitado no DTB final. Todo override &label protegido no
# rodin: >=1 explicito, nenhum status top-level != "disabled" e
# nenhum /delete-property/ status (remover o disabled = okay
# implicito). Status de filho aninhado nao conta.
def block_statuses(pat):
    vals, dels = [], 0
    for m in re.finditer(pat, rodin):
        i, depth = m.end(), 1
        while i < len(rodin) and depth:
            depth += (rodin[i] == "{") - (rodin[i] == "}")
            i += 1
        top, d = [], 0
        for ch in rodin[m.end():i - 1]:
            if ch == "{": d += 1
            elif ch == "}": d -= 1
            elif d == 0: top.append(ch)
        top = "".join(top)
        vals += re.findall(r'status\s*=\s*"([^"]*)"', top)
        # status = MACRO (cpp expande p/ "okay") nao casa o regex
        # de aspas: sem sentinela, o disabled anterior creditava
        # e o flip por macro passava verde.
        if len(re.findall(r"\bstatus\s*=", top)) != len(
                re.findall(r'status\s*=\s*"[^"]*"', top)):
            vals.append("<status-sem-aspas>")
        dels += len(re.findall(r"/delete-property/\s*status\s*;", top))
    return vals, dels
for lbl in ("pio", "gpio", "consys", "pericfg_ao_clk", "topckgen_clk",
            "infra_infracfg_ao_reg_clk", "apmixedsys_clk", "hw_ccf", "mm_hw_ccf"):
    vals, dels = block_statuses(r"&" + lbl + r"\s*\{")
    chk(f"rodin &{lbl}: re-disabled, nenhum flip (status={vals} del={dels})",
        bool(vals) and all(v == "disabled" for v in vals) and not dels)
# Override por CAMINHO tambem e ultima palavra: um bloco
# / { soc { pinctrl@10005000 { status = "okay"; }; }; }; no fim do
# rodin mergeia no mesmo no (dtc: ultimo status vence) sem passar
# pelo scan de &label acima -- flip que passava verde com o no
# habilitado no DTB final. Nome@unit protegido redefinido no rodin:
# nenhum status top-level != "disabled", nenhum delete-property.
for lbl, name in (("pio", "pinctrl@10005000"), ("gpio", "gpio@10005000"),
                  ("consys", "consys@18000000"),
                  ("pericfg_ao_clk", "clock-controller@11036000"),
                  ("topckgen_clk", "clock-controller@10000000"),
                  ("infra_infracfg_ao_reg_clk", "clock-controller@10001000"),
                  ("apmixedsys_clk", "clock-controller@1000c000"),
                  ("hw_ccf", "syscon@10320000"), ("mm_hw_ccf", "syscon@1163a000")):
    vals, dels = block_statuses(re.escape(name) + r"\s*\{")
    chk(f"rodin path {name} (&{lbl}): sem flip por caminho (status={vals} del={dels})",
        all(v == "disabled" for v in vals) and not dels)

# Override por referencia de caminho &{/soc/.../nome@unit} tambem e
# ultima palavra no merge DTS, sem passar pelo scan de &label nem
# pelo de nome@unit { acima (&{...gpio@10005000} { status="okay" }
# habilitava o no no DTB final com o gate verde).
protected = {"pinctrl@10005000", "gpio@10005000", "consys@18000000",
             "clock-controller@11036000", "clock-controller@10000000",
             "clock-controller@10001000", "clock-controller@1000c000",
             "syscon@10320000", "syscon@1163a000"}
for m in re.finditer(r"&\{([^}]*)\}\s*\{", rodin):
    base = m.group(1).rstrip("/").rsplit("/", 1)[-1]
    if base not in protected:
        continue
    vals, dels = block_statuses(
        r"&\{" + re.escape(m.group(1)) + r"\}\s*\{")
    chk(f"rodin &{{{m.group(1)}}}: sem flip por referencia "
        f"(status={vals} del={dels})",
        all(v == "disabled" for v in vals) and not dels)

# --- parents unregistered -> -EPROBE_DEFER before any ioremap/registration
chk("topckgen parents_registered() hardcoded false", "mt6899_top_parents_registered(void)\n{\n\treturn false;" in top)
chk("topckgen -EPROBE_DEFER precedes alloc/register/provider",
    0 < top.find("-EPROBE_DEFER") < top.find("mtk_alloc_clk_data")
    < top.find("of_clk_add_hw_provider"))
parents = sorted(set(re.findall(r'"((?:tck_|osc_|mainpll_|univpll_)[a-z0-9_]+)"', top)))
print(f"INFO topckgen unique parents named: {len(parents)} {parents}")
chk("apmixed resolves voter regmap before registering PLLs",
    0 <= apm.find("mtk_clk_get_hwv_regmap")
    < apm.find("mtk_clk_register_plls(&pdev"))

# --- latent risks (WARN, do not fail the lane)
if "carries no mediatek,hardware-voter" in top:
    warns.append("STALE clk-mt6899.c header: says apmixedsys has no hardware-voter phandle; DTS now has <&hw_ccf> (disabled target)")
if "fail\n\t\t\t * hard" in clocks or "fail-\n\t\t\t * closed" in clocks:
    warns.append("CONTRADICTION: mt6899-clocks.dtsi claims disabled hw_ccf makes apmixed probe 'fail hard'; mt6899-hw-ccf-voter.dtsi + apmixed driver header claim defer. Helper mtk_clk_get_hwv_regmap/clk-mtk.h absent from base -> unverifiable here; upstream syscon regmap lookup does not check status, so a lone apmixed flip may vote blind. Treat as NOT fail-closed until helper is audited.")
warns.append("triple-claim: connsys reg[2]/[3] overlap pio gpio+iocfg_rt3 windows; enabling connsys+pio together double-claims even if gpio node stays disabled")
for w in warns: print("WARN " + w)
print(f"RESULT {'FAIL' if fails else 'PASS'} fails={len(fails)} warns={len(warns)}")
sys.exit(1 if fails else 0)
