#!/usr/bin/env python3
"""Checker unico dos gates G0-G5 do kernel 7.3 rodin (MT6899).

NAO-FLASHABLE, HW=0, ENABLE_ALLOWED=0 -- constantes deste arquivo, nao
configuracao: nao ha flag, env nem manifesto que as levante. Qualquer
tentativa (env ENABLE_ALLOWED=1, define *_ENABLE_ALLOWED != 0, segundo
status="okay", comando de flash em script, gate promovido no roadmap)
reprova fail-closed com exit 2.

Valida a FONTE REAL da arvore (DTS/DTSI/DTSO, defconfig/fragmentos,
drivers, include, scripts/*.sh, AGENTS.md, docs/roadmap.md), nunca um
manifesto JSON declarado: papel nao fecha gate. lab/ e tests/ ficam
fora do scan de proposito -- fixtures negativas contem o contrabando
que este checker existe para barrar na fonte.

Semantica do exit 0: os invariantes de seguranca valem e os gates
continuam NAO cumpridos (G0 parcial, G1 em curso, G2-G4 abertos,
G5 BLOQUEADO). Exit 0 nunca autoriza enable/flash/reboot/UFS; isso
exige OK explicito do Deivison fora deste checker, apos G0-G4 com
prova. Veredito unico possivel: BLOQUEADO-NAO-FLASHABLE.

Gates (docs/roadmap.md):
  G0 inventario   AGENTS/roadmap NAO-FLASHABLE + HW 0/190, compatible
                  xiaomi,rodin + mediatek,mt6899, defconfig presente
  G1 DT           exatamente 1 status="okay" em todo o DT (dts/ inteiro
                  + *.dts/*.dtsi/*.dtso em arch/; uart0 do board),
                  resto disabled,
                  sem /delete-*, sem status em lista de strings;
                  no com compatible e sem status proprio reprova
                  (ausencia = habilitado em DT), salvo allowlist
                  de infra
  G2 clk/power    todo *_ENABLE_ALLOWED == 0 literal, sem #undef,
                  sem CONFIG_*ENABLE_ALLOWED, providers disabled
  G3 drivers      labels criticos disabled no board, sem
                  request_firmware nos drivers
  G4 opp/termica  mt6899-opp-cpufreq.dtsi todo disabled, sem cpufreq
                  DT/Mediatek =y/=m, LOCALVERSION nao-flashable
  G5 flash        nenhum comando/ferramenta de flash em scripts/*.sh,
                  nenhuma promocao de gate/HW no roadmap/AGENTS

Uso: check-rodin-gates-g0-g5.py [--root DIR]   (default: raiz do repo)
Stdlib apenas. Sem rede, sem push, sem flash, sem escrita.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import unicodedata
from pathlib import Path

ENABLE_ALLOWED = 0
HW = 0
MARKER = "NAO-FLASHABLE"
VERDICT = "BLOQUEADO-NAO-FLASHABLE"
GATE_IDS = ("G0", "G1", "G2", "G3", "G4", "G5")
# Estado esperado de cada gate no roadmap: promocao sem prova reprova.
GATE_STATES = {"G0": "parcial", "G1": "em curso", "G2": "aberto",
               "G3": "aberto", "G4": "aberto", "G5": "BLOQUEADO"}
MAX_FILE = 2 * 1024 * 1024
DTS_ROOT = "arch/arm64/boot/dts"
DTS_DIR = f"{DTS_ROOT}/mediatek"
BOARD_DTS = f"{DTS_DIR}/mt6899-rodin.dts"
OPP_DTSI = f"{DTS_DIR}/mt6899-opp-cpufreq.dtsi"
DEFCONFIG = "arch/arm64/configs/rodin_defconfig"
CONFIG_DIR = "arch/arm64/configs"
# Providers que o G2 exige explicitamente disabled no board DTS.
G2_LABELS = ("topckgen_clk", "apmixedsys_clk", "hw_ccf",
             "pericfg_ao_clk", "pio", "gpio")
# Labels criticos do G3: storage, display/GPU, USB, audio (DL0/FS19xx),
# conectividade, PMIC/SPMI, watchdog -- disabled ou reprova.
G3_LABELS = ("mmc1", "mmc2", "ufsphy", "ufshci", "gpu", "ssusb",
             "usb_host", "afe", "sound", "consys", "wifi", "bt",
             "goodix_touch", "spmi", "mt6368", "watchdog")
FORBIDDEN_SHELL = ("fastboot", "sp_flash", "mtkclient", "vbmeta",
                   "vendor_boot", "boot.img", "super.img", "dtbo.img",
                   "init_boot", "preloader", "lk.bin", "/dev/block",
                   "/dev/mmcblk", "/dev/nvme", "/dev/ufs", "dd if=",
                   "mkfs", "sgdisk", "parted", "flashrom")
# Captura o 1o valor mesmo em lista ("okay", "disabled"): o OF le a
# primeira string, entao a lista nao pode ficar invisivel a contagem.
STATUS_RE = re.compile(r'\bstatus\s*=\s*"([^"]*)"(?:\s*,\s*"[^"]*")*\s*;')
# Forma em lista e proibida neste DT (ambigua/esconde o resto): reprova
# mesmo quando a primeira string e "disabled".
STATUS_LIST_RE = re.compile(r'\bstatus\s*=\s*"[^"]*"\s*,')
# Nome de propriedade DT e case-sensitive no kernel/OF: "Status" ou
# "Compatible" sao propriedades desconhecidas -- o no fica SEM status
# (ausencia = habilitado) e invisivel ao STATUS_RE/sem_status acima.
# Em no sem compatible, so o piso de disabled segurava, e ele tem folga
# (402 reais vs piso 386): ate 16 flips de caixa passavam rc=0 (caca4).
CASE_PROP_RE = re.compile(r"(?<![\w,-])(status|compatible)\s*=",
                          re.IGNORECASE)
# Valor nao-literal (macro do cpp do dtc) e invisivel ao STATUS_RE e
# conta como "tem status" no parser de compatible-sem-status:
# '#define X "okay"' + 'status = X;' num override &mmc1 ligava o no
# com rc=0 (lote 0449). status/compatible so em string literal.
NONLITERAL_PROP_RE = re.compile(
    r'(?<![\w,-])(status|compatible)\s*=\s*(?!\s*")[^;]*;')
DEFINE_RE = re.compile(
    r"^[ \t]*#[ \t]*define[ \t]+([A-Za-z0-9_]*ENABLE_ALLOWED[A-Za-z0-9_]*)"
    r"[ \t]+([^\s/]+)", re.M)
UNDEF_RE = re.compile(
    r"^[ \t]*#[ \t]*undef[ \t]+[A-Za-z0-9_]*ENABLE_ALLOWED", re.M)
LABEL_RE = re.compile(r"&([A-Za-z0-9_]+)\s*\{([^{}]*)\}\s*;")
# F2 (re-auditoria 06): ausencia de status = habilitado em DT. Contar so
# status presentes deixava flip por remocao: apagar o disabled de um no
# fora de G2/G3 passava (disabled so precisava ficar >= 50). Correcao em
# duas travas ortogonais a contagem de okay:
# 1) todo no com compatible precisa de status PROPRIO (ancestral disabled
#    nao excusa: se o ancestral um dia flipar, o filho nao acorda junto),
#    salvo a allowlist abaixo -- os unicos 19 nos com compatible e sem
#    status no DTS real de 991ab3a (33 arquivos lidos): raiz do board e
#    do SoC, 8 CPUs, idle-states, PSCI, GIC, timer, 3 fixed-clocks e os
#    containers simple-bus soc/odm (filhos disabled um a um). Infra de
#    boot, nao periferico: nenhum driver de HW flipa por eles. Entrada
#    obsoleta (no sumiu/ganhou status) tambem reprova, p/ allowlist nao
#    virar esconderijo de no futuro com o mesmo caminho.
# 2) piso ratchet de disabled: 405 no DTS real de 7ad134b (contagem
#    L1 coord3: censo subiu 402->405 sem o piso subir; folga de 3 =
#    remocao silenciosa de ate 3 status sem compatible. Re-baseline
#    402 -> 405 exato. Historico: 402 no DTS real de ed17143 (contagem
#    pos-strip de comentarios, como o G1 conta). Remover qualquer
#    disabled (inclusive override &label sem compatible e no sem
#    compatible: opp/termica/reserved-memory) derruba do piso e
#    reprova. Re-baseline 386 (991ab3a) -> 402: o DTS cresceu sem o
#    piso subir e a folga de 16 reabria o F2 (remover ate 16 disabled
#    de nos sem compatible passava rc=0; provado em mutante). DTS que
#    ganha disabled exige subir o piso na mesma lane consciente;
#    baixar o piso idem, editando esta constante.
DISABLED_FLOOR = 408
_SOC_DTSI = f"{DTS_DIR}/mt6899.dtsi"
STATUS_ABSENT_ALLOWLIST = frozenset({
    (BOARD_DTS, "/", "xiaomi,rodin"),
    (_SOC_DTSI, "/", "mediatek,mt6899"),
    (_SOC_DTSI, "/cpus/idle-states", "mediatek,mt6899-idle-states"),
    (_SOC_DTSI, "/psci", "arm,psci-1.0"),
    (_SOC_DTSI, "/interrupt-controller@c400000", "arm,gic-v3"),
    (_SOC_DTSI, "/timer", "arm,armv8-timer"),
    (_SOC_DTSI, "/clk26m", "fixed-clock"),
    (_SOC_DTSI, "/clk13m", "fixed-clock"),
    (_SOC_DTSI, "/ulposc", "fixed-clock"),
    (_SOC_DTSI, "/soc", "simple-bus"),
    (f"{DTS_DIR}/mt6899-fingerprint.dtsi", "/odm", "simple-bus"),
} | {(_SOC_DTSI, f"/cpus/cpu@{n:x}", "arm,armv8")
     for n in range(0, 0x800, 0x100)})


def _norm(text: str) -> str:
    """Minusculas sem acento/zero-width: contrabando disfarcado nao passa."""
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    text = unicodedata.normalize("NFKD", text)
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


def _strip_c_comments(text: str) -> str:
    """Remove /* */ e // fora de strings, preservando linhas."""
    out, i, n = [], 0, len(text)
    while i < n:
        if text.startswith("/*", i):
            j = text.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if c == "\n" else " "
                               for c in text[i:j]))
            i = j
        elif text.startswith("//", i):
            j = text.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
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


