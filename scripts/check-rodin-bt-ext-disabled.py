#!/usr/bin/env python3
# Fail closed: Bluetooth estrangeiro/residual no rodin, Linux 7.3.
#
# NAO-FLASHABLE, HW=0.  O BT real do rodin e o consys MT6899
# (disabled, sem provider/firmware).  Na base 7f75f7fa so 18 BT_*
# estavam pinados off em rodin_defconfig/seed-off.config, o
# fragmento rodin-73-connsys.config so pinava BT (espelho furado) e
# 43 simbolos upstream (PIN v7.3.11: net/bluetooth + rfcomm/bnep/
# hidp + drivers/bluetooth) nao tinham pin nenhum: BT_BREDR/BT_LE_
# L2CAP_ECRED/BT_DEBUGFS ligam por default se BT flipar, e
# BT_HCIBTUSB_BCM/RTL, BT_MTKSDIO/MTKUART, BT_ATH3K, BT_INTEL_PCIE
# etc. entram por select/fragmento.  O checker connsys nao os via
# (FLIP_SYMBOLS manual, pin por substring) e era orfao: mini-build
# so chamava o checker de audio.  Mutacao provada na base:
# CONFIG_BT_MTK=y + CONFIG_BT_ATH3K=m + CONFIG_BT_INTEL_PCIE=y no
# defconfig -> connsys PASS exit 0.
#
# Aqui: os 61 BT/BT_* upstream pinados off, linha exata, exatamente
# 1x em cada um dos 3 espelhos (defconfig, seed, fragmento connsys);
# qualquer flip da familia BT(_*) em qualquer arch/arm64/configs/*
# reprova (espacos/trailing contam, filho futuro BT_FUTURO_X9
# reprova), sem falso positivo em BTRFS_FS/BLK_WBT/BLK_WBT_MQ.
# Pin em comentario maior, duplicado ou espelho ausente = FAIL.
#
# vigia-1913 lane7: o regex antigo era fail-open p/ contrabando
# (" CONFIG_BT=y", tab, "CONFIG_BT_ATH3K=y#x", "CONFIG_BT=y;",
# export/aspas/maiuscula), extras fora do glob (arquivo sem sufixo,
# .config.bak ou subdir em configs/ nunca eram lidos) e delegacao
# morta/skip (wiring no mini-build comentado ou com "|| true"
# passava: o checker nem lia o mini-build e o teste so contava a
# substring).  Agora: flip BT(_*) em qualquer forma reprova, todo
# arquivo sob configs/ (recursivo, qualquer sufixo) e varrido e o
# wiring tem que ser a linha viva exata, 1x, antes do fetch.
#
# lane0246: fi/esac eram contados em qualquer posicao da linha, entao
# "echo fi" (ou echo esac / x=fi) dentro de um if/case morto zerava a
# profundidade e o wiring condicional passava como vivo.  Agora fi/esac
# so contam como fechamento em inicio de comando (comeco da linha ou
# apos ";"), igual as aberturas if/case.
#
# lote0370: so if/case/funcao-nome() eram rastreados, entao wiring
# morto em "while false; do"/"for x in; do", apos "exit 0" incondicional,
# em "function nome {" (sem parenteses) ou como continuacao de
# "false &&" passava como vivo (5 mutantes PASS).  Agora loops
# while/until/for/select contam profundidade (fecham em done),
# exit/exec incondicional em profundidade 0 antes do wiring reprova,
# a forma "function nome {" conta como funcao e linha anterior util
# terminada em &&/||/|/\ reprova (wiring condicional/argumento).
#
# lote0380: heredoc so era detectado com o delimitador no fim da
# linha, entao "cat <<'EOF' >/dev/null" com o wiring no corpo
# passava como vivo (o shell consome a linha como texto e o checker
# nunca executa).  Agora delimitador seguido de redirecionamento/
# pipe/";" tambem conta, com fila p/ varios heredocs na mesma
# linha, sem casar here-string <<< nem shift aritmetico.
#
# Usage: check-rodin-bt-ext-disabled.py [--root ROOT]
import argparse
import pathlib
import re
import sys

