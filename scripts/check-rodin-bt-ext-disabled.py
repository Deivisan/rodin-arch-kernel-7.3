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
# lote0399: a contagem estrutural lia a linha crua, entao fechamento
# dentro de string/comentario ("echo \"; fi\"", "true # ; fi") zerava
# a profundidade de um "if false" e o wiring morto passava como vivo;
# abertura apos &&/||/|/{/then/do ("true && if false; then"), corpo
# de funcao em subshell ("nome() ("), exit sequencial ("true; exit 0",
# "fi; exit 0"), wiring em string multilinha, "set +e" mascarando o
# rc e funcao "python3()" sombreando o interpretador tambem passavam
# (mutantes PASS).  Agora cada linha e lexada (string/comentario/
# escape viram placeholder, delimitador de heredoc preservado a
# parte, estado de aspas atravessa linhas), aberturas/fechamentos
# contam em qualquer posicao de comando, exit/exec sequencial em
# profundidade final 0 reprova, o fetch tem que estar no codigo (nao
# em comentario/string) e errexit tem que estar vivo no wiring.
#
# lote0427: grupo nu "{" / subshell "(" nao contavam profundidade,
# entao wiring dentro de "{ ...; } || true" ou "( ... ) || true"
# passava como vivo com o rc mascarado (mutantes PASS, bash rc=0
# com checker falhando).  Agora o saldo de parenteses/chaves do
# codigo lexado (aritmetica ((...)) removida, padrao de case nao
# fecha grupo) conta profundidade: wiring dentro de grupo/subshell
# reprova; exit em grupo de chaves segue terminando o script e
# "set -e" em subshell nao liga errexit do pai.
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


def _lex_shell(line, state):
    """Lexa 1 linha de shell: (codigo, codigo_heredoc, estado).

    String/comentario/escape viram placeholder "x" no codigo, p/
    fechamento dentro de aspas/comentario nao zerar profundidade.
    No codigo_heredoc o delimitador entre aspas e preservado
    (<<'EOF' continua detectavel) sem vazar p/ a contagem
    estrutural.  Estado = aspas/backtick abertos ao fim da linha
    (string multilinha: wiring dentro dela e texto, nao execucao).
    """
    code, hcode = [], []
    i, n = 0, len(line)

    def emit(s, hs=None):
        code.append(s)
        hcode.append(s if hs is None else hs)

    def scan_quoted(j, quote, ansi=False):
        # Retorna (conteudo, indice_apos_fecho ou None se nao fecha).
        buf = []
        while j < n:
            c = line[j]
            if c == "\\" and (ansi or quote in ('"', "`")) \
                    and j + 1 < n and line[j + 1] in '$`"\\\'':
                buf.append(line[j + 1])
                j += 2
                continue
            if c == quote:
                return "".join(buf), j + 1
            buf.append(c)
            j += 1
        return "".join(buf), None

    if state is not None:
        quote = state[-1]
        _, j = scan_quoted(0, quote, ansi=state.startswith("$"))
        if j is None:
            return "x", "x", state
        state = None
        i = j
    while i < n:
        c = line[i]
        if c == "\\":
            if i + 1 < n:
                emit("x")
                i += 2
            else:
                emit("\\")
                i += 1
            continue
        if c == "#" and (not code or code[-1][-1] in " \t;&|()<>"):
            break
        if c in ("'", '"', "`"):
            ansi = c == "'" and bool(code) and code[-1].endswith("$")
            content, j = scan_quoted(i + 1, c, ansi=ansi)
            # Delimitador de heredoc entre aspas: preserva no hcode.
            tail = "".join(hcode)
            if re.search(r"(?<!<)<<-?\s*$", tail) and "'" not in content:
                emit("x", "'" + content + "'")
            elif re.search(r"(?<!<)<<-?\s*$", tail) \
                    and '"' not in content:
                emit("x", '"' + content + '"')
            else:
                emit("x")
            if j is None:
                return "".join(code), "".join(hcode), \
                    ("$" + c if ansi else c)
            i = j
            continue
        emit(c)
        i += 1
    return "".join(code), "".join(hcode), state


# Posicao de comando: inicio, apos ; & | ( {, apos then/do/else/
# elif/! ou apos ")" (corpo de funcao "nome() if..." e ramo de
# case "padrao) if...").  Palavra como argumento ("echo if") nao
# conta; padrao de case ("fi)") nao conta pelo lookahead.
_CMD = r"(?:^|[;&|({]\s*|(?:\bthen|\bdo|\belse|\belif)\s+|!\s*|\)\s*" \
       r"|\bfunction\s+[A-Za-z_]\w*(?:\s*\(\))?\s+)"
