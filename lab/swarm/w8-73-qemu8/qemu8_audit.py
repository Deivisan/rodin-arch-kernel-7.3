"""qemu8: auditoria estatica fail-closed do workflow de smoke QEMU (7.3).

Eixo novo vs qemu1/3/4/5/6/7 (manifesto, gate DT, recibo, bundle,
evidencia, cenario x tempo): aqui o objeto auditado e o proprio YAML/shell
do CI. O smoke atual e falso por construcao -- kernel apontando para o
dispositivo nulo, rc mascarado e echo de sucesso incondicional -- e nenhum
checker anterior lia o workflow. Este modulo nao executa QEMU, nao prova
boot, nao prova probe mt6899. NAO-FLASHABLE, HW=0, authorizes=false.
Machine virt usa o DTB gerado pela propria virt: -dtb mt6899-rodin.dtb
(em qualquer forma: '-dtb X', '-dtb=X', '--dtb=X') e proibido, pois o
GICv3 do rodin @0x0c400000 e o mt6577-uart @0x11001000 nao existem na
virt (GICv2 @0x08000000, PL011 @0x09000000) -- falha de irqchip
(gic_of_init/sem interrupt controller) e log vazio sao o esperado.
Smoke virt nunca credita celula DT rodin: dt_rodin_credited=false.
"""
import re
import shlex

MAX_BYTES = 256 * 1024
MAX_TIMEOUT_S = 60
FLASHABLE_BASENAMES = {
    "boot.img", "vbmeta.img", "vendor_boot.img", "super.img", "dtbo.img",
    "init_boot.img", "recovery.img", "preloader.bin",
}
FORBIDDEN_FLAGS = {
    "-drive", "-hda", "-hdb", "-pflash", "-bios", "-device", "-netdev",
    "-blockdev", "-cdrom", "-usbdevice", "-dtb",
}
_SEG_SPLIT = re.compile(r"(\|\||&&|;|\|)")
_MASK_RE = re.compile(r"\|\|\s*(true\b|:|echo\b|printf\b|exit\s+0\b)")
_SUCCESS_RE = re.compile(r"\b\w*(?:OK|PASS|SUCCESS)\w*\b")
_CLAIM_RE = re.compile(
    r"(?:authorizes|flashable|probe\w*|hw\w*proven)\s*[:=]\s*true\b", re.I)


def _logical_lines(text):
    lines, buf = [], ""
    for raw in text.splitlines():
        stripped = raw.strip()
        if not buf and (not stripped or stripped.startswith("#")):
            continue  # comentario nao conta como prova de nada
        buf = (buf + " " + stripped) if buf else stripped
        if buf.endswith("\\"):
            buf = buf[:-1].rstrip()
            continue
        lines.append(buf)
        buf = ""
    if buf:
        lines.append(buf)
    return lines


def _segments(line):
    """[(operador_antes, tokens)] com shlex; [] se nao parseavel."""
    parts = _SEG_SPLIT.split(line)
    out, op = [], None
    for part in parts:
        if part in ("||", "&&", ";", "|"):
            op = part
            continue
        seg = part.strip()
        # descarta prefixo YAML de step: "- run:", "run:", "- name:" nao e cmd
        seg = re.sub(r"^-\s+run:\s*", "", seg)
        seg = re.sub(r"^run:\s*", "", seg)
        if not seg:
            continue
        try:
            tokens = shlex.split(seg)
        except ValueError:
            tokens = seg.split()
        if tokens:
            out.append((op, tokens, seg))
        op = None
    return out


def _cmd_index(tokens):
    """Indice do comando real, pulando timeout/sudo/env. None se ausente."""
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok == "sudo":
            i += 1
        elif tok == "timeout":
            i += 1
            while i < len(tokens) and tokens[i].startswith("-"):
                i += 2 if tokens[i] in ("-k", "--kill-after", "-s",
                                         "--signal") else 1
            i += 1  # o valor do timeout
        elif re.fullmatch(r"[A-Za-z_]\w*=.*", tok):
            i += 1
        else:
            return i
    return None