MIRRORS = [
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "arch/arm64/configs/rodin-73-connsys.config",
]
CONFIGS_DIR = "arch/arm64/configs"
PINNED_OFF = [
    "BT", "BT_RFCOMM", "BT_RFCOMM_TTY", "BT_HIDP",
    "BT_LE", "BT_LEDS", "BT_DEBUGFS", "BT_HCIBTUSB",
    "BT_HCIBTUSB_MTK", "BT_HCIBTSDIO", "BT_HCIUART", "BT_HCIUART_LL",
    "BT_HCIUART_BCM", "BT_HCIUART_QCA", "BT_HCIUART_MRVL", "BT_MRVL",
    "BT_MRVL_SDIO", "BT_NXPUART", "BT_BREDR", "BT_LE_L2CAP_ECRED",
    "BT_6LOWPAN", "BT_MSFTEXT", "BT_AOSPEXT", "BT_SELFTEST",
    "BT_SELFTEST_ECDH", "BT_SELFTEST_SMP", "BT_FEATURE_DEBUG", "BT_BNEP",
    "BT_BNEP_MC_FILTER", "BT_BNEP_PROTO_FILTER", "BT_INTEL", "BT_BCM",
    "BT_RTL", "BT_QCA", "BT_MTK", "BT_HCIBTUSB_AUTOSUSPEND",
    "BT_HCIBTUSB_POLL_SYNC", "BT_HCIBTUSB_BCM", "BT_HCIBTUSB_RTL", "BT_HCIUART_SERDEV",
    "BT_HCIUART_H4", "BT_HCIUART_NOKIA", "BT_HCIUART_BCSP", "BT_HCIUART_ATH3K",
    "BT_HCIUART_3WIRE", "BT_HCIUART_INTEL", "BT_HCIUART_RTL", "BT_HCIUART_AG6XX",
    "BT_HCIUART_AML", "BT_HCIBCM203X", "BT_HCIBCM4377", "BT_HCIBPA10X",
    "BT_HCIBFUSB", "BT_HCIVHCI", "BT_ATH3K", "BT_MTKSDIO",
    "BT_MTKUART", "BT_QCOMSMD", "BT_HCIRSI", "BT_VIRTIO",
    "BT_INTEL_PCIE",
]
FLIP_RE = re.compile(
    r"^\s*(?:export\s+)?CONFIG_(BT(?:_[A-Z0-9]+)*)\s*=\s*[\"']?[ymYM].*$")
MINI_BUILD = "scripts/ci/mini-build.sh"
WIRING_LINE = ('python3 "$ROOT/scripts/check-rodin-bt-ext-disabled.py" '
               '--root "$ROOT"')
FETCH_MARKER = 'git -C "$TREE" fetch'


def check_texts(texts):
    """texts: {relpath: text} de todos os configs. [] = PASS."""
    errors = []
    for rel in MIRRORS:
        if rel not in texts:
            errors.append(f"espelho ausente: {rel}")
    for rel, text in sorted(texts.items()):
        for line in text.splitlines():
            m = FLIP_RE.match(line)
            if m:
                errors.append(f"CONFIG_{m.group(1)} ligado em {rel}")
    for rel in MIRRORS:
        if rel not in texts:
            continue
        lines = texts[rel].splitlines()
        for sym in PINNED_OFF:
            n = lines.count(f"# CONFIG_{sym} is not set")
            if n != 1:
                errors.append(
                    f"CONFIG_{sym} pin off {n}x em {rel} (esperado 1x)")
    return errors