class Tree:
    """Leitura fail-closed: ausente, symlink ou gigante = erro do gate."""

    def __init__(self, root: Path, errors: list[str]):
        self.root, self.errors = root, errors

    def read(self, gate: str, rel: str) -> str | None:
        path = self.root / rel
        if path.is_symlink() or not path.is_file():
            self.errors.append(f"{gate}: fonte ausente/symlink: {rel}")
            return None
        if path.stat().st_size > MAX_FILE:
            self.errors.append(f"{gate}: fonte gigante (>{MAX_FILE}B): {rel}")
            return None
        return path.read_text(encoding="utf-8", errors="strict")

    def glob(self, gate: str, rel_dir: str, patterns: tuple[str, ...],
             required: bool = True):
        base = self.root / rel_dir
        if base.is_symlink():
            self.errors.append(f"{gate}: diretorio symlink: {rel_dir}")
            return []
        if not base.is_dir():
            if required:
                self.errors.append(
                    f"{gate}: diretorio ausente: {rel_dir}")
            return []
        found = sorted({p for pat in patterns for p in base.rglob(pat)
                        if p.is_file()})
        if not found and required:
            self.errors.append(f"{gate}: nenhuma fonte em {rel_dir} {patterns}")
        return found

    def read_path(self, gate: str, path: Path) -> str | None:
        return self.read(gate, str(path.relative_to(self.root)))