def _timeout_value(tokens):
    if "timeout" not in tokens:
        return None
    i = tokens.index("timeout") + 1
    while i < len(tokens) and tokens[i].startswith("-"):
        i += 2 if tokens[i] in ("-k", "--kill-after", "-s", "--signal") else 1
    if i >= len(tokens):
        return None
    m = re.fullmatch(r"(\d+(?:\.\d+)?)(s|m|h)?", tokens[i])
    if not m:
        return None
    val = float(m.group(1)) * {"s": 1, "m": 60, "h": 3600}[m.group(2) or "s"]
    return val


def _normalize_args(args):
    """-flag=valor / --flag=valor / --flag viram '-flag', 'valor'.

    Sem isso '-dtb=mt6899-rodin.dtb' escapava de FORBIDDEN_FLAGS (o
    token inteiro nao e '-dtb') e passava como workflow honesto.
    """
    out = []
    for tok in args:
        m = re.fullmatch(r"--?([A-Za-z][\w-]*)=(.*)", tok, re.S)
        if m:
            out += ["-" + m.group(1), m.group(2)]
        elif tok.startswith("--") and len(tok) > 2:
            out.append("-" + tok[2:])
        else:
            out.append(tok)
    return out


def _flag_value(args, flag):
    if flag not in args:
        return None
    i = args.index(flag)
    return args[i + 1] if i + 1 < len(args) else ""


def _artifact_bad(value):
    if not value:
        return True
    low = value.lower()
    base = low.rsplit("/", 1)[-1]
    return (low.startswith("/dev/") or low in ("null", "none", "/dev/null")
            or base in FLASHABLE_BASENAMES
            or "rodin" in low or "mt6899" in low)