def check_wiring(text):
    """Delegacao viva: linha exata 1x antes do fetch. [] = PASS.

    Qualquer outra mencao ao checker (comentario, echo, if false,
    "|| true"/"|| :" = skip) reprova: substring nao e execucao.
    """
    errors = []
    lines = text.splitlines()
    exact = [i for i, ln in enumerate(lines) if ln.strip() == WIRING_LINE]
    for i, ln in enumerate(lines):
        if "check-rodin-bt-ext-disabled.py" in ln and i not in exact:
            errors.append(f"wiring morto/skip no mini-build linha {i + 1}: "
                          f"{ln.strip()}")
    if len(exact) != 1:
        errors.append(f"wiring bt-ext {len(exact)}x no mini-build "
                      "(esperado 1x linha viva exata)")
    # Lane0028: linha exata dentro de if/case/funcao/heredoc morto
    # nao executa (mutante if false/funcao nunca chamada passava).
    if exact:
        depth = 0
        heredocs = []
        terminated = False
        for ln in lines[:exact[0]]:
            t = ln.strip()
            if heredocs:
                if t == heredocs[0]:
                    heredocs.pop(0)
                continue
            if not t.startswith("#"):
                # Delimitador pode vir seguido de redirecionamento,
                # pipe ou ";" ("cat <<'EOF' >/dev/null"): o corpo
                # segue sendo texto ate a linha do delimitador.
                # (?<!<) e delimitador [A-Za-z_] evitam casar o
                # here-string <<< e o shift aritmetico <<2/<<n.
                for m in re.finditer(
                        r"(?<!<)<<-?\s*(?:'([^']+)'|\"([^\"]+)\""
                        r"|([A-Za-z_][\w.-]*))(?=[\s>|;&)}]|$)", t):
                    if "((" in t[:m.start()] and "))" not in t[:m.start()]:
                        continue
                    heredocs.append(next(g for g in m.groups() if g))
            if not t.startswith("#"):
                # exit/exec incondicional (profundidade 0, inicio de
                # comando): o script nunca chega ao wiring.
                if depth == 0 and re.match(
                        r"(?:exit\b|exec\s+(?![<>0-9])\S)", t):
                    terminated = True
                depth += len(re.findall(r"(?:^|;)\s*(?:if|case)\b", t))
                depth += len(re.findall(
                    r"(?:^|;)\s*(?:while|until|for|select)(?=[\s(])", t))
                depth -= len(re.findall(
                    r"(?:^|;)\s*(?:fi|esac)\b", t))
                depth -= len(re.findall(
                    r"(?:^|;)\s*done(?:\s|;|$|[<>])", t))
                if re.match(r"(?:function\s+[A-Za-z_]\w*(?:\s*\(\))?"
                            r"|[A-Za-z_]\w*\s*\(\))\s*\{", t):
                    depth += 1
                elif t == "}":
                    depth -= 1
                depth = max(0, depth)
        # Continuacao: linha util anterior terminada em &&/||/|/\
        # torna o wiring condicional ou argumento, nao execucao.
        prev = [ln.strip() for ln in lines[:exact[0]]
                if ln.strip() and not ln.strip().startswith("#")]
        continuation = bool(prev) and (
            prev[-1].endswith(("&&", "||", "|", "\\")))
        if depth or heredocs or terminated or continuation:
            errors.append("wiring bt-ext em bloco morto/condicional "
                          "no mini-build (nao executa)")
    fetch = [i for i, ln in enumerate(lines) if FETCH_MARKER in ln]
    if not fetch:
        errors.append("mini-build sem fetch (ordem do wiring inverificavel)")
    elif exact and exact[0] > fetch[0]:
        errors.append("wiring bt-ext depois do fetch no mini-build")
    return errors


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(
        pathlib.Path(__file__).resolve().parents[1]))
    root = pathlib.Path(ap.parse_args(argv).root)
    cfg_dir = root / CONFIGS_DIR
    texts = {}
    errors = []
    if cfg_dir.is_dir():
        # Extras: recursivo, qualquer sufixo (sem sufixo/.bak/subdir
        # tambem e varrido); ilegivel/binario/symlink quebrado = FAIL.
        for cfg in sorted(cfg_dir.rglob("*")):
            if cfg.is_dir() and not cfg.is_symlink():
                continue
            rel = f"{CONFIGS_DIR}/{cfg.relative_to(cfg_dir).as_posix()}"
            try:
                texts[rel] = cfg.read_text()
            except (OSError, UnicodeDecodeError) as e:
                errors.append(f"config ilegivel: {rel} ({e})")
    errors += check_texts(texts)
    try:
        errors += check_wiring((root / MINI_BUILD).read_text())
    except (OSError, UnicodeDecodeError) as e:
        errors.append(f"mini-build ausente/ilegivel: {MINI_BUILD} ({e})")
    if errors:
        for e in errors:
            print(f"FAIL: {e}")
        return 1
    print(f"PASS: {len(PINNED_OFF)} BT/BT_* pinados off nos 3 espelhos, "
          "zero flip BT em arch/arm64/configs, wiring vivo pre-fetch "
          "(NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