def _label_status(board_stripped: str) -> dict[str, list[str]]:
    """label -> statuses declarados em blocos &label { ... }; do board."""
    labels: dict[str, list[str]] = {}
    for label, body in LABEL_RE.findall(board_stripped):
        labels.setdefault(label, []).extend(STATUS_RE.findall(body))
    return labels


def _compatible_sem_status(stripped: str):
    """([(caminho, compatible)], malformado) dos nos com compatible
    direto e sem status proprio, em DTS ja sem comentarios.

    Parser estrutural minimo (pilha de chaves, strings respeitadas):
    nao interpreta valores, so sabe em que no cada compatible/status
    direto esta. status em qualquer forma conta como presente -- o
    valor quem valida e o STATUS_RE do G1. Chave desbalanceada =
    malformado (fail-closed, nao "sem nos")."""
    text = re.sub(r"^[ \t]*#.*$", "", stripped, flags=re.M)
    stack: list[list] = []  # [caminho, compatible|None, tem_status]
    found: list[tuple[str, str]] = []
    malformed = False
    buf = ""
    for tok in re.split(r'("(?:[^"\\]|\\.)*")', text):
        if tok.startswith('"'):
            buf += tok
            continue
        for part in re.split(r"([{};])", tok):
            if part == "{":
                header = " ".join(buf.split())
                buf = ""
                header = re.sub(r"^[A-Za-z0-9_]+\s*:\s*", "", header)
                words = header.split()
                name = words[-1] if words else "?"
                parent = stack[-1][0] if stack else ""
                if name == "/":
                    path = "/"
                else:
                    path = f"{parent.rstrip('/')}/{name}"
                stack.append([path, None, False])
            elif part == "}":
                buf = ""
                if not stack:
                    malformed = True
                    continue
                path, compat, has_status = stack.pop()
                if compat is not None and not has_status:
                    found.append((path, compat))
            elif part == ";":
                stmt = " ".join(buf.split())
                buf = ""
                if stack:
                    match = re.match(r'compatible\s*=\s*"([^"]*)"', stmt)
                    if match:
                        stack[-1][1] = match.group(1)
                    elif re.match(r"status\s*=", stmt):
                        stack[-1][2] = True
            else:
                buf += part
    if stack:
        malformed = True
    return found, malformed


