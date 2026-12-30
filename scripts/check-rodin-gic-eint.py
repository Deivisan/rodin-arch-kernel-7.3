#!/usr/bin/env python3
# Fail-closed: GICv3 + EINT MT6899 (rodin) sem rotear IRQ nenhuma.
# NAO-FLASHABLE, HW=0. Passing autoriza nada: eint/pio/gpio seguem
# disabled, may_unmask() segue -EPERM (touch GPIO9 incluso).
#
# Furo que isto fecha (main 0a52ed093fb8): EINT_MTK_MT6899 dependia
# de EINT_MTK, que exige PINCTRL_MTK{,_MOORE,_PARIS} -- nenhum no
# rodin_defconfig. O objeto mtk-eint-mt6899.o nunca compilava no
# mini-build (so checkpatch) e mtk_eint_mt6899_validate() nao tinha
# chamador: tabela/validator podiam quebrar com CI verde. E o
# mini-build cobrava CONFIG_ARM_GIC=y (v2, select do ARCH_MEDIATEK)
# em vez de CONFIG_ARM_GIC_V3=y, o driver do compatible arm,gic-v3
# do DTS (hoje so vem do select incondicional do ARM64).
#
# Usage: check-rodin-gic-eint.py [--root <repo-root>]
# Arquivo ausente/vazio, drift DTS x header, no habilitado,
# consumidor de &pio/&eint ou assert removido = FAIL, nunca skip.
import argparse
import re
import sys
from pathlib import Path

fails = []


def check(cond, msg):
    if not cond:
        fails.append(msg)


def read(root, rel):
    p = root / rel
    if not p.is_file() or p.stat().st_size == 0:
        fails.append(f"ausente/vazio: {rel}")
        return ""
    return p.read_text(errors="strict")


