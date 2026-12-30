#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Censo total do rodin_defconfig (caca-erros 3.6, base 555161c). HW=0.

Medido em 555161c: rodin_defconfig tem 2041 pins (511 =y, 89 =m,
1425 "is not set", 16 valor). seed-off.config e espelho exato
(symdiff=0, valdiff=0) e 1110 pins tem espelho em fragmento, mas
espelho nao e censo: flipar defconfig+seed(+fragmento) juntos nao
FAILa em checker nenhum se o simbolo nao e nomeado em codigo.
Cruzando os pins com todo token de simbolo em scripts/, tests/ e
.github/ (docs/lab nao contam, nao executam), 165 nao sao nomeados
em codigo nenhum: 155 "is not set" + 10 valor (ex.: LSM, KFENCE_*,
DEFAULT_MMAP_MIN_ADDR). Apagar/flipar esses 165 nos espelhos era
silencioso no CI de guardas; a allowlist do resolvido so pega
=y/=m que sobrevive ao Kconfig no mini-build, nao valor nem pin
apagado (default pode religar).

Este gate fecha por cobertura total, nao por lista congelada:
 1. EXPECTED = os 165 pins orfaos medidos, valor exato exigido em
    rodin_defconfig E seed-off.config (ausente/flipado = FAIL);
 2. recomputa os nao-nomeados (defconfig x tokens de scripts/,
    tests/, .github/, excluindo este arquivo) e exige conjunto
    == EXPECTED: pin novo sem checker = FAIL ate ser censado
    aqui ou nomeado num checker; pin que ganhou checker proprio
    sai daqui no mesmo commit (EXPECTED velho = FAIL).