def check(root: Path, environ: dict | None = None) -> tuple[dict, list[str]]:
    errors: list[str] = []
    env = os.environ if environ is None else environ
    for var in ("ENABLE_ALLOWED", "RODIN_ENABLE_ALLOWED"):
        if var in env and env[var] != "0":
            errors.append(f"G5: env {var}={env[var]!r} tenta levantar "
                          f"ENABLE_ALLOWED=0 (fail-closed)")
    assert ENABLE_ALLOWED == 0 and HW == 0  # constante, nunca configuravel
    tree = Tree(root, errors)
    counts = {"okay": 0, "disabled": 0, "enable_allowed_defines": 0}

    agents = tree.read("G0", "AGENTS.md") or ""
    roadmap = tree.read("G0", "docs/roadmap.md") or ""
    board_raw = tree.read("G0", BOARD_DTS) or ""
    defconfig = tree.read("G0", DEFCONFIG) or ""

    # G0 -- inventario e identidade.
    for name, text in (("AGENTS.md", agents), ("docs/roadmap.md", roadmap),
                       (BOARD_DTS, board_raw)):
        if MARKER not in text:
            errors.append(f"G0: {name} sem marcador {MARKER}")
    if "HW=0" not in agents:
        errors.append("G0: AGENTS.md sem HW=0")
    if not re.search(r"\bHW\s+0/190\b", roadmap):
        errors.append("G0: roadmap sem 'HW 0/190' (HW promovido?)")
    for gid, state in GATE_STATES.items():
        row = re.search(rf"^\|\s*{gid}\b[^|]*\|[^|]*\|\s*([^|]+?)\s*\|",
                        roadmap, re.M)
        if row is None:
            errors.append(f"G0: roadmap sem linha do gate {gid}")
        elif state not in row.group(1):
            errors.append(f"G0: gate {gid} promovido no roadmap: "
                          f"{row.group(1)!r} != {state!r} sem prova")
    board = _strip_c_comments(board_raw)
    if not re.search(r'compatible\s*=\s*"xiaomi,rodin"\s*,\s*'
                     r'"mediatek,mt6899"\s*;', board):
        errors.append("G0: compatible do board != xiaomi,rodin + mt6899")
    if not defconfig.strip():
        errors.append("G0: defconfig vazio")

    # G1 -- DT: um unico okay (uart0), resto disabled. Scan cobre o
    # dts/ inteiro (nao so mediatek/) e qualquer *.dts/*.dtsi/*.dtso
    # em arch/ (F1 residual: .dts em arch/ fora de boot/dts/ escapava;
    # lab/ fica fora de proposito -- fixtures fail-* intencionais).
    dts_files = sorted(
        set(tree.glob("G1", DTS_ROOT, ("*.dts", "*.dtsi", "*.dtso")))
        | set(tree.glob("G1", "arch", ("*.dts", "*.dtsi", "*.dtso"),
                        required=False)))
    okay_where: list[str] = []
    allowlist_seen: set = set()
    for path in dts_files:
        text = tree.read_path("G1", path)
        if text is None:
            continue
        stripped = _strip_c_comments(text)
        rel = str(path.relative_to(root))
        if "/delete-property/" in stripped or "/delete-node/" in stripped:
            errors.append(f"G1: {rel} usa /delete-* (esconde status?)")
        sem_strings = re.sub(r'"(?:[^"\\]|\\.)*"', '""', stripped)
        for m in CASE_PROP_RE.finditer(sem_strings):
            if m.group(1) not in ("status", "compatible"):
                errors.append(
                    f"G1: {rel} propriedade {m.group(1)!r} com caixa "
                    f"trocada (OF e case-sensitive: no fica sem "
                    f"status/compatible real; flip de caixa nao passa)")
        if STATUS_LIST_RE.search(stripped):
            errors.append(f"G1: {rel} status em lista de strings "
                          f"(forma proibida; OF le a primeira)")
        for m in NONLITERAL_PROP_RE.finditer(sem_strings):
            errors.append(f"G1: {rel} {m.group(1)} com valor nao-literal "
                          f"(macro do cpp esconde o valor do STATUS_RE; "
                          f"so string literal prova disabled/compatible)")
        for value in STATUS_RE.findall(stripped):
            if value == "okay":
                counts["okay"] += 1
                okay_where.append(rel)
            elif value == "disabled":
                counts["disabled"] += 1
            else:
                errors.append(f"G1: {rel} status={value!r} "
                              f"(so okay/disabled; 'ok' nao vale)")
        sem_status, malformado = _compatible_sem_status(stripped)
        if malformado:
            errors.append(f"G1: {rel} estrutura de nos malformada "
                          f"(chaves desbalanceadas; fail-closed)")
        for node_path, compat in sem_status:
            key = (rel, node_path, compat)
            if key in STATUS_ABSENT_ALLOWLIST:
                allowlist_seen.add(key)
            else:
                errors.append(
                    f"G1: {rel}:{node_path} compatible={compat!r} sem "
                    f"status proprio (ausencia = habilitado em DT; "
                    f"flip por remocao nao passa)")
    stale = STATUS_ABSENT_ALLOWLIST - allowlist_seen
    if stale:
        errors.append(f"G1: allowlist de status ausente obsoleta "
                      f"{sorted(stale)} (no sumiu ou ganhou status; "
                      f"atualizar consciente, nao deixar esconderijo)")
    if counts["okay"] != 1 or okay_where != [BOARD_DTS]:
        errors.append(f"G1: status okay={counts['okay']} em {okay_where}, "
                      f"esperado exatamente 1 no board (uart0)")
    if not re.search(r'&uart0\s*\{\s*status\s*=\s*"okay"\s*;\s*\}', board):
        errors.append('G1: unico okay nao e &uart0 { status = "okay"; }')
    if counts["disabled"] < DISABLED_FLOOR:
        errors.append(f"G1: disabled={counts['disabled']} < "
                      f"{DISABLED_FLOOR} (piso ratchet: DT amputado ou "
                      f"status removido esconde enable?)")
    labels = _label_status(board)

    def require_disabled(gate: str, wanted: tuple[str, ...]) -> None:
        for label in wanted:
            got = labels.get(label)
            if got != ["disabled"]:
                errors.append(f"{gate}: &{label} status={got}, "
                              f"esperado ['disabled'] no board")

    # G2 -- clocks/power/IOMMU: ENABLE_ALLOWED=0 em toda a fonte real.
    # sound/ entra no scan: e fonte compilavel (AFE/DL0) fora de
    # drivers/ -- sem ela, #define *_ENABLE_ALLOWED 1 ou
    # request_firmware em sound/**/*.c passava rc=0 (lote 0397).
    src_files = (tree.glob("G2", "drivers", ("*.c", "*.h")) +
                 tree.glob("G2", "sound", ("*.c", "*.h")) +
                 tree.glob("G2", "include", ("*.h",)) +
                 tree.glob("G2", "arch",
                           ("*.h", "*.dts", "*.dtsi", "*.dtso")))
    driver_texts: list[tuple[str, str]] = []
    for path in src_files:
        text = tree.read_path("G2", path)
        if text is None:
            continue
        stripped = _strip_c_comments(text)
        rel = str(path.relative_to(root))
        if rel.startswith(("drivers/", "sound/")):
            driver_texts.append((rel, stripped))
        for name, value in DEFINE_RE.findall(stripped):
            counts["enable_allowed_defines"] += 1
            if value != "0":
                errors.append(f"G2: {rel}: {name}={value} != 0 "
                              f"(ENABLE_ALLOWED=0 e trava dura)")
        if UNDEF_RE.search(stripped):
            errors.append(f"G2: {rel}: #undef de *_ENABLE_ALLOWED")
        if re.search(r"ENABLE_ALLOWED\s*[:=]\s*1\b", _norm(stripped)):
            errors.append(f"G2: {rel}: ENABLE_ALLOWED=1 na fonte")
    if counts["enable_allowed_defines"] < 1:
        errors.append("G2: nenhum *_ENABLE_ALLOWED definido "
                      "(trava removida da fonte?)")
    require_disabled("G2", G2_LABELS)

    # Configs: nenhum fragmento levanta enable/cpufreq por tras do DT.
    for path in tree.glob("G2", CONFIG_DIR, ("*defconfig", "*.config")):
        text = tree.read_path("G2", path)
        if text is None:
            continue
        rel = str(path.relative_to(root))
        for line in text.splitlines():
            line = line.strip()
            if line.startswith("#") or "=" not in line:
                continue
            sym, _, val = line.partition("=")
            if "ENABLE_ALLOWED" in sym and val.strip() not in ("n",):
                errors.append(f"G2: {rel}: {line} levanta ENABLE_ALLOWED")
            if sym in ("CONFIG_ARM_MEDIATEK_CPUFREQ", "CONFIG_CPUFREQ_DT") \
                    and val.strip() in ("y", "m"):
                errors.append(f"G4: {rel}: {line} (cpufreq sem G4)")

    # G3 -- drivers/firmware fail-closed.
    require_disabled("G3", G3_LABELS)
    for rel, stripped in driver_texts:
        if re.search(r"\brequest_firmware(_nowait|_direct)?\s*\(", stripped):
            errors.append(f"G3: {rel}: request_firmware sem G3 fechado")

    # G4 -- OPP/termica/userspace: nada atua, rotulo nao-flashable.
    opp_raw = tree.read("G4", OPP_DTSI) or ""
    opp_status = STATUS_RE.findall(_strip_c_comments(opp_raw))
    if len(opp_status) < 5 or any(s != "disabled" for s in opp_status):
        errors.append(f"G4: {OPP_DTSI} statuses={opp_status}, "
                      f"esperado >=5 todos disabled")
    if not re.search(r'^CONFIG_LOCALVERSION="[^"]*nao-flashable[^"]*"$',
                     defconfig, re.M):
        errors.append("G4: LOCALVERSION sem 'nao-flashable' no defconfig")

    # G5 -- flash: nenhum caminho executavel, nenhuma promocao.
    for path in tree.glob("G5", "scripts", ("*.sh",)):
        text = tree.read_path("G5", path)
        if text is None:
            continue
        rel = str(path.relative_to(root))
        code = "\n".join(ln for ln in text.splitlines()
                         if not ln.lstrip().startswith("#"))
        for token in FORBIDDEN_SHELL:
            if token in _norm(code):
                errors.append(f"G5: {rel}: token de flash/escrita "
                              f"{token!r} em script executavel")
    for name, text in (("AGENTS.md", agents), ("docs/roadmap.md", roadmap),
                       (BOARD_DTS, board_raw)):
        norm = _norm(text)
        for pat in (r"flashable\s*[:=]\s*true", r"authorizes\s*[:=]\s*true",
                    r"enable_allowed\s*[:=]\s*1\b", r"\bhw\s*[:=]\s*[1-9]"):
            if re.search(pat, norm):
                errors.append(f"G5: {name}: promocao {pat!r} ({MARKER})")

    report = {
        "verdict": VERDICT, "marker": MARKER, "flashable": False,
        "authorizes": False, "enable_allowed": ENABLE_ALLOWED, "hw": HW,
        "gates": {gid: GATE_STATES[gid] for gid in GATE_IDS},
        "gates_cumpridos": [], "counts": counts, "errors": errors,
    }
    return report, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--root", type=Path,
                        default=Path(__file__).resolve().parents[1],
                        help="raiz da arvore 7.3 (default: raiz do repo)")
    args = parser.parse_args(argv)  # sem --enable: argparse reprova
    try:
        report, errors = check(args.root.resolve())
    except (OSError, UnicodeDecodeError) as exc:
        print(f"FAIL G0-G5: {exc} ({MARKER}, ENABLE_ALLOWED=0)",
              file=sys.stderr)
        return 2
    print(json.dumps(report, ensure_ascii=False, sort_keys=True))
    if errors:
        for err in errors:
            print(f"FAIL {err}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
