#!/usr/bin/env python3
"""Checker wifi-bt MT6899 7.3: C x DTS x Kconfig/config, fail-closed.
Uso: check-rodin-wifi-bt.py [tree] -> PASS_OFFLINE (0) ou FAIL (1).
Movido de wifi-bt-checker.py (raiz, fora do ratchet de orfaos) p/
scripts/ (noite-0650 lane06). DTS real e mt6899-connsys.dtsi (wifi
aninhado em consys, bt irmao, connfem/FEM disabled): o checker antigo
lia mt6899-wifi-bt.dtsi inexistente, exigia exatamente 2 disabled no
arquivo inteiro, casava '"okay"' no comentario do header e lia o EMI
do consys (0xc00000) em vez do wifi (0x1400000) -- FAIL sempre.
Nunca autoriza flash/HW: authorizes=False, hw=0 sempre."""
import re, sys
from pathlib import Path

FORBIDDEN = ["ioremap", "devm_ioremap", "clk_prepare", "clk_enable",
             "regulator_enable", "request_irq", "devm_request_irq",
             "request_firmware", "gpio_request", "power_domain",
             "cfg80211_register", "hci_register", "register_netdev",
             "wmt", "flavor-bin",
             # caca-fix-1302: APIs alternativas que passavam (B4/B4b)
             "of_iomap", "devm_request_threaded_irq",
             "request_threaded_irq", "wiphy_", "ieee80211_",
             "cfg80211", "hci_", "rfkill", "clk_get",
             "regulator_get", "gpio_", "pinctrl_", "dma_",
             # init extra / troca de registro (B11/B11b)
             "module_init", "module_exit", "__init", "__exit",
             "initcall"]
DTS_REL = "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi"

def probe_returns_ok(c):
    # noite-1109-c3 lane09: so banir "return 0;\n}" no fim deixava
    # passar early "return 0;"/"return (0);" antes da recusa final
    # (bind liberado com -EOPNOTSUPP inalcancavel). Todo return do
    # probe tem que ser -E* e o ultimo -EOPNOTSUPP, como o checker
    # modem-ccci ja exige (return 0 banido no driver inteiro).
    code = re.sub(r"//.*", "", re.sub(r"/\*.*?\*/", "", c, flags=re.S))
    m = re.search(r"_probe\(struct platform_device \*\w+\)\s*\{", code)
    if not m:
        return False
    depth, body = 0, None
    for i in range(m.end() - 1, len(code)):
        if code[i] == "{":
            depth += 1
        elif code[i] == "}":
            depth -= 1
            if depth == 0:
                body = code[m.end() - 1:i + 1]
                break
    if body is None:
        return False
    rets = [r.strip() for r in re.findall(r"return\s+([^;]+);", body)]
    # -EPROBE_DEFER (guarda de IRQ, lane05) tem underscore: -E[A-Z_]+
    return bool(rets) and rets[-1] == "-EOPNOTSUPP" and all(
        re.fullmatch(r"-E[A-Z_]+", r) for r in rets)