def audit_text(text):
    """Veredito fail-closed. ok=True so p/ workflow honesto completo."""
    reasons = []

    def reject(code):
        if code not in reasons:
            reasons.append(code)

    if not isinstance(text, str) or not text.strip():
        reject("EMPTY_WORKFLOW")
        return _verdict(reasons, None)
    if "\x00" in text or len(text.encode("utf-8", "ignore")) > MAX_BYTES:
        reject("WORKFLOW_BINARY_OR_TOO_LARGE")
        return _verdict(reasons, None)
    if _CLAIM_RE.search(text):
        reject("FORBIDDEN_CLAIM_TRUE")
    if re.search(r"continue-on-error:\s*true\b", text):
        reject("CONTINUE_ON_ERROR_MASKS_RC")
    if re.search(r"\bset\s+\+e\b", text):
        reject("SET_PLUS_E_MASKS_RC")
    if _MASK_RE.search(text):
        reject("RC_MASKED_OR_TRUE")
    if re.search(r";\s*true\s*(?:$|#)", text, re.M):
        reject("RC_MASKED_OR_TRUE")

    lines = _logical_lines(text)
    invocations = []       # (linha_idx, tokens, args, linha_crua)
    sha_lines, grep_lines, echo_lines, exit0_lines = [], [], [], []
    set_e_line = None
    for idx, line in enumerate(lines):
        for op, tokens, _seg in _segments(line):
            ci = _cmd_index(tokens)
            if ci is None:
                continue
            cmd = tokens[ci].rsplit("/", 1)[-1]
            rest = tokens[ci + 1:]
            if cmd == "qemu-system-aarch64":
                invocations.append((idx, tokens, rest, line))
            elif cmd == "sha256sum" and ("-c" in rest or "--check" in rest):
                sha_lines.append(idx)
            elif cmd == "grep" and any(
                    t.startswith("-") and "q" in t for t in rest) and any(
                    ("OK" in t or "MARKER" in t or "SENTINEL" in t)
                    for t in rest) and any(".log" in t for t in rest):
                grep_lines.append(idx)
            elif cmd in ("echo", "printf") and _SUCCESS_RE.search(
                    " ".join(rest)):
                echo_lines.append((idx, op))
            elif cmd == "exit" and rest[:1] == ["0"]:
                exit0_lines.append(idx)
            elif cmd == "set" and any(
                    t.startswith("-") and "e" in t for t in rest):
                if set_e_line is None:
                    set_e_line = idx

    if not invocations:
        # qemu citado em echo/comentario nao e invocacao.
        reject("NO_QEMU_INVOCATION")
        return _verdict(reasons, None)

    first_qemu = invocations[0][0]
    if not any(i < first_qemu for i in sha_lines):
        reject("KERNEL_SHA256_NOT_CHECKED")
    if not grep_lines:
        reject("MARKER_GREP_MISSING")
    for idx, op in echo_lines:
        guarded = any(g < idx for g in grep_lines) and (
            (set_e_line is not None and set_e_line < idx) or op == "&&")
        same_line = any(g == idx for g in grep_lines) and op == "&&"
        if not (guarded or same_line):
            reject("UNCONDITIONAL_SUCCESS_ECHO")
    if echo_lines and re.search(r"if:\s*always\(\)", text):
        reject("ALWAYS_SUCCESS_STEP")
    for idx in exit0_lines:
        if idx > first_qemu and not any(g < idx for g in grep_lines):
            reject("EXIT0_SKIPS_MARKER_CHECK")

    max_timeout = None
    for _idx, tokens, raw_args, raw in invocations:
        args = _normalize_args(raw_args)
        timeout = _timeout_value(tokens)
        if timeout is None:
            reject("TIMEOUT_MISSING")
        elif timeout <= 0 or timeout > MAX_TIMEOUT_S:
            reject("TIMEOUT_OVER_60")
        else:
            max_timeout = max(max_timeout or 0, timeout)
        kernel = _flag_value(args, "-kernel")
        if kernel is None:
            reject("KERNEL_MISSING")
        elif _artifact_bad(kernel):
            reject("KERNEL_NOT_REAL_ARTIFACT")
        initrd = _flag_value(args, "-initrd")
        if initrd is None:
            reject("INITRD_MISSING")
        elif _artifact_bad(initrd):
            reject("INITRD_NOT_REAL_ARTIFACT")
        machine = _flag_value(args, "-machine") or ""
        if not machine.startswith("virt"):
            reject("MACHINE_NOT_VIRT")
        if "accel=kvm" in machine:
            reject("ACCEL_KVM_FORBIDDEN")
        append = _flag_value(args, "-append") or ""
        if "console=ttyAMA0" not in append:
            reject("CONSOLE_APPEND_MISSING")
        if not (("-net" in args and _flag_value(args, "-net") == "none")
                or ("-nic" in args and _flag_value(args, "-nic") == "none")):
            reject("NETWORK_NOT_NONE")
        serial = _flag_value(args, "-serial") or ""
        if not (serial.startswith("file:") or re.search(r">\s*\S+\.log\b", raw)
                or re.search(r"\btee\b[^|]*\.log\b", raw)):
            reject("SERIAL_NOT_CAPTURED")
        for flag in FORBIDDEN_FLAGS:
            if flag in args:
                reject("DTB_RODIN_FORBIDDEN" if flag == "-dtb" and any(
                    "rodin" in a or "mt6899" in a for a in args)
                    else "FORBIDDEN_QEMU_FLAG")
    return _verdict(reasons, max_timeout)


def _verdict(reasons, max_timeout):
    ok = not reasons
    return {
        "ok": ok,
        "verdict": "PASS_WORKFLOW_HONEST" if ok else "REJECTED_FALSE_SMOKE",
        "reasons": reasons,
        "max_timeout_s": max_timeout,
        "nao_flashable": True,
        "flashable": False,
        "authorizes": False,
        "hw_proof_percent": 0,
        "probe_mt6899_proven": False,
        "dt_rodin_credited": False,
        "dtb_source": "virt-generated",
    }