_OPEN_RE = re.compile(
    _CMD + r"(?:if|case|while|until|for|select)(?=[\s(;&|]|$)")
_CLOSE_RE = re.compile(_CMD + r"(?:fi|esac|done)(?=[\s;&|)<>]|$)")
_FUNC = r"(?:function\s+[A-Za-z_]\w*(?:\s*\(\))?|[A-Za-z_]\w*\s*\(\))"
_FUNC_BRACE_RE = re.compile(_CMD + _FUNC + r"\s*\{")
_FUNC_SUBSHELL_RE = re.compile(_CMD + _FUNC + r"\s*\(")
_BRACE_CLOSE_RE = re.compile(_CMD + r"\}(?=[\s;&|>]|$)")
_SUBSHELL_CLOSE_RE = re.compile(r"(?:^|;)\s*\)\s*(?:;|&&|\|\||>|$)")
_EXIT = r"(?:builtin\s+|command\s+)?(?:exit(?=[\s;&|]|$)" \
        r"|exec\s+(?![<>0-9])\S)"
# exit/exec sequencial incondicional: segmentos simples separados
# por ";" (sem |/&&/{}/() antes, que o tornariam condicional),
# ou logo apos fechamento de bloco ("fi; exit 0", "}; exit 0").
_SEQ_EXIT_RE = re.compile(
    r"^\s*(?:(?:[^\s;&|(){}]+|\}|\))(?:\s+[^;&|(){}]*)?;\s*)*"
    + _EXIT)
_AFTER_CLOSE_EXIT_RE = re.compile(
    r"(?:^|;)\s*(?:\}|\)|fi|esac|done)\s*;\s*" + _EXIT)
_GROUP_EXIT_RE = re.compile(r"^\s*\{\s*" + _EXIT)
_PYTHON3_SHADOW_RE = re.compile(
    r"(?:^|[;&|]\s*)(?:function\s+python3(?=[\s({]|$)"
    r"|python3\s*\(\))")
_SET_RE = re.compile(r"(?:^|[;&|]\s*)set\s+([^;&|]+)")
_FETCH_RE = re.compile(r"(?:^|[;&|]\s*)git\s+-C\s+\S+\s+fetch\b")
_CASE_OPEN_RE = re.compile(_CMD + r"case(?=[\s(;&|]|$)")
_ESAC_RE = re.compile(_CMD + r"esac(?=[\s;&|)<>]|$)")
_CASE_PATTERN_RE = re.compile(r"^\s*[^\s()]+\)")
_ARITH_RE = re.compile(r"\(\(.*?\)\)")


