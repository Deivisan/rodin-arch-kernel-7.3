#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Gate fail-closed vibrator/haptics rodin (MT6899), NAO-FLASHABLE.

Evidencia no repo (main 991ab3a): o unico sinal de AW869x e o
CONFIG_INPUT_AW86927=m herdado no defconfig/seed e o compatible
awinic,aw86927 na lista do checker de DTB; nao ha registro vendor
com barramento I2C, endereco, regulator-supply ou GPIO de reset,
e o binding mediatek,mt6368 nao descreve filho vibrator nenhum.
Sem essa fonte, descrever no AW86927 (mesmo disabled, com reg
chutado) ou vibrator MT6368 seria inventar hardware. Este gate
trava a AUSENCIA documentada:
  - drivers de vibrator pinados off (defconfig, seed, fragmento
    espelho e allowlist resolvida): AW86927/PWM_VIBRA/PWM_BEEPER;
  - gpio-keys + pwm-vibrator descritos disabled no dtsi, sem
    reg/pwms/supply/gpios/interrupts/clocks/pinctrl inventados;
    o dtsi inteiro tem forma exata (dois nos, compatible unico e
    status disabled, zero prop/filho extra): contagem de strings
    deixava passar gpios puro, fallback extra, prop generica e
    filho sem status (mutantes executados);
  - nenhuma reabertura de gpio-keys/pwm-vibrator fora da
    definicao auditada: censo dos tokens dos dois nos em
    TODOS os DTS/DTSI/DTSO mediatek (so definicao no dtsi e
    re-disable exato de cada label na placa) -- override
    &rodin_pwm_vibrator{status="okay";} na placa, path-merge
    &{/vibrator}, merge aninhado ou fragmento nao lido aqui
    religavam o no sem tocar no dtsi de forma exata e
    passavam (mutante executado);
  - nenhum no awinic,aw86927 no DTS (okay sem provider I2C e
    regulator provados reprova; disabled tambem, ate o gate
    ser levantado com fonte vendor + OK do Deivison);
  - nenhum binding-gate local reivindicando awinic,aw86927: o
    compatible ja e do binding upstream e duplicar o schema gera
    Duplicate compatible no dt-mk-schema; a ausencia e travada
    aqui, sem schema local nem warning mascarado na allowlist.