Rodada3: mencao em comentario/docstring NAO conta como cobertura
(antes "# CONFIG_X" num teste qualquer censava pin novo sem checker
nenhum; CONFIG_DMI e CONFIG_USB_RTL8150 so eram citados assim e
entraram no EXPECTED; CONFIG_MT76x0U/x2U/x2E, caixa mista,
eram invisiveis ao SET [A-Z0-9_] e tambem entraram). Em .py contam strings de codigo e nomes
(AST, sem docstrings; .py ilegivel = sem credito); em .sh/.yml/
.txt, comentario nao conta -- inclusive shell apos operador sem
espaco ('true;# CONFIG_X', 'true &&# CONFIG_X', bloco run: do
YAML): o strip antigo so cortava espaco+# e o comentario forcava
cobertura de pin novo sem checker nenhum (caca-1035/05).
Substring tambem nao censa: o TOKEN sem fronteira extraia
CONFIG_X de "xCONFIG_X"/"_CONFIG_X" e de "CONFIG_Xabc" (caixa
mista truncada, tipo CONFIG_MT76x0U -> CONFIG_MT76), forcando
cobertura de pin novo que nenhum checker nomeia; token agora
exige fronteira fora de [A-Za-z0-9_] dos dois lados.
load() le com newline="" (sem traducao universal): read_text
convertia \r\n e \r solto p/ \n antes do parse, apagando a
fronteira exotica que o parse reprova -- pin orfao "is not set"
em CRLF era creditado via CLI mesmo invisivel ao kconfig.
Residual conhecido: string
morta em codigo ainda conta -- nomeado nao prova pinado.
Sem allowlist generica nem bypass. audit() e puro (dict
caminho->texto) p/ mutante em memoria. Uso: [--root .]
[--self-test]. Exit 0 PASS, 1 FAIL, 2 IO. NAO-FLASHABLE, HW=0.
"""
import argparse
import ast
import pathlib
import re
import sys

CFG = "arch/arm64/configs"
SELF = "scripts/check-rodin-defconfig-censo-total.py"
SET = re.compile(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$")  # MT76x0U real tem caixa mista
UNSET = re.compile(r"^# (CONFIG_[A-Za-z0-9_]+) is not set$")
# Fronteira de identificador dos dois lados: sem ela, substring de
# outro simbolo ("xCONFIG_X", "CONFIG_Xabc") censava pin novo.
TOKEN = re.compile(r"(?<![A-Za-z0-9_])[A-Z][A-Z0-9_]{2,}(?![A-Za-z0-9_])")

# 160 pins orfaos medidos na main (valor exato; "n" = not set).
# SCSI_UFS_CDNS/DWC_TC_PLATFORM sairam daqui: pinados pelo checker
# proprio check-rodin-ufs-config-closure.py (OFF7, ci-guardas).
EXPECTED = {
    "CONFIG_ACPI_APEI": "n", "CONFIG_ACPI_APEI_EINJ": "n",
    "CONFIG_ACPI_APEI_GHES": "n",
    "CONFIG_ACPI_APEI_MEMORY_FAILURE": "n",
    "CONFIG_ACPI_APEI_PCIEAER": "n", "CONFIG_ACPI_HMAT": "n",
    "CONFIG_ACPI_HOTPLUG_MEMORY": "n",
    "CONFIG_ALTERA_FREEZE_BRIDGE": "n", "CONFIG_ARM_CCI_PMU": "n",
    "CONFIG_ARM_CCN": "n", "CONFIG_ARM_CMN": "n",
    "CONFIG_ARM_DMC620_PMU": "n", "CONFIG_ARM_DSU_PMU": "n",
    "CONFIG_ARM_SPE_PMU": "n", "CONFIG_BLK_DEV_RAM_SIZE": "8192",
    "CONFIG_BLK_DEV_ZONED": "n", "CONFIG_CGROUP_PERF": "n",
    "CONFIG_CHARGER_BQ25890": "n", "CONFIG_CHARGER_MT6360": "n",
    "CONFIG_CHARGER_RK817": "n", "CONFIG_COMPAT_BRK": "n",
    "CONFIG_CORE_DUMP_DEFAULT_ELF_HEADERS": "n",
    "CONFIG_DEFAULT_MMAP_MIN_ADDR": "32768",
    "CONFIG_DMI": "n", "CONFIG_DM_UEVENT": "n", "CONFIG_DNOTIFY": "n",
    "CONFIG_EDAC_GHES": "n", "CONFIG_EFI_ARMSTUB_DTB_LOADER": "n",
    "CONFIG_FHANDLE": "n", "CONFIG_FPGA_MGR_ALTERA_CVP": "n",
    "CONFIG_HID_APPLE": "n", "CONFIG_HID_LOGITECH": "n",
    "CONFIG_HID_LOGITECH_DJ": "n", "CONFIG_HID_NINTENDO": "n",
    "CONFIG_HID_PLAYSTATION": "n", "CONFIG_HID_PRODIKEYS": "n",
    "CONFIG_HID_ROCCAT": "n", "CONFIG_HID_SONY": "n",
    "CONFIG_HID_UCLOGIC": "n",
    "CONFIG_HID_WIIMOTE": "n", "CONFIG_HISI_PMU": "n",
    "CONFIG_HOTPLUG_PCI_ACPI": "n", "CONFIG_I2C_HELPER_AUTO": "n",
    "CONFIG_I2C_HID_ACPI": "n", "CONFIG_KFENCE_NUM_OBJECTS": "63",
    "CONFIG_KFENCE_SAMPLE_INTERVAL": "500",
    "CONFIG_KUNIT_DEFAULT_ENABLED": "n",
    "CONFIG_LEDS_TRIGGER_DISK": "n", "CONFIG_LEGACY_PTYS": "n",
    "CONFIG_LSM": '"landlock,lockdown,yama,loadpin,safesetid,'
                  'selinux,smack,tomoyo,apparmor,bpf"',
    "CONFIG_MMC_BLOCK_MINORS": "32", "CONFIG_MT76x0U": "n", "CONFIG_MT76x2E": "n",
    "CONFIG_MT76x2U": "n", "CONFIG_MUX_GPIO": "n",
    "CONFIG_MUX_MMIO": "n", "CONFIG_NET_VENDOR_3COM": "n",
    "CONFIG_NET_VENDOR_ADAPTEC": "n", "CONFIG_NET_VENDOR_ADI": "n",
    "CONFIG_NET_VENDOR_AGERE": "n",
    "CONFIG_NET_VENDOR_ALACRITECH": "n",
    "CONFIG_NET_VENDOR_AQUANTIA": "n", "CONFIG_NET_VENDOR_ARC": "n",
    "CONFIG_NET_VENDOR_ASIX": "n", "CONFIG_NET_VENDOR_BROCADE": "n",
    "CONFIG_NET_VENDOR_CHELSIO": "n",
    "CONFIG_NET_VENDOR_CISCO": "n", "CONFIG_NET_VENDOR_CORTINA": "n",
    "CONFIG_NET_VENDOR_DAVICOM": "n", "CONFIG_NET_VENDOR_DEC": "n",
    "CONFIG_NET_VENDOR_DLINK": "n", "CONFIG_NET_VENDOR_EMULEX": "n",
    "CONFIG_NET_VENDOR_ENGLEDER": "n", "CONFIG_NET_VENDOR_EZCHIP": "n",
    "CONFIG_NET_VENDOR_FUNGIBLE": "n", "CONFIG_NET_VENDOR_GOOGLE": "n",
    "CONFIG_NET_VENDOR_HUAWEI": "n", "CONFIG_NET_VENDOR_LITEX": "n",
    "CONFIG_NET_VENDOR_META": "n", "CONFIG_NET_VENDOR_MICREL": "n",
    "CONFIG_NET_VENDOR_MICROCHIP": "n",
    "CONFIG_NET_VENDOR_MICROSOFT": "n", "CONFIG_NET_VENDOR_MUCSE": "n",
    "CONFIG_NET_VENDOR_MYRI": "n", "CONFIG_NET_VENDOR_NATSEMI": "n",
    "CONFIG_NET_VENDOR_NETRONOME": "n", "CONFIG_NET_VENDOR_NI": "n",
    "CONFIG_NET_VENDOR_NVIDIA": "n", "CONFIG_NET_VENDOR_OKI": "n",
    "CONFIG_NET_VENDOR_QLOGIC": "n", "CONFIG_NET_VENDOR_RDC": "n",
    "CONFIG_NET_VENDOR_ROCKER": "n", "CONFIG_NET_VENDOR_SAMSUNG": "n",
    "CONFIG_NET_VENDOR_SEEQ": "n", "CONFIG_NET_VENDOR_SILAN": "n",
    "CONFIG_NET_VENDOR_SIS": "n", "CONFIG_NET_VENDOR_SOLARFLARE": "n",
    "CONFIG_NET_VENDOR_SUN": "n", "CONFIG_NET_VENDOR_SYNOPSYS": "n",
    "CONFIG_NET_VENDOR_TEHUTI": "n", "CONFIG_NET_VENDOR_VERTEXCOM": "n",
    "CONFIG_NET_VENDOR_VIA": "n", "CONFIG_NET_VENDOR_WANGXUN": "n",
    "CONFIG_NET_VENDOR_WIZNET": "n", "CONFIG_NINTENDO_FF": "n",
    "CONFIG_PID_NS": "n", "CONFIG_PLAYSTATION_FF": "n",
    "CONFIG_PWRSEQ_SIMPLE": "n",
    "CONFIG_RANDOMIZE_MODULE_REGION_FULL": "n",
    "CONFIG_RD_BZIP2": "n", "CONFIG_RD_LZMA": "n",
    "CONFIG_RD_LZO": "n", "CONFIG_RD_XZ": "n", "CONFIG_RSEQ": "n",
    "CONFIG_RUNTIME_TESTING_MENU": "n",
    "CONFIG_SCSI_HISI_SAS_PCI": "n", "CONFIG_SCSI_PROC_FS": "n",
    "CONFIG_SECTION_MISMATCH_WARN_ONLY": "n",
    "CONFIG_SERIAL_8250_EXAR": "n",
    "CONFIG_SERIAL_FSL_LINFLEXUART": "n",
    "CONFIG_SERIAL_FSL_LINFLEXUART_CONSOLE": "n",
    "CONFIG_SERIAL_FSL_LPUART": "n",
    "CONFIG_SERIAL_FSL_LPUART_CONSOLE": "n",
    "CONFIG_SERIAL_SPRD_CONSOLE": "n",
    "CONFIG_SERIAL_XILINX_PS_UART": "n",
    "CONFIG_SERIAL_XILINX_PS_UART_CONSOLE": "n",
    "CONFIG_SERIO_SERPORT": "n", "CONFIG_SLAB_MERGE_DEFAULT": "n",
    "CONFIG_SND_DRIVERS": "n", "CONFIG_SND_HRTIMER": "n",
    "CONFIG_SND_USB_AUDIO": "n", "CONFIG_SND_VERBOSE_PROCFS": "n",
    "CONFIG_SONY_FF": "n", "CONFIG_STATIC_USERMODEHELPER_PATH": '""',
    "CONFIG_TCP_CONG_BIC": "n", "CONFIG_TCP_CONG_HTCP": "n",
    "CONFIG_TCP_CONG_WESTWOOD": "n",
    "CONFIG_UCLAMP_BUCKETS_COUNT": "20",
    "CONFIG_USB_CDNS3_GADGET": "n", "CONFIG_USB_CDNS3_HOST": "n",
    "CONFIG_USB_CHIPIDEA_UDC": "n", "CONFIG_USB_HSIC_USB3503": "n",
    "CONFIG_USB_LAN78XX": "n", "CONFIG_USB_NET_AQC111": "n",
    "CONFIG_USB_NET_CDC_EEM": "n", "CONFIG_USB_NET_CDC_SUBSET": "n",
    "CONFIG_USB_NET_DM9601": "n", "CONFIG_USB_NET_MCS7830": "n",
    "CONFIG_USB_NET_NET1080": "n", "CONFIG_USB_NET_PLUSB": "n",
    "CONFIG_USB_NET_SMSC75XX": "n", "CONFIG_USB_NET_SMSC95XX": "n",
    "CONFIG_USB_NET_SR9800": "n", "CONFIG_USB_NET_ZAURUS": "n",
    "CONFIG_USB_ONBOARD_DEV": "n",
    "CONFIG_USB_ONBOARD_DEV_USB5744": "n",
    "CONFIG_USB_PEGASUS": "n", "CONFIG_USB_RTL8150": "n", "CONFIG_VGA_ARB": "n",
    "CONFIG_XILINX_PR_DECOUPLER": "n",
}
assert len(EXPECTED) == 160, len(EXPECTED)


EXOTIC_BOUNDARY = re.compile(r"[\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]")


def parse(text, label, findings):
    # Fronteira exotica (\f \v \x85 \x1c-\x1e U+2028/29 \r): o
    # splitlines separa e credita pin que o kconfig (fgets por \n,
    # unset com strcmp exato) ignora -- pin orfao "n" forjado sem
    # FAIL. Canon em rodin_defconfig_parse.exotic_findings; aqui
    # duplicado p/ o censo seguir standalone. BOM idem.
    for m in EXOTIC_BOUNDARY.finditer(text):
        findings.append(
            f"{label}:{text.count(chr(10), 0, m.start()) + 1} "
            f"fronteira exotica {m.group(0)!r} (so \\n separa "
            f"linha no kconfig)")
    if text.startswith("\ufeff") or "\n\ufeff" in text:
        findings.append(f"{label} BOM UTF-8 no inicio de linha")
    if text and not text.endswith("\n"):
        # Sem \n final: kconfig (strcmp "is not set\n") e o
        # `while read` do mini-build descartam a ultima linha;
        # splitlines creditava o pin orfao mesmo assim.
        findings.append(f"{label}: sem newline final (ultima linha "
                        "invisivel ao kconfig/mini-build)")
    out = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        m, u = SET.match(line), UNSET.match(line)
        if m:
            sym, val = m.groups()
        elif u:
            sym, val = u.group(1), "n"
        elif not line.strip() or line.startswith("#"):
            continue
        else:
            findings.append(f"{label}:{lineno} malformada {line!r}")
            continue
        if sym in out:
            findings.append(f"{label}:{lineno} duplicado {sym}")
        out[sym] = val
    return out


def code_tokens(path, text):
    """Tokens de simbolo em codigo; comentario/docstring nao censa."""
    if path.endswith(".py"):
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return set()  # ilegivel = sem credito de cobertura
        docs = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.Module, ast.ClassDef,
                                 ast.FunctionDef,
                                 ast.AsyncFunctionDef)) and node.body \
                    and isinstance(node.body[0], ast.Expr) \
                    and isinstance(node.body[0].value, ast.Constant) \
                    and isinstance(node.body[0].value.value, str):
                docs.add(id(node.body[0].value))
        words = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) \
                    and isinstance(node.value, str) \
                    and id(node) not in docs:
                words.append(node.value)
            elif isinstance(node, ast.Name):
                words.append(node.id)
            elif isinstance(node, ast.Attribute):
                words.append(node.attr)
            elif isinstance(node, (ast.FunctionDef,
                                   ast.AsyncFunctionDef, ast.ClassDef)):
                words.append(node.name)
            elif isinstance(node, ast.arg):
                words.append(node.arg)
            elif isinstance(node, ast.keyword) and node.arg:
                words.append(node.arg)
        return set(TOKEN.findall("\n".join(words)))
    # Comentario shell/YAML: '#' no inicio de palavra -- inicio da
    # linha, apos espaco ou apos operador ;&|()<> ('true;# CONFIG_X'
    # e comentario, nao codigo). '#' colado em palavra ('foo#bar',
    # 'x=#bar') e literal e segue contando. Cortar a mais so tira
    # credito (fail-closed); nunca forja cobertura.
    kept = [re.sub(r"(^|[\s;&|()<>])#.*$", r"\1", line)
            for line in text.splitlines()]
    return set(TOKEN.findall("\n".join(kept)))


def audit(files):
    """files: {caminho_relativo: texto}. Retorna lista de findings."""
    findings = []
    defc = parse(files.get(f"{CFG}/rodin_defconfig", ""),
                 "rodin_defconfig", findings)
    seed = parse(files.get(f"{CFG}/seed-off.config", ""),
                 "seed-off.config", findings)
    if not defc or not seed:
        findings.append("defconfig/seed ausente ou vazio")
        return findings
    for sym, val in sorted(EXPECTED.items()):
        for label, pins in (("defconfig", defc), ("seed", seed)):
            if pins.get(sym) != val:
                findings.append(
                    f"censo {sym} esperado ={val} no {label}, "
                    f"achado ={pins.get(sym, 'AUSENTE')}")
    tokens = set()
    for path, text in files.items():
        if path == SELF:
            continue
        if path.startswith(("scripts/", "tests/", ".github/")) and \
                path.endswith((".py", ".sh", ".yml", ".yaml", ".txt")):
            tokens.update(code_tokens(path, text))
    orfaos = {s for s in defc
              if s not in tokens and s[len("CONFIG_"):] not in tokens}
    for sym in sorted(orfaos - set(EXPECTED)):
        findings.append(f"orfao-novo {sym}={defc[sym]} sem checker "
                        "nem censo")
    for sym in sorted(set(EXPECTED) - orfaos):
        if sym in defc:
            findings.append(f"censo-velho {sym} ja nomeado em "
                            "checker; remover do EXPECTED")
    return findings


def _read(p):
    # newline="": preserva \r\n/\r p/ o parse reprovar fronteira
    # exotica; read_text traduzia p/ \n e o pin CRLF passava.
    with p.open(errors="replace", newline="") as f:
        return f.read()


def load(root):
    root = pathlib.Path(root)
    files = {}
    for base in (CFG, "scripts", "tests", ".github"):
        for p in sorted((root / base).rglob("*")):
            if p.is_file() and p.suffix in (
                    ".py", ".sh", ".yml", ".yaml", ".txt", ".config"):
                files[str(p.relative_to(root))] = _read(p)
    defc = root / CFG / "rodin_defconfig"
    files[f"{CFG}/rodin_defconfig"] = _read(defc)
    return files


def self_test():
    base = {f"{CFG}/rodin_defconfig": "", f"{CFG}/seed-off.config": ""}
    def render(pins):
        return "".join(f"# {s} is not set\n" if v == "n"
                       else f"{s}={v}\n" for s, v in pins.items())
    ok = dict(EXPECTED)
    base[f"{CFG}/rodin_defconfig"] = render(ok)
    base[f"{CFG}/seed-off.config"] = render(ok)
    assert audit(base) == [], audit(base)
    mut = dict(base)
    flip = dict(ok); flip["CONFIG_NET_VENDOR_3COM"] = "y"
    mut[f"{CFG}/rodin_defconfig"] = render(flip)
    mut[f"{CFG}/seed-off.config"] = render(flip)
    assert any("CONFIG_NET_VENDOR_3COM" in f for f in audit(mut))
    mut2 = dict(base)
    novo = dict(ok); novo["CONFIG_SIMBOLO_NOVO_XYZ"] = "y"
    mut2[f"{CFG}/rodin_defconfig"] = render(novo)
    assert any("orfao-novo" in f for f in audit(mut2))
    for label, extra in (
            ("comentario-py", {"tests/test_x.py":
                               "# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("docstring-py", {"tests/test_x.py":
                              '"""CONFIG_SIMBOLO_NOVO_XYZ."""\n'}),
            ("comentario-sh", {"scripts/x.sh":
                               "# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("comentario-txt", {"scripts/x.txt":
                                "# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("comentario-sh-;#", {"scripts/x.sh":
                                  "true;# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("comentario-sh-&&#", {"scripts/x.sh":
                                   "true &&# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("comentario-yml-run-;#",
             {".github/workflows/x.yml":
              "run: |\n  true;# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("comentario-txt-;#", {"scripts/x.txt":
                                   "x;# CONFIG_SIMBOLO_NOVO_XYZ\n"}),
            ("substring-prefixo-py", {"tests/test_x.py":
                                      'PIN = "xCONFIG_SIMBOLO_NOVO_XYZ"\n'}),
            ("substring-underscore-py",
             {"tests/test_x.py": 'PIN = "_CONFIG_SIMBOLO_NOVO_XYZ"\n'}),
            ("substring-caixa-mista-py",
             {"tests/test_x.py": 'PIN = "CONFIG_SIMBOLO_NOVO_XYZabc"\n'}),
            ("substring-sh", {"scripts/x.sh":
                              "grep -q xCONFIG_SIMBOLO_NOVO_XYZ cfg\n"})):
        mut3 = dict(mut2); mut3.update(extra)
        assert any("orfao-novo" in f for f in audit(mut3)), label
    mut_eol = dict(base)
    mut_eol[f"{CFG}/rodin_defconfig"] = \
        base[f"{CFG}/rodin_defconfig"].rstrip("\n")
    assert any("sem newline final" in f for f in audit(mut_eol))
    # Regressao load(): read_text traduzia \r\n/\r p/ \n e a
    # fronteira exotica do parse nunca disparava via CLI.
    import tempfile
    with tempfile.TemporaryDirectory() as td:
        root = pathlib.Path(td)
        for d in ("scripts", "tests", ".github", CFG):
            (root / d).mkdir(parents=True, exist_ok=True)
        for name in ("rodin_defconfig", "seed-off.config"):
            (root / CFG / name).write_bytes(
                base[f"{CFG}/{name}"].encode())
        assert audit(load(root)) == [], audit(load(root))
        for name in ("rodin_defconfig", "seed-off.config"):
            (root / CFG / name).write_bytes(base[f"{CFG}/{name}"]
                .replace("# CONFIG_DMI is not set\n",
                         "# CONFIG_DMI is not set\r\n").encode())
        assert any("fronteira exotica" in f
                   for f in audit(load(root))), audit(load(root))
    mut4 = dict(mut2)
    mut4["tests/test_x.py"] = 'PIN = "CONFIG_SIMBOLO_NOVO_XYZ"\n'
    assert audit(mut4) == [], audit(mut4)  # string de codigo conta
    mut5 = dict(mut2)
    mut5["scripts/x.sh"] = "grep -q CONFIG_SIMBOLO_NOVO_XYZ cfg\n"
    assert audit(mut5) == [], audit(mut5)  # codigo sh conta
    mut6 = dict(mut2)
    mut6["tests/test_x.py"] = 'PIN = "CONFIG_SIMBOLO_NOVO_XYZ=y"\n'
    assert audit(mut6) == [], audit(mut6)  # delimitador = nao quebra
    print("self-test PASS (limpo PASS, flip orfao FAIL, "
          "pin novo sem censo FAIL, mencao em comentario/docstring "
          "nao censa)")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    try:
        files = load(args.root)
    except OSError as e:
        print(f"FAIL IO: {e}", file=sys.stderr)
        return 2
    findings = audit(files)
    for f in findings:
        print(f"FAIL {f}")
    if findings:
        print(f"FAIL censo-total: {len(findings)} finding(s)")
        return 1
    print(f"PASS censo-total: {len(EXPECTED)} orfaos pinados, "
          "cobertura total do defconfig")
    return 0


if __name__ == "__main__":
    sys.exit(main())