def check_wiring(text):
    """Delegacao viva: linha exata 1x antes do fetch. [] = PASS.

    Qualquer outra mencao ao checker (comentario, echo, if false,
    "|| true"/"|| :\" = skip) reprova: substring nao e execucao.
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
    # Linha exata dentro de bloco morto/condicional/string/heredoc
    # nao executa; sem errexit vivo o rc dela e mascarado.
    if exact:
        depth = 0        # if/case/loops
        func_depth = 0   # corpo de funcao { } ou ( )
        paren_depth = 0  # subshell/grupo ( ) nu
        brace_depth = 0  # grupo { } nu (funcao conta 2x, ok)
        case_depth = 0   # p/ padrao de case nao fechar grupo
        heredocs = []
        terminated = False
        shadowed = False
        errexit = False
        state = None
        prev_code = []
        for idx, ln in enumerate(lines[:exact[0]]):
            t = ln.strip()
            if heredocs:
                if t == heredocs[0]:
                    heredocs.pop(0)
                continue
            started_quoted = state is not None
            code, hcode, state = _lex_shell(ln, state)
            code, hcode = code.strip(), hcode.strip()
            if code.strip():
                prev_code.append(code.strip())
            if not started_quoted:
                # Delimitador pode vir seguido de redirecionamento,
                # pipe ou ";" ("cat <<'EOF' >/dev/null"): o corpo
                # segue sendo texto ate a linha do delimitador.
                # (?<!<) e delimitador [A-Za-z_] evitam casar o
                # here-string <<< e o shift aritmetico <<2/<<n.
                for m in re.finditer(
                        r"(?<!<)<<-?\s*(?:'([^']+)'|\"([^\"]+)\""
                        r"|([A-Za-z_][\w.-]*))(?=[\s>|;&)}]|$)", hcode):
                    if "((" in hcode[:m.start()] \
                            and "))" not in hcode[:m.start()]:
                        continue
                    heredocs.append(next(g for g in m.groups() if g))
            opens = len(_OPEN_RE.findall(code))
            closes = len(_CLOSE_RE.findall(code))
            func_opens = len(_FUNC_BRACE_RE.findall(code)) \
                + len(_FUNC_SUBSHELL_RE.findall(code))
            func_closes = 0
            if func_depth or func_opens:
                func_closes = len(_BRACE_CLOSE_RE.findall(code)) \
                    + len(_SUBSHELL_CLOSE_RE.findall(code))
                # "nome() (echo hi)" fecha na mesma linha.
                if func_opens and code.rstrip().endswith(")") \
                        and not _SUBSHELL_CLOSE_RE.search(code):
                    func_closes += 1
            depth_after = max(0, depth + opens - closes)
            func_after = max(0, func_depth + func_opens - func_closes)
            code_g = _ARITH_RE.sub("x", code)
            paren_delta = code_g.count("(") - code_g.count(")")
            case_opens = len(_CASE_OPEN_RE.findall(code))
            case_closes = len(_ESAC_RE.findall(code))
            if paren_delta < 0 and case_depth + case_opens > 0 \
                    and _CASE_PATTERN_RE.match(code):
                paren_delta += 1
            paren_after = max(0, paren_depth + paren_delta)
            brace_after = max(0, brace_depth + code_g.count("{")
                              - code_g.count("}"))
            case_after = max(0, case_depth + case_opens - case_closes)
            # exit/exec sequencial com profundidade final 0 e sem
            # abertura na linha: o script nunca chega ao wiring.
            # (exit apos "||"/"&&"/dentro de bloco e condicional.)
            if depth_after == 0 and func_after == 0 \
                    and paren_after == 0 and not opens \
                    and not func_opens and (
                        _SEQ_EXIT_RE.search(code)
                        or _AFTER_CLOSE_EXIT_RE.search(code)
                        or _GROUP_EXIT_RE.search(code)):
                terminated = True
            if _PYTHON3_SHADOW_RE.search(code):
                shadowed = True
            # errexit: "set +e" em qualquer lugar desliga (fail-
            # closed); religar so conta incondicional em depth 0.
            for m in _SET_RE.finditer(code):
                args = m.group(1).split()
                for k, a in enumerate(args):
                    if a == "--":
                        break
                    if a.startswith("+") and "e" in a[1:] \
                            and not a.startswith("+o"):
                        errexit = False
                    elif a == "+o" and args[k + 1:k + 2] == ["errexit"]:
                        errexit = False
                    elif depth_after == 0 and func_after == 0 \
                            and paren_depth == 0 and paren_after == 0 \
                            and code_g[:m.start()].count("(") \
                            <= code_g[:m.start()].count(")") \
                            and not opens and not func_opens \
                            and ((a.startswith("-")
                                  and not a.startswith("-o")
                                  and "e" in a[1:])
                                 or (a == "-o"
                                     and args[k + 1:k + 2]
                                     == ["errexit"])):
                        errexit = True
            depth, func_depth = depth_after, func_after
            paren_depth, brace_depth = paren_after, brace_after
            case_depth = case_after
        # Continuacao: linha util anterior (codigo, sem string/
        # comentario) terminada em &&/||/|/\/$( torna o wiring
        # condicional, argumento ou captura, nao execucao viva.
        continuation = bool(prev_code) and prev_code[-1].endswith(
            ("&&", "||", "|", "\\", "$(", "$(("))
        if depth or func_depth or paren_depth or brace_depth \
                or heredocs or terminated \
                or continuation or state is not None or shadowed \
                or not errexit:
            errors.append("wiring bt-ext em bloco morto/condicional "
                          "no mini-build (nao executa)")
    # Fetch tem que estar no codigo lexado: fetch em comentario/
    # string/heredoc nao e fetch (ordem inverificavel = FAIL).
    fetch = []
    state = None
    heredocs = []
    for idx, ln in enumerate(lines):
        if heredocs:
            if ln.strip() == heredocs[0]:
                heredocs.pop(0)
            continue
        started_quoted = state is not None
        code, hcode, state = _lex_shell(ln, state)
        code, hcode = code.strip(), hcode.strip()
        if not started_quoted:
            for m in re.finditer(
                    r"(?<!<)<<-?\s*(?:'([^']+)'|\"([^\"]+)\""
                    r"|([A-Za-z_][\w.-]*))(?=[\s>|;&)}]|$)", hcode):
                if "((" in hcode[:m.start()] \
                        and "))" not in hcode[:m.start()]:
                    continue
                heredocs.append(next(g for g in m.groups() if g))
        if _FETCH_RE.search(code):
            fetch.append(idx)
    if not fetch:
        errors.append("mini-build sem fetch (ordem do wiring "
                      "inverificavel)")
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
