#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""NFC + fingerprint compile-only objects guard -- NAO-FLASHABLE, HW=0.

Os esqueletos drivers/nfc/nfc-mt6899-rodin.c (NFCC nao identificado,
probe -ENODEV) e drivers/input/rodin-fingerprint.c (gate sem caminho
de sucesso) so provam alguma coisa se o mini-build compilar os dois
objetos com os simbolos OFF. Sem isto o CI verde nao prova nem que
o .c compila na arvore pinada (fingerprint nem latente era: fonte
podia apodrecer, fragmento ganhar default y/m ou o defconfig ligar
o simbolo sem nenhum checker derrubar).

Este checker amarra a cadeia inteira, fail-closed:
  fonte fail-closed (sem API de barramento/IRQ/supply/firmware/
  registro/TEE) + fragmento Kconfig/Makefile exato + pin not-set
  no defconfig + injecao no overlay da pinada + cp da fonte +
  objeto em OBJECTS + not-set estrito no .config resolvido +
  ausencia no System.map e de .ko pos-Image + entrada latente.
Compilar != habilitar: nenhum no DTS muda, nenhum simbolo liga,
probe continua recusando. HW segue 0.

A recusa mora nos identity gates: o probe dos dois .c retorna
o gate e cada gate retorna -ENODEV sem caminho de sucesso
(exigir 'return -ENODEV' no .c do NFC era falso-positivo: o
probe ja delegava ao gate).  API proibida e procurada no
codigo sem comentarios e sem literais string: nome de
propriedade DT na lista de wiring (ven-gpios, irq-gpios...),
prosa sobre GPIO e identificador de wiring (gpios_described,
mt6899_nfc_gpios_props) nao sao chamada de API; token de API
real (gpio_*/gpiod_*/devm_gpiod_*/GPIO_*/GPIOD_*/linux/gpio*)
e i2c_transfer/etc no codigo continua FAIL, nos .c e nos
dois gate headers.
"""
import pathlib
import re
import sys

FILES = (
    "drivers/nfc/nfc-mt6899-rodin.c",
    "drivers/nfc/nfc-mt6899-rodin-gate.h",
    "drivers/nfc/Kconfig.mt6899-nfc",
    "drivers/nfc/Makefile.mt6899-nfc",
    "drivers/input/rodin-fingerprint.c",
    "drivers/input/rodin-fingerprint-gate.h",
    "drivers/input/Kconfig.rodin-fingerprint",
    "drivers/input/Makefile.rodin-fingerprint",
    "arch/arm64/configs/rodin_defconfig",
    "scripts/ci/inject_mt6899_overlay.py",
    "scripts/ci/mini-build.sh",
)

# API que nenhum dos dois esqueletos pode tocar: se aparecer, o
# driver deixou de ser recusa inerte e virou bring-up sem prova.
FORBIDDEN = (
    "i2c_transfer", "i2c_smbus", "spi_sync", "spi_write", "spi_read",
    "request_irq", "request_threaded_irq", "regulator_",
    "clk_get", "clk_prepare", "request_firmware", "nfc_register",
    "nci_register", "input_register", "misc_register", "tee_",
    "optee", "enroll", "match_template", "wakeup_source",
)


def _strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"//[^\n]*", "", src)


def _code(src):
    """Codigo sem comentarios nem literais string/char.

    Propriedade DT citada como string (ven-gpios) e prosa
    nao executam nada; API proibida so conta como
    identificador no codigo de verdade.  Compatible e o
    contrario: mora em string, entao o eSE e procurado
    no codigo com strings (_strip_comments).
    """
    src = _strip_comments(src)
    src = re.sub(r'"(?:\\.|[^"\\])*"'
                 r"|'(?:\\.|[^'\\])*'", '""', src)
    return src


# API GPIO real, nao substring: 'gpio' solto casava wiring
# legitimo (gpios_described, *_gpios_props, strings *-gpios ja
# removidas por _code). Token gpio_*/gpiod_*/devm_gpiod_* (com
# ou sem chamada: atribuicao de ponteiro tambem), tipo
# gpio_desc/gpio_chip (cobertos por gpio_*), macro GPIO_*/
# GPIOD_* e include linux/gpio* continuam FAIL.
GPIO_API = re.compile(
    r"\b(?:devm_)?gpiod?_\w+|\bgpio\b|\bgpiod\b"
    r"|\bGPIO_\w+|\bGPIOD_\w+|linux/gpio")


def _need(errors, text, needle, where):
    if needle not in text:
        errors.append(f"{where}: ausente {needle!r}")


def validate_texts(t):
    """t: dict caminho->texto. Retorna lista de erros (vazia = OK)."""
    errors = []
    for path in FILES:
        if path not in t or not t[path].strip():
            errors.append(f"{path}: ausente/vazio")
    if errors:
        return errors

    nfc = t["drivers/nfc/nfc-mt6899-rodin.c"]
    nfc_gate = t["drivers/nfc/nfc-mt6899-rodin-gate.h"]
    fp = t["drivers/input/rodin-fingerprint.c"]
    gate = t["drivers/input/rodin-fingerprint-gate.h"]
    # Recusa no gate, nao no .c: probe delega, gate -ENODEV.
    # Needles de recusa no codigo, nao no texto cru: comentario
    # com 'return -ENODEV' nao pode satisfazer o checker
    # enquanto o gate retorna sucesso (fail-open).
    _need(errors, _code(nfc),
          "return rodin_nfc_identity_gate(&data);", "nfc")
    _need(errors, _code(nfc_gate), "return -ENODEV", "nfc-gate")
    _need(errors, _code(gate), "return -ENODEV", "gate")
    for name, src in (("nfc", nfc), ("nfc-gate", nfc_gate),
                      ("fingerprint", fp), ("gate", gate)):
        code = _code(src)
        for bad in FORBIDDEN:
            if bad in code:
                errors.append(f"{name}: API proibida {bad!r} no esqueleto")
        hit = GPIO_API.search(code)
        if hit:
            errors.append(f"{name}: API proibida {hit.group(0)!r} "
                          f"(gpio) no esqueleto")
    _need(errors, _strip_comments(nfc), '"qcom,nq-nci"', "nfc")
    if ("nxp,p61" in _strip_comments(nfc)
            or "nxp,p61" in _strip_comments(nfc_gate)):
        errors.append("nfc: eSE nxp,p61 no codigo (nunca alvo)")
    _need(errors, _code(fp),
          "rodin_fingerprint_identity_gate(&data)", "fingerprint")
    for name, src in (("nfc-gate", nfc_gate), ("gate", gate)):
        # 'return (0);'/'return -0;'/'return 00;' sao sucesso
        # igual a 'return 0;' e escapavam do regex estreito.
        if re.search(r"return\s*\(?\s*-?0[xX]?0*[uUlL]*\s*\)?\s*;",
                     _code(src)):
            errors.append(f"{name}: return 0 (gate nao pode ter sucesso)")

    frags = (
        ("drivers/nfc/Kconfig.mt6899-nfc", "NFC_MT6899_RODIN",
         "drivers/nfc/Makefile.mt6899-nfc",
         "obj-$(CONFIG_NFC_MT6899_RODIN) += nfc-mt6899-rodin.o"),
        ("drivers/input/Kconfig.rodin-fingerprint",
         "INPUT_RODIN_FINGERPRINT",
         "drivers/input/Makefile.rodin-fingerprint",
         "obj-$(CONFIG_INPUT_RODIN_FINGERPRINT)\t+= rodin-fingerprint.o"),
    )
    for kcfg, sym, mkfrag, obj_line in frags:
        if t[kcfg].count(f"config {sym}") != 1:
            errors.append(f"{kcfg}: config {sym} != 1x")
        if re.search(r"^\s*default\s+(y|m)\b", t[kcfg], re.M):
            errors.append(f"{kcfg}: default y/m (liga sozinho)")
        _need(errors, t[mkfrag], obj_line, mkfrag)
        _need(errors, t["arch/arm64/configs/rodin_defconfig"],
              f"# CONFIG_{sym} is not set", "defconfig")
        if re.search(rf"^CONFIG_{sym}=[ym]$",
                     t["arch/arm64/configs/rodin_defconfig"], re.M):
            errors.append(f"defconfig: CONFIG_{sym} ligado")

    inject = t["scripts/ci/inject_mt6899_overlay.py"]
    for needle in (
        '"drivers/nfc/Kconfig.mt6899-nfc"',
        '"drivers/nfc/Kconfig", "NFC_MT6899_RODIN"',
        '"drivers/nfc/Makefile.mt6899-nfc"',
        '"drivers/nfc/Makefile"',
        '"drivers/input/Kconfig.rodin-fingerprint"',
        '"drivers/input/Kconfig",',
        '"INPUT_RODIN_FINGERPRINT")',
        '"drivers/input/Makefile.rodin-fingerprint"',
        '"drivers/input/Makefile"',
    ):
        _need(errors, inject, needle, "inject")

    mini = t["scripts/ci/mini-build.sh"]
    for needle in (
        # latente: os dois simbolos guardados (fingerprint faltava)
        '"NFC_MT6899_RODIN|drivers/nfc/Kconfig.mt6899-nfc|'
        'drivers/nfc/Makefile.mt6899-nfc|'
        'drivers/nfc/nfc-mt6899-rodin.c,'
        'drivers/nfc/nfc-mt6899-rodin-gate.h"',
        '"INPUT_RODIN_FINGERPRINT|'
        'drivers/input/Kconfig.rodin-fingerprint|'
        'drivers/input/Makefile.rodin-fingerprint|'
        'drivers/input/rodin-fingerprint.c,'
        'drivers/input/rodin-fingerprint-gate.h"',
        "latent_esperado_c=27",
        "latent_esperado_all=52",
        "checkpatch_esperado=76 # lane9: "
        "24 nomeados + 52 latentes .c+.h (wifi-bt rodin + gnss)",
        # overlay: fontes copiadas p/ a pinada
        "drivers/nfc/nfc-mt6899-rodin.c",
        # cp exato (tab+barra): o latente sozinho nao pode
        # satisfazer a needle se a linha de cp sumir
        "\tdrivers/nfc/nfc-mt6899-rodin-gate.h \\\n",
        "drivers/input/rodin-fingerprint.c",
        "\tdrivers/input/rodin-fingerprint-gate.h \\\n",
        # objetos compile-only explicitos (linha exata: .o.off
        # nao pode satisfazer a needle por substring)
        "\tdrivers/nfc/nfc-mt6899-rodin.o\n",
        "\tdrivers/input/rodin-fingerprint.o\n",
        # not-set estrito no .config resolvido (ausencia != off)
        '"# CONFIG_NFC_MT6899_RODIN is not set"',
        '"# CONFIG_INPUT_RODIN_FINGERPRINT is not set"',
        # compilar != habilitar: fora do Image e sem .ko
        '" mt6899_nfc_probe$"',
        '" rodin_fingerprint_probe$"',
        '"nfc-mt6899-rodin.ko"',
        '"rodin-fingerprint.ko"',
        # este checker roda no mini-build (orfao nao gateia)
        'check-rodin-nfc-fp-objects.py',
    ):
        _need(errors, mini, needle, "mini-build")
    return errors


def main(argv):
    root = pathlib.Path(argv[1]) if len(argv) > 1 else pathlib.Path(".")
    texts = {}
    for rel in FILES:
        path = root / rel
        texts[rel] = path.read_text() if path.is_file() else ""
    errors = validate_texts(texts)
    for err in errors:
        print(f"FAIL nfc-fp-objetos: {err}", file=sys.stderr)
    if errors:
        return 1
    print("nfc-fp-objetos OK: 2 objetos compile-only, simbolos off, "
          "fora do Image/.ko, probe -ENODEV, NAO-FLASHABLE HW=0")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