def check(tree: Path):
    errs = []
    drv = tree / "drivers/net/wireless/mediatek/mt6899-wifi-bt"
    try:
        c = (drv / "mtk-wifi-bt-mt6899.c").read_text()
        h = (drv / "mtk-wifi-bt-mt6899.h").read_text()
        kc = (drv / "Kconfig").read_text()
        mk = (drv / "Makefile").read_text()
        dts = (tree / DTS_REL).read_text()
        cfg = (tree / "arch/arm64/configs/rodin-73-wifi-bt.config").read_text()
        defcfg = (tree / "arch/arm64/configs/rodin_defconfig").read_text()
        mini = (tree / "scripts/ci/mini-build.sh").read_text()
        inject = (tree / "scripts/ci/inject_mt6899_overlay.py").read_text()
        series = (tree / "patches/rodin/series").read_text().splitlines()
    except OSError as e:
        return [f"arquivo ausente: {e.filename}"]
    def node(label):
        # texto do no ate o status dele (regs/irqs/emi vem antes)
        if label not in dts:
            return ""
        return dts.split(label, 1)[1].split("status", 1)[0]
    def node_status(label):
        if label not in dts:
            return None
        m = re.search(r'status\s*=\s*"(\w+)"', dts.split(label, 1)[1])
        return m.group(1) if m else None
    # fail-closed estrutural: wifi+bt disabled, nenhum status okay
    # no arquivo (comentario citando "okay" nao e flip)
    for label in ("wifi: wifi@", "bt: bt@"):
        if node_status(label) != "disabled":
            errs.append(f"DTS: {label} deve ser disabled"
                        f" (={node_status(label)})")
    if re.search(r'status\s*=\s*"okay"', dts):
        errs.append('DTS: status = "okay" proibido (flip sem provider)')
    # lane2-2246: forma DT exata do no wifi, allowlist fechada.
    # Antes era denylist/golden pontual e node() cortava no 1o
    # status: clocks/power-domains/resets no wifi, flavor-bin ou
    # prop generica/booleana apos o status, compatible duplicado
    # e filho extra passavam neste gate (binding rejeita, o
    # checker nao). Corpo inteiro brace-matched, sem comentarios:
    # statements top-level exatamente nesta ordem, nenhum filho.
    def wifi_shape():
        code = re.sub(r"//.*", "",
                      re.sub(r"/\*.*?\*/", "", dts, flags=re.S))
        i = code.find("wifi: wifi@18000000 {")
        if i < 0:
            return None
        j, depth, body = code.find("{", i), 0, None
        for k in range(j, len(code)):
            if code[k] == "{":
                depth += 1
            elif code[k] == "}":
                depth -= 1
                if depth == 0:
                    body = code[j + 1:k]
                    break
        if body is None or "{" in body or "}" in body:
            return ["<filho-ou-sem-fecho>"]
        return [s.strip().split("=", 1)[0].strip()
                for s in body.split(";") if s.strip()]
    if wifi_shape() != ["compatible", "reg", "reg-names",
                        "interrupts", "emi-addr", "emi-size",
                        "emi-alignment", "emi-max-addr", "status"]:
        errs.append("DTS: wifi forma exata violada (allowlist "
                    f"fechada, sem prop/filho extra): {wifi_shape()}")
    # Build gate exato (noite-1035 lane06): substring deixava passar
    # obj-y extra ao lado da linha gated e flip so no defconfig.
    for label, txt in (("config", cfg), ("defconfig", defcfg)):
        if txt.count("# CONFIG_MTK_WIFI_BT_MT6899 is not set") != 1 or \
                re.search(r"CONFIG_MTK_WIFI_BT_MT6899=[ym]", txt):
            errs.append(f"{label}: MTK_WIFI_BT_MT6899 deve estar "
                        "not set exatamente uma vez")
    kc_code = [ln.strip() for ln in kc.splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    if kc_code.count("config MTK_WIFI_BT_MT6899") != 1 or \
            not any(ln.startswith("tristate ") for ln in kc_code) or \
            [ln for ln in kc_code if ln.startswith("depends on")] != [
                "depends on ARCH_MEDIATEK || COMPILE_TEST",
                "depends on OF"] or \
            any(ln.startswith(("default", "select", "imply"))
                for ln in kc_code):
        errs.append("Kconfig: tristate unico, depends exatos, "
                    "sem default/select/imply")
    obj_lines = [ln.strip() for ln in mk.splitlines()
                 if re.match(r"[\w$(){}-]+\s*[-+:]?=", ln.strip())]
    if obj_lines != ["obj-$(CONFIG_MTK_WIFI_BT_MT6899) += "
                     "mtk-wifi-bt-mt6899.o"]:
        errs.append(f"Makefile: unica linha obj gated exata: {obj_lines}")
    if c.count("return -EOPNOTSUPP;") != 1:
        errs.append("probe: exatamente um return -EOPNOTSUPP (recusa bind)")
    if not probe_returns_ok(c):
        errs.append("probe: todo return -E*, ultimo -EOPNOTSUPP "
                    "(early return 0 = bind liberado)")
    code = re.sub(r"/\*.*?\*/", "", c, flags=re.S)
    code = re.sub(r"//.*", "", code)
    for tok in FORBIDDEN:
        if tok in code:
            errs.append(f"codigo proibido nesta fase: {tok}")
    # Guardas runtime do probe (lanes-1149 lane05): o checker offline
    # ja cruzava C x DTS, mas o probe so validava regs -- DTB com IRQ
    # trocada, reg-names drift ou emi-addr patchado pelo bootloader
    # passava como "DT validated". Remover qualquer guarda falha.
    for tok in ("of_irq_count(np) != ARRAY_SIZE(data->irqs)",
                "virq == -EPROBE_DEFER",
                "irqd_to_hwirq(irq_data) != data->irqs[i] + 32",
                "irq_dispose_mapping(virq)",
                "strcmp(res->name, data->regs[i].name)",
                'of_property_read_u32(np, "emi-addr", &val)',
                'of_property_present(np, "emi-size")'):
        if tok not in code:
            errs.append(f"guarda runtime ausente no probe: {tok}")
    # Lane19: primario 0133 + guard 0136 na series, objeto exigido
    # por nome em OBJECTS, checker rodando no mini-build e descida
    # compile-only no inject; sem isso wifi-bt volta a latente.
    for patch in ("0133-net-wireless-mediatek-add-MT6899-wifi-bt-skeleton.patch",
                  "0136-net-wireless-mediatek-mt6899-wifi-bt-firmware-wmt-guard.patch"):
        if series.count(patch) != 1:
            errs.append(f"series: {patch} exatamente uma vez")
    obj = "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.o"
    if mini.count("\t" + obj + "\n") != 1:
        errs.append("mini-build: objeto wifi-bt ausente/duplicado em OBJECTS")
    if 'python3 "$ROOT/scripts/check-rodin-wifi-bt.py" "$ROOT"' not in mini:
        errs.append("mini-build: checker wifi-bt nao roda no gate")
    if "drivers/net/wireless/mediatek/mt6899-wifi-bt/mtk-wifi-bt-mt6899.c" not in mini:
        errs.append("mini-build: overlay nao copia fonte wifi-bt")
    for line in ("obj-y += wireless/", "obj-y += mediatek/",
                 "obj-y += mt6899-wifi-bt/"):
        if line not in inject:
            errs.append(f"inject: descida compile-only ausente: {line}")
    # Guard firmware (0136, issue #38): descricao validada
    # primeiro (reg/IRQ/EMI), depois a recusa de firmware.
    # Sem firmware auditado nao defer: ausente ou presente
    # (blob vendor nao auditado) recusa -EOPNOTSUPP via
    # goto refuse; consys ausente/disabled recusa -ENODEV.
    # 1x return -EPROBE_DEFER = so o IRQ controller nao pronto.
    # Nenhum blob (.bin/.fw) declarado no codigo.
    guard = ["of_device_is_available(np)",
             '"mediatek,mt6899-consys"',
             'of_property_read_string(np, "firmware-name"']
    pos = [c.find(tok) for tok in guard]
    if any(p < 0 for p in pos) or pos != sorted(pos) or \
            c.count("return -EPROBE_DEFER;") != 1 or \
            pos[-1] < c.find("of_irq_count(np)") or \
            "no audited firmware" not in c or \
            "unaudited vendor firmware-name" not in c or \
            "unaudited wiring" not in c or \
            "goto refuse;" not in c or "deferring" in c:
        errs.append("guard firmware ausente/fora de ordem")
    if re.search(r'"[^"]*\.(bin|fw)"', c):
        errs.append("firmware blob declarado no driver")
    for sym in ("CFG80211", "BT", "MTK_COMBO", "WLAN_VENDOR_MEDIATEK"):
        if defcfg.count(f"# CONFIG_{sym} is not set") != 1 or \
                re.search(rf"CONFIG_{sym}=[ym]", defcfg):
            errs.append(f"defconfig: CONFIG_{sym} deve ficar not set")
    if "NAO-FLASHABLE" not in c or "NAO-FLASHABLE" not in dts:
        errs.append("marcador NAO-FLASHABLE ausente")
    # tabelas C x DTS
    def c_regs(arr):
        if arr not in c:
            return []
        body = c.split(arr, 1)[1].split("};", 1)[0]
        return [(n, int(a, 16), int(s, 16)) for n, a, s in re.findall(
            r'\{\s*"([a-z0-9_]+)",\s*(0x[0-9a-f]+),\s*(0x[0-9a-f]+)\s*\}', body)]
    def dts_regs(label):
        return [(int(a, 16), int(s, 16)) for a, s in re.findall(
            r"<0 (0x[0-9a-f]+) 0 (0x[0-9a-f]+)>", node(label))]
    def dts_irqs(label):
        return [int(x) for x in re.findall(r"GIC_SPI (\d+)", node(label))]
    wifi, bt = c_regs("mt6899_wifi_regs"), c_regs("mt6899_bt_regs")
    if [(a, s) for _, a, s in wifi] != dts_regs("wifi: wifi@"):
        errs.append("wifi regs C != DTS")
    if [(a, s) for _, a, s in bt] != dts_regs("bt: bt@"):
        errs.append("bt regs C != DTS")
    if len(wifi) != 1 or len(bt) != 7:
        errs.append(f"contagem regs wifi={len(wifi)} bt={len(bt)} (esperado 1/7)")
    names = [n for n, _, _ in wifi + bt]
    if len(set(names)) != len(names):
        errs.append("nomes de reg duplicados")
    for kind, label in (("wifi", "wifi: wifi@"), ("bt", "bt: bt@")):
        m = re.search(rf'\.kind = "{kind}".*?\.irqs = \{{ (\d+), (\d+) \}}', c, re.S)
        if not m or [int(m.group(1)), int(m.group(2))] != dts_irqs(label):
            errs.append(f"{kind} IRQs C != DTS")
    all_irqs = dts_irqs("wifi: wifi@") + dts_irqs("bt: bt@")
    if len(set(all_irqs)) != 4 or 0 in all_irqs:
        errs.append("IRQs wifi+bt devem ser 4 SPIs distintos nao-zero")
    # EMI wifi C x no wifi do DTS (consys pai tem EMI proprio antes)
    wifi_node = node("wifi: wifi@")
    for field, prop in (("emi_size", "emi-size"), ("emi_alignment", "emi-alignment"),
                        ("emi_max_addr", "emi-max-addr")):
        cm = re.search(rf"\.{field} = (0x[0-9a-f]+)", c)
        dm = re.search(rf"{prop} = <(0x[0-9a-f]+)>", wifi_node)
        if not cm or not dm or int(cm.group(1), 16) != int(dm.group(1), 16):
            errs.append(f"EMI {field} C != DTS wifi")
    em = re.search(r"\.emi_size = (0x[0-9a-f]+)", c)
    am = re.search(r"\.emi_alignment = (0x[0-9a-f]+)", c)
    if not em or not am:
        errs.append("EMI wifi ausente no C")
    else:
        emi, al = int(em.group(1), 16), int(am.group(1), 16)
        if not al or al & (al - 1) or emi < al:
            errs.append("EMI alignment nao pot2 ou maior que emi_size")
    if c.count(".emi_size = 0,") != 1:
        errs.append("bt deve ter emi_size=0 (sem janela EMI propria)")
    code_h = re.sub(r"/\*.*?\*/", "", c + h, flags=re.S)
    for tok in ("bd_addr", "mac_addr", "ssid", "regdom", "country_code",
                "channels"):
        if tok in code_h:
            errs.append(f"identidade/RF inventado: {tok}")
    # caca-fix-1302 (bypasses caca-1253): forma exata/whitelist/golden.
    # Token solto nao basta: guarda invertida/morta mantem o token,
    # drift conjunto C+DTS mantem a igualdade e linha extra no
    # Makefile/Kconfig nao casa o regex de obj/default. Valores
    # golden sao os vendor ja transcritos acima (IRQ/EMI/regs).
    mk_code = [ln.strip() for ln in mk.splitlines()
               if ln.strip() and not ln.strip().startswith("#")]
    if mk_code != ["obj-$(CONFIG_MTK_WIFI_BT_MT6899) += "
                   "mtk-wifi-bt-mt6899.o"]:
        errs.append(f"Makefile: whitelist exata violada: {mk_code}")
    if kc_code != ["config MTK_WIFI_BT_MT6899",
                   'tristate "MediaTek MT6899 Wi-Fi/BT child '
                   'skeleton (fail-closed)"',
                   "depends on ARCH_MEDIATEK || COMPILE_TEST",
                   "depends on OF", "help",
                   "Vendor reg/IRQ tables for the MT6899 "
                   "wifi@18000000 and",
                   "bt@18800000 child nodes, with DT validation "
                   "and a probe",
                   "that always refuses to bind.  Provides no "
                   "Wi-Fi, no",
                   "Bluetooth, no firmware loading and no RF "
                   "state.",
                   "If unsure, say N."]:
        errs.append("Kconfig: whitelist exata violada "
                    "(def_tristate/source/default/select extra)")
    includes = re.findall(r"(?m)^#include\s+(\S+)$", c)
    if includes != ["<linux/err.h>", "<linux/irq.h>",
                    "<linux/kernel.h>", "<linux/module.h>",
                    "<linux/of.h>", "<linux/of_irq.h>",
                    "<linux/platform_device.h>", "<linux/string.h>",
                    "<linux/types.h>", '"mtk-wifi-bt-mt6899.h"']:
        errs.append(f"C: includes fora da whitelist: {includes}")
    for forma in ("if (of_irq_count(np) != ARRAY_SIZE(data->irqs))",
                  "strcmp(res->name, data->regs[i].name) ||",
                  'if (of_property_read_u32(np, "emi-addr", &val) '
                  "|| val)",
                  ".probe = mtk_wifi_bt_mt6899_probe,",
                  "static int mtk_wifi_bt_mt6899_probe("
                  "struct platform_device *pdev)",
                  "module_platform_driver("
                  "mtk_wifi_bt_mt6899_driver);"):
        if code.count(forma) != 1:
            errs.append(f"C: forma exata ausente/duplicada: {forma}")
    for morta in ("!strcmp", "!(of_", "if (0", "if (1", "0 &&", "1 ||"):
        if morta in code:
            errs.append(f"C: guarda invertida/morta: {morta}")
    dts_code = re.sub(r"//.*", "",
                      re.sub(r"/\*.*?\*/", "", dts, flags=re.S))
    for tok in ("/delete-property/", "/delete-node/"):
        if tok in dts_code:
            errs.append(f"DTS: {tok} proibido (apaga status disabled)")
    if re.search(r"(?m)^\s*&[a-z]", dts_code):
        errs.append("DTS: override &label proibido neste fragmento")
    if dts_code.count("emi-addr = <0>;") != 2 or \
            re.search(r"emi-addr = <(?!0>;)", dts_code):
        errs.append("DTS: emi-addr consys+wifi deve ser <0> exato")
    golden_irqs = {"wifi: wifi@": [437, 430], "bt: bt@": [431, 441]}
    for label, want in golden_irqs.items():
        if dts_irqs(label) != want:
            errs.append(f"DTS: IRQs golden {label} != {want}")
    if len(re.findall(r"GIC_SPI \d+ IRQ_TYPE_LEVEL_HIGH",
                      dts_code)) != 4 or "IRQ_TYPE_EDGE" in dts_code:
        errs.append("DTS: 4 IRQs IRQ_TYPE_LEVEL_HIGH exatas")
    if wifi != [("wifi", 0x18000000, 0x700000)] or bt != [
            ("bgfsys", 0x18800000, 0x1000),
            ("conn_infra_rgu", 0x18000000, 0x1000),
            ("conn_infra_cfg", 0x18001000, 0x1000),
            ("sys_ram", 0x18051000, 0x1000),
            ("conn_host_csr_top", 0x18060000, 0x1000),
            ("bgfsys_hw_info", 0x18812000, 0x1000),
            ("coninfra_cfg_ao", 0x10001000, 0x1000)]:
        errs.append("C: regs golden wifi/bt divergem do vendor")
    for campo, valor in (("emi_size", "0x1400000"),
                         ("emi_alignment", "0x1000000"),
                         ("emi_max_addr", "0xc0000000")):
        if f".{campo} = {valor}," not in c:
            errs.append(f"C: EMI golden .{campo} != {valor}")
    for prop, valor in (("emi-size", "0x1400000"),
                        ("emi-alignment", "0x1000000"),
                        ("emi-max-addr", "0xc0000000")):
        if f"{prop} = <{valor}>;" not in wifi_node:
            errs.append(f"DTS: EMI golden wifi {prop} != {valor}")
    def dts_strings(label, prop):
        m = re.search(rf'{prop} = ((?:"[^"]*"(?:,\s*)?)+);',
                      node(label))
        return re.findall(r'"([^"]*)"', m.group(1)) if m else []
    if dts_strings("wifi: wifi@", "compatible") != ["mediatek,wifi"] or \
            dts_strings("bt: bt@", "compatible") != ["mediatek,bt"] or \
            dts_strings("wifi: wifi@", "reg-names") != ["wifi"] or \
            dts_strings("bt: bt@", "reg-names") != [
                n for n, _, _ in bt]:
        errs.append("DTS: compatible/reg-names golden wifi/bt")
    return errs

if __name__ == "__main__":
    tree = (Path(sys.argv[1]) if len(sys.argv) > 1
            else Path(__file__).resolve().parents[1])
    errs = check(tree)
    if errs:
        print("FAIL " + "; ".join(errs)); sys.exit(1)
    print("PASS_OFFLINE wifi-bt fail-closed disabled authorizes=False hw=0 NAO-FLASHABLE")
