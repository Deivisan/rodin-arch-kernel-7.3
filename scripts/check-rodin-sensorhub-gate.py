#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker fail-closed da camada sensorhub (lane 04-sensores rodada2).

Valida fonte real, nao manifesto: gate/parser com recusas e limites,
driver no compatible existente chamando o gate no probe, no DTS e
binding disabled/fechados, simbolo default n sem flip em nenhum
config, doc especifico sem placeholder. Qualquer afrouxamento
(flip HW_PROVEN, activate/read retornando 0, parser sem teto,
compatible inventado, status okay, default y) reprova.
HW=0, NAO-FLASHABLE. Uso: --root <arvore> (default: pai de scripts/).
"""
import argparse
import re
import sys
from pathlib import Path

GATE = "drivers/iio/sensors/rodin-sensorhub-gate.h"
DRIVER = "drivers/iio/sensors/rodin-sensorhub.c"
KCFG = "drivers/iio/sensors/Kconfig.sensorhub"
MKFRAG = "drivers/iio/sensors/Makefile.sensorhub"
DOC = "docs/subsystems/sensores-sensorhub.md"
DTS = "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi"
BINDING = "Documentation/devicetree/bindings/iio/mediatek,mt6899-sensorhub.yaml"
HOST_TEST = "tests/host_test_rodin_sensorhub_gate.c"

# Acesso a hardware/transporte banido na camada inteira: sensor
# atras do SCP nao se le por registrador/barramento/IPI daqui.
BANNED = ["ioremap", "regmap_", "i2c_transfer", "spi_sync",
          "request_firmware", "mbox_send_message", "rpmsg_send",
          "clk_prepare_enable", "regulator_enable", "gpio_set_value",
          "EXPORT_SYMBOL"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(Path(__file__).resolve().parent.parent))
    root = Path(ap.parse_args().root)
    errs = []

    def read(rel):
        p = root / rel
        if not p.is_file() or not p.read_text(errors="replace").strip():
            errs.append(f"ausente/vazio: {rel}")
            return ""
        return p.read_text(errors="replace")

    gate, driver = read(GATE), read(DRIVER)
    kcfg, mkfrag, doc = read(KCFG), read(MKFRAG), read(DOC)
    dts, binding = read(DTS), read(BINDING)
    read(HOST_TEST)

    def need(text, token, where):
        if token not in text:
            errs.append(f"{where}: falta {token!r}")

    # gate: constante pinada, recusas e limites do parser
    need(gate, "#define RODIN_SENSORHUB_HW_PROVEN 0", GATE)
    need(gate, "RODIN_SENSORHUB_VALUE_ABS_MAX\t((int)BIT(20))", GATE)
    need(gate, "RODIN_SENSORHUB_ALS_MAX\t\t((int)BIT(24))", GATE)
    need(gate, "RODIN_SENSORHUB_RATE_HZ_MAX\t1000U", GATE)
    for tok in ["rodin_sensorhub_gate_channels", "rodin_sensorhub_gate_probe",
                "rodin_sensorhub_gate_activate", "rodin_sensorhub_gate_read",
                "rodin_sensorhub_parse_sample", "return -ENODEV",
                "return -EPERM", "return -EOPNOTSUPP", "return -ERANGE",
                "RODIN_SENSORHUB_VALUE_ABS_MAX", "RODIN_SENSORHUB_ALS_MAX",
                "RODIN_SENSORHUB_RATE_HZ_MAX", "RODIN_SENSORHUB_FRAME_MAX",
                "LSM6DSVQ", "QMC6308", "TSL2522"]:
        need(gate, tok, GATE)
    if re.search(r"gate_activate[\s\S]{0,400}?return 0;", gate):
        errs.append(f"{GATE}: activate retornando 0")
    if re.search(r"gate_read[\s\S]{0,300}?return 0;", gate):
        errs.append(f"{GATE}: read retornando 0")

    # driver: compatible existente (nunca inventado), gate no probe
    need(driver, '.compatible = "mediatek,mt6899-sensorhub"', DRIVER)
    need(driver, "rodin_sensorhub_gate_probe(enabled, foreign, false,",
         DRIVER)
    # Forma DT exata no probe: scan do no + foreign so de !shape_ok
    # (forjar foreign=false reabria reg/clocks/filho inventados).
    need(driver, 'rodin_dt_shape_scan(np,\n'
                 '\t\t\t\t    rodin_sensorhub_of_match[0].compatible,\n'
                 '\t\t\t\t    "sensorhub")',
         DRIVER)
    need(gate, "if (foreign)\n\t\treturn -EINVAL;", GATE)
    if len(re.findall(r"\bforeign\s*=", driver)) != 1 or \
            driver.count("foreign = !shape_ok;") != 1:
        errs.append(f"{DRIVER}: foreign forjavel (forma DT sem recusa)")
    need(driver, "rodin_sensorhub_gate_activate", DRIVER)
    need(driver, "rodin_sensorhub_gate_read", DRIVER)
    need(driver, "module_platform_driver", DRIVER)
    for comp in re.findall(r'\.compatible = "([^"]+)"', driver):
        if comp != "mediatek,mt6899-sensorhub":
            errs.append(f"{DRIVER}: compatible inventado {comp!r}")
    for tok in BANNED:
        if tok in driver or tok in gate:
            errs.append(f"token banido {tok!r} na camada sensorhub")

    # fragmentos: simbolo unico, default n, obj- casando com a fonte
    if kcfg.count("config RODIN_MT6899_SENSORHUB") != 1:
        errs.append(f"{KCFG}: config RODIN_MT6899_SENSORHUB != 1x")
    need(kcfg, "\tdefault n", KCFG)
    if re.search(r"^\s*default\s+[ym]\b", kcfg, re.M):
        errs.append(f"{KCFG}: default y/m sem prova/HW")
    need(mkfrag, "obj-$(CONFIG_RODIN_MT6899_SENSORHUB) += "
                 "sensors/rodin-sensorhub.o", MKFRAG)

    # nenhum flip: simbolo e IIO off em defconfig e fragmentos
    cfgdir = root / "arch/arm64/configs"
    cfgs = sorted(cfgdir.glob("*.config")) + [cfgdir / "rodin_defconfig"]
    for cfg in cfgs:
        if not cfg.is_file():
            continue
        for line in cfg.read_text(errors="replace").splitlines():
            if re.match(r"CONFIG_(RODIN_MT6899_SENSORHUB|IIO)=[ym]$", line):
                errs.append(f"flip sem prova: {line} em {cfg.name}")
    frag = read("arch/arm64/configs/rodin-73-scp-sensorhub.config")
    need(frag, "# CONFIG_IIO is not set", "rodin-73-scp-sensorhub.config")
    need(frag, "# CONFIG_RODIN_MT6899_SENSORS is not set",
         "rodin-73-scp-sensorhub.config")

    # DTS/binding: forma exata, nao so disabled/reg-less. O regex
    # antigo deixava passar clocks/mboxes/filho/duplicado: props
    # de topo tem que ser exatamente [compatible, status], nesta
    # ordem, sem filho (contagem de chaves, nao non-greedy).
    node = ""
    m = re.search(r"sensorhub:\s*sensorhub\s*\{", dts)
    if m:
        depth = 0
        for i in range(m.end() - 1, len(dts)):
            depth += (dts[i] == "{") - (dts[i] == "}")
            if depth == 0:
                node = dts[m.end():i]
                break
    props = re.findall(r"(?m)^\s*([\w#,.-]+)\s*(?:=|;)", node)
    if props != ["compatible", "status"] or "{" in node or \
            node.count('compatible = "mediatek,mt6899-sensorhub";') != 1 or \
            node.count('status = "disabled";') != 1:
        errs.append(f"{DTS}: no sensorhub fora da forma exata "
                    f"(props={props}, filho={'{' in node})")
    if 'status = "okay"' in dts:
        errs.append(f"{DTS}: status okay sem provider/prova")
    need(binding, "const: mediatek,mt6899-sensorhub", BINDING)
    need(binding, "const: disabled", BINDING)
    need(binding, "unevaluatedProperties: false", BINDING)
    bprops = re.findall(r"(?m)^  ([\w#,.-]+):$", binding)
    if bprops != ["compatible", "status"]:
        errs.append(f"{BINDING}: properties {bprops} != "
                    "[compatible, status] (binding aberto)")

    # doc especifico: topologia, semantica, limites, travas
    for tok in ["NAO-FLASHABLE", "HW=0", "LSM6DSVQ", "QMC6308", "TSL2522",
                "-ENODEV", "-EPERM", "-EOPNOTSUPP", "tinysys",
                "forma DT exata",
                "nao credita celula"]:
        need(doc, tok, DOC)
    if re.search(r"TODO|placeholder|Lorem", doc, re.I):
        errs.append(f"{DOC}: placeholder")

    if errs:
        for e in errs:
            print(f"FAIL sensorhub-gate: {e}", file=sys.stderr)
        return 1
    print("sensorhub-gate OK: gate/parser fail-closed, no disabled, "
          "simbolo off, HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main())