Usage: check-rodin-haptics-vibrator.py [--root <repo-root>]
"""
import argparse
import re
import sys
from pathlib import Path

OFF = ("INPUT_AW86927", "INPUT_PWM_VIBRA", "INPUT_PWM_BEEPER")
BINDING = "Documentation/devicetree/bindings/input/" \
          "awinic,aw86927-rodin-gate.yaml"
FILES = {
    "defconfig": "arch/arm64/configs/rodin_defconfig",
    "seed": "arch/arm64/configs/seed-off.config",
    "fragment": "arch/arm64/configs/rodin-73-input-haptics.config",
    "dtsi": "arch/arm64/boot/dts/mediatek/mt6899-input-haptics.dtsi",
    "dts": "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "expected": "scripts/ci/dt-binding-expected.txt",
    "warnings": "scripts/ci/dt-binding-warnings-allowed.txt",
    "allowlist": "scripts/ci/resolved-config-allowlist.txt",
}
ARMING = re.compile(
    r"^\s*(reg|pwms|pwm-names|interrupts|clocks|clock-names|"
    r"pinctrl-\d+|pinctrl-names|[a-z0-9-]+-supply|"
    r"[a-z0-9-]+-gpios?)\s*=", re.M)
# Forma exata do dtsi (comentarios removidos): qualquer token a
# mais/menos reprova -- prop extra, filho extra, fallback de
# compatible ou gpios puro nao passam por contagem de strings.
EXACT_DTSI = re.compile(
    r"\A\s*/\s*\{\s*"
    r"rodin_gpio_keys\s*:\s*gpio-keys\s*\{\s*"
    r'compatible\s*=\s*"gpio-keys"\s*;\s*'
    r'status\s*=\s*"disabled"\s*;\s*\}\s*;\s*'
    r"rodin_pwm_vibrator\s*:\s*vibrator\s*\{\s*"
    r'compatible\s*=\s*"pwm-vibrator"\s*;\s*'
    r'status\s*=\s*"disabled"\s*;\s*\}\s*;\s*'
    r"\}\s*;\s*\Z")


def fail(msg):
    print(f"FAIL haptics-vibrator: {msg}", file=sys.stderr)
    return 1


def strip_comments(text):
    text = re.sub(r"/\*.*?\*/", " ", text, flags=re.S)
    return re.sub(r"//[^\n]*", " ", text)


def blocks(text, pattern):
    """Corpos {..} de cada bloco iniciado por regex (conta chaves)."""
    bodies = []
    for m in re.finditer(pattern, text):
        i = text.index("{", m.start())
        depth = 0
        for j in range(i, len(text)):
            depth += (text[j] == "{") - (text[j] == "}")
            if depth == 0:
                bodies.append(text[i + 1:j])
                break
    return bodies


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    root = Path(ap.parse_args().root)
    text = {}
    for key, rel in FILES.items():
        path = root / rel
        if not path.is_file() or not path.stat().st_size:
            return fail(f"ausente/vazio: {rel}")
        text[key] = path.read_text(errors="strict")

    for key in ("defconfig", "seed", "fragment"):
        lines = text[key].splitlines()
        for sym in OFF:
            pin = f"# CONFIG_{sym} is not set"
            if lines.count(pin) != 1:
                return fail(f"{key}: pin exato x{lines.count(pin)} "
                            f"(esperado 1): {pin}")
            if any(re.match(rf"^CONFIG_{sym}=", ln) for ln in lines):
                return fail(f"{key}: CONFIG_{sym} ligado apesar do pin")
    for sym in OFF:
        if re.search(rf"^CONFIG_{sym}=", text["allowlist"], re.M):
            return fail(f"allowlist resolvida com CONFIG_{sym} ligado")

    dtsi = strip_comments(text["dtsi"])
    if not EXACT_DTSI.match(dtsi):
        return fail("mt6899-input-haptics.dtsi fora da forma exata "
                    "(gpio-keys+pwm-vibrator disabled, compatible "
                    "unico, zero prop/filho extra)")
    if '"okay"' in dtsi:
        return fail("status okay no mt6899-input-haptics.dtsi")
    for comp in ("gpio-keys", "pwm-vibrator"):
        if dtsi.count(f'compatible = "{comp}"') != 1:
            return fail(f"compatible {comp} x"
                        f"{dtsi.count(chr(34) + comp + chr(34))} no dtsi")
    if dtsi.count('status = "disabled"') != 2:
        return fail("gpio-keys/pwm-vibrator sem status disabled exato")
    m = ARMING.search(dtsi)
    if m:
        return fail(f"propriedade de provider inventada no dtsi: "
                    f"{m.group(1)} (sem fonte vendor, nao descrever)")
    for key in ("dtsi", "dts"):
        body = strip_comments(text[key]).lower()
        if "aw869" in body:
            return fail(f"no awinic,aw86927 em {key}: gate de ausencia "
                        f"vigente (sem bus/addr/regulator provados, "
                        f"okay ou disabled reprova)")
        if "mt6368-vibrator" in body or "mt6368,vibrator" in body:
            return fail(f"vibrator MT6368 inventado em {key} "
                        f"(binding mt6368 nao tem filho vibrator)")

    # Censo de reabertura: a forma exata acima so trava o
    # dtsi; o dts da placa so era varrido p/ aw869/mt6368, entao
    # um 2o &rodin_pwm_vibrator{status="okay";} na placa (ou
    # path-merge &{/vibrator}, merge aninhado /{vibrator{...}},
    # /delete-node/ ou override em fragmento mediatek nao lido
    # aqui) religava o vibrator/gpio-keys sem reprovar. Token
    # dos dois nos so pode existir nos pontos auditados, na
    # quantidade exata (dtsi: labels x1, gpio-keys x2 = nome +
    # compatible, pwm-vibrator x1, vibrator x1 = nome do no;
    # placa: so o re-disable de cada label).
    tokens = {
        "rodin_gpio_keys": r"\brodin_gpio_keys\b",
        "rodin_pwm_vibrator": r"\brodin_pwm_vibrator\b",
        "gpio-keys": r"\bgpio-keys\b",
        "pwm-vibrator": r"\bpwm-vibrator\b",
        "vibrator": r"(?<![\w-])vibrator(?![\w-])",
    }
    allowed = {
        FILES["dtsi"]: {"rodin_gpio_keys": 1,
                        "rodin_pwm_vibrator": 1, "gpio-keys": 2,
                        "pwm-vibrator": 1, "vibrator": 1},
        FILES["dts"]: {"rodin_gpio_keys": 1,
                       "rodin_pwm_vibrator": 1, "gpio-keys": 0,
                       "pwm-vibrator": 0, "vibrator": 0},
    }
    mediatek = root / "arch/arm64/boot/dts/mediatek"
    for path in sorted(mediatek.rglob("*")):
        if path.suffix not in (".dts", ".dtsi", ".dtso") \
                or not path.is_file():
            continue
        rel = path.relative_to(root).as_posix()
        body = strip_comments(path.read_text(errors="strict"))
        for token, pattern in tokens.items():
            n = len(re.findall(pattern, body))
            expected = allowed.get(rel, {}).get(token, 0)
            if n != expected:
                return fail(f"{rel}: token {token} x{n} (esperado "
                            f"{expected}; reabertura de "
                            f"gpio-keys/pwm-vibrator fora da "
                            f"definicao auditada)")
    # Corpo exato dos re-disables da placa: trocar o disabled
    # por okay (ou somar filho/prop) mantem a contagem de
    # tokens, entao a forma tambem e travada.
    board = strip_comments(text["dts"])
    for label in ("rodin_gpio_keys", "rodin_pwm_vibrator"):
        bodies = blocks(board, rf"&{label}\s*\{{")
        if len(bodies) != 1 or not re.fullmatch(
                r'\s*status\s*=\s*"disabled";\s*', bodies[0]):
            return fail(f"placa: re-disable &{label} ausente ou "
                        f"fora da forma exata disabled")

    if (root / BINDING).exists():
        return fail("binding-gate local aw86927 recriado: compatible "
                    "ja descrito upstream, duplicar gera Duplicate "
                    "compatible (gate e ausencia no DTS, nao schema)")
    rel = BINDING.split("bindings/", 1)[1]
    if rel in text["expected"].splitlines():
        return fail(f"{rel} em dt-binding-expected.txt sem schema "
                    f"local (dedupe aw86927)")
    if "aw86927" in text["warnings"]:
        return fail("warning Duplicate aw86927 na allowlist: corrigir "
                    "schema duplicado, nao mascarar na allowlist")

    print("haptics-vibrator OK: AW86927/PWM_VIBRA/PWM_BEEPER off "
          "pinados, gpio-keys+pwm-vibrator disabled sem provider "
          "inventado, ausencia AW86927/MT6368-vibrator travada")
    return 0


if __name__ == "__main__":
    sys.exit(main())