def strip_comments(txt):
    return re.sub(r"/\*.*?\*/", "", txt, flags=re.S)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)

    dtsi = strip_comments(read(root, "arch/arm64/boot/dts/mediatek/mt6899.dtsi"))
    eint_dtsi = strip_comments(
        read(root, "arch/arm64/boot/dts/mediatek/mt6899-gpio-eint.dtsi"))
    hdr = read(root, "drivers/pinctrl/mediatek/mtk-eint-mt6899.h")
    eint_c = read(root, "drivers/pinctrl/mediatek/mtk-eint-mt6899.c")
    kconfig = read(root, "drivers/pinctrl/mediatek/Kconfig.mt6899")
    defconfig = read(root, "arch/arm64/configs/rodin_defconfig")
    mini = read(root, "scripts/ci/mini-build.sh")

    # GIC: compatible v3, 3 celulas, pai da raiz; redistribuidor presente.
    check('compatible = "arm,gic-v3";' in dtsi, "gic: compatible != arm,gic-v3")
    check("interrupt-controller@c400000" in dtsi, "gic: no ausente")
    check("#interrupt-cells = <3>;" in dtsi, "gic: #interrupt-cells != 3")
    check("interrupt-parent = <&gic>;" in dtsi, "gic: interrupt-parent raiz ausente")
    check("0x0c440000" in dtsi, "gic: redistribuidor ausente")

    # Node-scoped (reposicao-1742/07): substring solta aceitava reg
    # driftado, PPI de manutencao trocada ou status no GIC, desde que
    # as strings existissem em outro no. Extrai o bloco do GIC por
    # chaves e cobra a forma exata vendor, sem ITS/sysirq/cirq: o
    # GICv3 e o unico controlador de IRQ do rodin (HW=0/190).
    def node_block(txt, start):
        i = txt.find(start)
        j = txt.find("{", i) if i >= 0 else -1
        if j < 0:
            return ""
        depth = 0
        for k in range(j, len(txt)):
            if txt[k] == "{":
                depth += 1
            elif txt[k] == "}":
                depth -= 1
                if depth == 0:
                    return txt[j:k + 1]
        return ""

    def regex_blocks(txt, pattern):
        # pattern termina em '\{': bloco a partir dessa chave.
        out = []
        for m in re.finditer(pattern, txt):
            depth = 0
            for k in range(m.end() - 1, len(txt)):
                if txt[k] == "{":
                    depth += 1
                elif txt[k] == "}":
                    depth -= 1
                    if depth == 0:
                        out.append(txt[m.end() - 1:k + 1])
                        break
        return out

    def label_blocks(txt, label):
        # So '&label {' abre bloco; '<&label ...>' e phandle de
        # consumidor e nao pode ser confundido com override.
        return regex_blocks(txt, r"&" + label + r"\s*\{")

    def statuses(blk):
        # Lista de strings inclusive: "okay", "disabled" vale o
        # primeiro no kernel e nao pode escapar da regex de 1 string.
        out = []
        for m in re.finditer(
                r'(?<![\w-])status\s*=\s*'
                r'("[^"]*"(?:\s*,\s*"[^"]*")*)\s*;', blk):
            out += re.findall(r'"([^"]*)"', m.group(1))
        return out

    def status_bad(blk):
        # status = MACRO/<...>: statuses() vazio passava vacuo no
        # all(...) do override. Atribuicao nao provavel = FAIL.
        assigns = len(re.findall(r"(?<![\w-])status\s*=", blk))
        parsed = len(re.findall(
            r'(?<![\w-])status\s*=\s*"[^"]*"'
            r'(?:\s*,\s*"[^"]*")*\s*;', blk))
        return assigns != parsed or any(
            s != "disabled" for s in statuses(blk))

    gic = node_block(dtsi, "gic: interrupt-controller@c400000")
    check(bool(gic), "gic: bloco do no nao extraido")
    for needle, msg in [
        ('compatible = "arm,gic-v3";', "gic: compatible fora do no"),
        ("#interrupt-cells = <3>;", "gic: #interrupt-cells fora do no"),
        ("#address-cells = <2>;", "gic: #address-cells != 2 no no"),
        ("#size-cells = <2>;", "gic: #size-cells != 2 no no"),
        ("#redistributor-regions = <1>;",
         "gic: #redistributor-regions != 1"),
        ("interrupt-controller;", "gic: sem interrupt-controller; no no"),
    ]:
        check(needle in gic, msg)
    check(re.search(r"reg\s*=\s*<0 0x0c400000 0 0x40000>\s*,"
                    r"\s*<0 0x0c440000 0 0x200000>;", gic),
          "gic: reg != dist 0x0c400000/0x40000 + redist 0x0c440000/0x200000")
    check(re.search(r"interrupts\s*=\s*<GIC_PPI 9 IRQ_TYPE_LEVEL_HIGH>;",
                    gic),
          "gic: interrupts != PPI 9 LEVEL_HIGH (manutencao)")
    check("status" not in gic,
          "gic: status presente (disabled mata toda IRQ; okay e drift)")
    check("msi" not in gic, "gic: msi-* sem no ITS provado")
    # Raiz: o interrupt-parent tem que estar no no /, nao so existir
    # em algum consumidor (timer tambem aponta p/ &gic).
    ri, ai = dtsi.find("\n/ {"), dtsi.find("aliases {")
    root_seg = dtsi[ri:ai] if 0 <= ri < ai else ""
    check("interrupt-parent = <&gic>;" in root_seg,
          "raiz: interrupt-parent != <&gic> no no /")
    check("#address-cells = <2>;" in root_seg
          and "#size-cells = <2>;" in root_seg,
          "raiz: #address/#size-cells != 2/2 no no /")

    # pio anuncia interrupt-controller mas segue disabled e SEM
    # mediatek,eint: ligar um sem o outro finge roteamento.
    check("pio: pinctrl@10005000" in dtsi, "pio: no ausente")
    # Furo fechado (lote 0397): o status do pio nunca era cobrado e
    # override &pio/&eint/&gpio em outro mt6899*.dts* tambem nao --
    # flip p/ "okay" (ou "ok", ou /delete-property/ status) no
    # mt6899-rodin.dts ligava o interrupt-controller sem driver
    # EINT com o checker verde. Base: exatamente 1 disabled por no.
    # Override: todo status dentro do bloco tem que ser disabled.
    for blk, msg in [
        (node_block(dtsi, "pio: pinctrl@10005000"),
         "pio: status base != disabled"),
        (node_block(eint_dtsi, "eint: apirq@11ce0000"),
         "eint: status base != disabled"),
        (node_block(eint_dtsi, "gpio: gpio@10005000"),
         "gpio: status base != disabled"),
    ]:
        check(statuses(blk) == ["disabled"], msg)
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    for f in sorted(dts_dir.glob("mt6899*.dts*")):
        txt = strip_comments(f.read_text(errors="strict"))
        check("mediatek,eint" not in txt,
              f"{f.name}: mediatek,eint presente sem driver EINT")
        # Lote 0451: referencia por caminho e redefinicao aninhada
        # mesclam no mesmo no sem usar o label -- &{/soc/
        # pinctrl@10005000} { status = "okay"; } ou / { soc {
        # pinctrl@10005000 { ... } } } flipava com o checker verde,
        # idem consumidor <&{/soc/...}>. Cobra os tres nos por
        # label, por nome e por caminho.
        blocks = [(label, blk) for label in ("pio", "eint", "gpio")
                  for blk in label_blocks(txt, label)]
        for node in ("pinctrl@10005000", "apirq@11ce0000",
                     "gpio@10005000"):
            blocks += [(node, blk) for blk in regex_blocks(
                txt, r"(?<![\w@-])" + re.escape(node) + r"\s*\{")]
            blocks += [(node, blk) for blk in regex_blocks(
                txt, r"&\{\s*/soc/(?:pinctrl@10005000/)?"
                + re.escape(node) + r"\s*\}\s*\{")]
        for label, blk in blocks:
            check(not status_bad(blk),
                  f"{f.name}: {label} status != disabled ou nao "
                  "provavel (flip sem driver EINT/prova)")
            check(not re.search(r"/delete-property/\s*status\s*;",
                                blk),
                  f"{f.name}: {label} /delete-property/ status "
                  "remove o disabled")
        pio_ref = (r"(?:pio|eint|\{\s*/soc/"
                   r"(?:pinctrl@10005000|apirq@11ce0000)"
                   r"(?:/gpio@10005000)?\s*\})")
        check(not re.search(
            r"interrupt-parent\s*=\s*<&" + pio_ref + r">", txt),
            f"{f.name}: consumidor interrupt-parent=&pio/&eint orfao")
        check(not re.search(
            r"interrupts-extended\s*=[^;]*<&" + pio_ref + r">", txt),
            f"{f.name}: consumidor interrupts-extended &pio/&eint orfao")
        # ITS/sysirq/cirq: nenhum no, label ou consumidor sem driver
        # e prova de roteamento (ARM_GIC_V3_ITS=y compilado nao
        # autoriza no ITS; sysirq/cirq nao tem no no MT6899).
        for bad in ("arm,gic-v3-its", "msi-controller",
                    "mediatek,mt6577-sysirq", "mediatek,mt6795-cirq",
                    "mediatek,mt8173-cirq"):
            check(bad not in txt,
                  f"{f.name}: {bad} presente sem prova (ITS/sysirq/cirq)")
        check(not re.search(r"(?m)^\s*(its|sysirq|cirq)\s*:", txt),
              f"{f.name}: label its/sysirq/cirq orfao")
        check(not re.search(
            r"interrupt-parent\s*=\s*<&(its|sysirq|cirq)>", txt),
            f"{f.name}: consumidor interrupt-parent=&its/&sysirq/&cirq")

    # EINT: disabled, SPI 910, 5 instancias, 256 pinos, tabela 152.
    check("eint: apirq@11ce0000" in eint_dtsi, "eint: no ausente")
    check('compatible = "mediatek,mt6983-eint";' in eint_dtsi,
          "eint: compatible drift")
    check("interrupts = <0 910 4>;" in eint_dtsi, "eint: SPI != 910 LEVEL_HIGH")
    check("mediatek,instance-num = <5>;" in eint_dtsi, "eint: instance-num != 5")
    check("mediatek,total-pin-number = <256>;" in eint_dtsi,
          "eint: total-pin-number != 256")
    check(eint_dtsi.count('status = "disabled";') == 2,
          "eint/gpio: esperado exatamente 2 status disabled")
    check('status = "okay";' not in eint_dtsi, "eint/gpio: status okay proibido")

    seg = eint_dtsi[eint_dtsi.index("mediatek,pins ="):]
    seg = seg[:seg.index(";\n")]
    pins = [tuple(map(int, x))
            for x in re.findall(r"<(\d+) (\d+) (\d+) (\d+)>", seg)]
    hpins = [tuple(map(int, x)) for x in
             re.findall(r"MT6899_EINT_PIN\((\d+), (\d+), (\d+), (\d+)\)", hdr)]
    check(len(pins) == 152, f"eint: DTS pins={len(pins)} != 152")
    check(pins == hpins, "eint: tabela DTS != header mtk-eint-mt6899.h")
    ids = [p[0] for p in pins]
    check(ids == sorted(set(ids)), "eint: ids duplicados/fora de ordem")
    check(not any(131 <= i <= 234 for i in ids), "eint: id no gap 131-234")
    check(len({(p[1], p[2]) for p in pins}) == len(pins),
          "eint: (instance,index) duplicado")
    check(all(p[1] < 5 for p in pins), "eint: instance >= 5")
    check(sum(p[3] for p in pins) == 35 and
          all(p[0] < 35 for p in pins if p[3]),
          "eint: debounce fora dos ids 0-34")

    # Kconfig/defconfig: objeto tem que compilar built-in, sem a
    # dependencia morta que o tornava inalcancavel.
    check("select EINT_MTK_MT6899" in kconfig,
          "kconfig: PINCTRL_MT6899 nao seleciona EINT_MTK_MT6899")
    check("depends on EINT_MTK\n" not in kconfig,
          "kconfig: depends on EINT_MTK (inalcancavel no rodin) voltou")
    check(re.search(r"^CONFIG_PINCTRL_MT6899=y$", defconfig, re.M),
          "defconfig: PINCTRL_MT6899=y ausente")
    check(re.search(r"^CONFIG_EINT_MTK_MT6899=y$", defconfig, re.M),
          "defconfig: EINT_MTK_MT6899=y ausente")
    check(not re.search(r"^CONFIG_EINT_MTK=[ym]$", defconfig, re.M),
          "defconfig: EINT_MTK direto seria descartado (dep ausente)")
    check(not re.search(r"^CONFIG_ARM_GIC_V3=", defconfig, re.M),
          "defconfig: ARM_GIC_V3 e promptless (select ARM64), nao pinar")
    check(not re.search(r"^CONFIG_MTK_(SYSIRQ|CIRQ)=[ym]$", defconfig, re.M),
          "defconfig: MTK_SYSIRQ/CIRQ ligado sem no sysirq/cirq no DTS")

    # Validator com chamador + gate de unmask intacto.
    check("late_initcall(mt6899_eint_validate_init);" in eint_c,
          "eint.c: validator sem initcall (orfao)")
    check("return -EPERM;" in eint_c, "eint.c: gate may_unmask -EPERM sumiu")

    # Mini-build chama este checker e cobra objeto/simbolo/asserts.
    for needle, msg in [
        ("check-rodin-gic-eint.py", "mini-build nao chama este checker"),
        ("CONFIG_ARM_GIC_V3=y", "mini-build nao cobra ARM_GIC_V3=y"),
        ("CONFIG_EINT_MTK_MT6899=y", "mini-build nao cobra EINT_MTK_MT6899=y"),
        ("drivers/pinctrl/mediatek/mtk-eint-mt6899.o",
         "mini-build nao compila mtk-eint-mt6899.o"),
        ("mtk_eint_mt6899_validate",
         "mini-build nao confere simbolo do validator no Image"),
        ("CONFIG_MTK_(SYSIRQ|CIRQ)=[ym]",
         "mini-build sem negativo resolvido MTK_SYSIRQ/CIRQ"),
    ]:
        check(needle in mini, msg)

    if fails:
        for f in fails:
            print(f"FAIL gic-eint: {f}", file=sys.stderr)
        return 1
    print("gic-eint OK: GICv3 + EINT disabled, 152 pinos DTS=header, "
          "validator compilado e chamado (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
