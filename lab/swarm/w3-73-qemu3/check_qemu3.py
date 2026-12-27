#!/usr/bin/env python3
"""Checker w3-73-qemu3: bundle de evidencia QEMU virt 7.3, fail-closed.

NAO-FLASHABLE. HW=0%. probe_mt6899_proven=false em todo veredito.
Consolida, num so gate offline: (1) manifesto fechado com hashes,
(2) argv QEMU fechado (virt, sem disco/rede/flash, teto 60s),
(3) gate de DT (rodin na virt = REJECTED antes de qualquer run;
DT virt adaptado com nos mt6899 = teto DIAGNOSTIC_ONLY, nunca PASS),
(4) log de boot com marcos em ordem e sentinela unica.
Qualquer ausencia/ambiguidade = FAIL (exit 2). DIAGNOSTIC_ONLY sai 3
p/ CI nunca confundir com PASS (exit 0, so PASS_QEMU_ONLY).
Nao executa QEMU, nao flasheia, nao toca UFS/GPT, sem rede/push.
Stdlib apenas. Machine virt usa o DTB gerado pela virt, nunca o
mt6899-rodin.dtb: GICv3 rodin @0x0c400000 + mt6577-uart @0x11001000
nao existem na virt (GICv2 @0x08000000, PL011 @0x09000000), entao
falha de irqchip (gic_of_init/sem interrupt controller) e/ou log
vazio sao o resultado esperado -- e smoke virt nunca credita celula
DT rodin (dt_rodin_credited=false em todo veredito).
"""
from __future__ import annotations
import argparse, hashlib, json, re, sys
from pathlib import Path

MARKER = "NAO-FLASHABLE"
LANE = "w3-73-qemu3"
SENTINEL = "W3-73-QEMU3-OK"
MAX_TIMEOUT_S, MIN_TIMEOUT_S, DEFAULT_TIMEOUT_S = 60, 1, 45
MAX_LOG_BYTES = 8 * 1024 * 1024
MAX_ARTIFACT_BYTES = 256 * 1024 * 1024
VIRT = {"pl011": 0x09000000, "gic": 0x08000000, "mem_base": 0x40000000}
ALLOWED_CPUS = {"cortex-a72", "cortex-a53", "cortex-a57", "max", "host"}
DT_MODES = {"none", "virt_dts", "diagnostic_dts"}
MILESTONES = ("Linux version 7.3", "Kernel command line:",
              "Run /init as init process", SENTINEL)
FORBIDDEN_LOG = (r"Kernel panic", r"Oops(?:\s|:|-)", r"\bBUG:",
                 r"Call trace:", r"Unable to mount root fs",
                 r"No working init found", r"Internal error:",
                 r"rcu:.*stall", r"hung_task|blocked for more than",
                 r"watchdog.*(?:bite|timeout|reset)")
FORBIDDEN_TOKENS = ("fastboot", "flash", "vbmeta", "vendor_boot",
                    "boot.img", "super.img", "preloader", "lk.bin",
                    "sp_flash", "mtkclient", "brom", "/dev/block",
                    "/dev/sd", "/dev/mmcblk", "/dev/nvme", "/dev/ufs",
                    "dd if=", "mkfs", "sgdisk", "parted")
FLASHABLE_BASENAMES = {"boot.img", "vendor_boot.img", "vbmeta.img",
                       "super.img", "dtbo.img", "init_boot.img",
                       "recovery.img", "preloader.bin"}
RODIN_MARKERS = ("xiaomi,rodin", "mediatek,mt6899", "mediatek,mt6577-uart")
# Log evidenciando DT rodin na virt ou falha de GIC: sentinela junto
# disso e log inconsistente, nunca PASS nem credito de celula DT.
LOG_DT_RODIN = (r"xiaomi,rodin", r"mediatek,mt6899",
                r"mediatek,mt6577-uart",
                r"Machine model:[^\n]*\brodin\b",
                r"Machine model:[^\n]*MT6899")
LOG_GIC_FAIL = (r"gic_of_init[^\n]*(?:fail|error|unable|not found)",
                r"No interrupt controller found",
                r"irqchip[^\n]*(?:fail|error|unable)")
CMDLINE_OK = re.compile(
    r"^(console=ttyAMA0|earlycon=pl011,0x0?9000000|loglevel=\d+|"
    r"rdinit=/init|panic=-?\d+|init=/init)$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
MANIFEST_KEYS = {"marker", "flashable", "authorizes_flash", "lane",
                 "probe_mt6899_proven", "hw_proof_percent", "timeout_s",
                 "machine", "cpu", "memory_mib", "smp", "cmdline",
                 "kernel", "kernel_sha256", "initrd", "initrd_sha256",
                 "dt_mode", "dt_path", "dt_sha256", "extra_qemu_args"}


class CheckFail(Exception):
    """Reprovacao fail-closed com motivo legivel."""


def _fail(msg):
    raise CheckFail(msg)


def _scan(label, text):
    low = text.lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            _fail(f"{label} contem token proibido {tok!r} ({MARKER})")


def validate_timeout(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"timeout_s nao numerico: {value!r}")
    t = float(value)
    if not (MIN_TIMEOUT_S <= t <= MAX_TIMEOUT_S):
        _fail(f"timeout_s={t} fora de [{MIN_TIMEOUT_S},{MAX_TIMEOUT_S}]s")
    return t


def validate_artifact(label, raw, sha256, *, required=True):
    if raw is None or raw == "":
        if required:
            _fail(f"{label}: caminho ausente")
        if sha256 is not None:
            _fail(f"{label}_sha256 sem {label} (ambiguo, fail-closed)")
        return None
    if not isinstance(raw, str):
        _fail(f"{label}: caminho nao-string {raw!r}")
    _scan(label, raw)
    p = Path(raw)
    if p.name.lower() in FLASHABLE_BASENAMES:
        _fail(f"{label}: {p.name} e artefato flashavel ({MARKER})")
    if str(p).startswith("/dev/"):
        _fail(f"{label}: device node proibido {p} ({MARKER})")
    if p.is_symlink() or not p.is_file():
        _fail(f"{label}: nao e arquivo regular (ou e symlink): {p}")
    size = p.stat().st_size
    if size == 0 or size > MAX_ARTIFACT_BYTES:
        _fail(f"{label}: tamanho {size} fora de (0,{MAX_ARTIFACT_BYTES}] {p}")
    if not isinstance(sha256, str) or not SHA256_RE.match(sha256):
        _fail(f"{label}_sha256 obrigatorio e [0-9a-f]{{64}}: {sha256!r}")
    digest = hashlib.sha256(p.read_bytes()).hexdigest()
    if digest != sha256:
        _fail(f"{label}_sha256 diverge: manifesto={sha256} real={digest}")
    return p


def _ints(text):
    return [int(x, 0) for x in re.findall(r"0x[0-9a-fA-F]+|\d+", text)]


def parse_dts(text):
    """Fatos do gate extraidos de DTS texto. Binario nao entra aqui."""
    if "\x00" in text or "/dts-v1/" not in text:
        _fail("DT nao e DTS texto /dts-v1/ (DTB binario = nao verificado)")
    compats = [c.strip(' "') for g in
               re.findall(r'compatible\s*=\s*([^;]+);', text)
               for c in g.split(',"') if c.strip(' "')]
    def reg_of(needle):
        m = re.search(re.escape(needle) + r'[^}]*?reg\s*=\s*<([^>]+)>',
                      text, re.S)
        return _ints(m.group(1)) if m else []
    mem = re.search(r'memory@[0-9a-fA-F]+\s*\{[^}]*?reg\s*=\s*<([^>]+)>',
                    text, re.S)
    cells = _ints(mem.group(1)) if mem else []
    stdout = re.search(r'stdout-path\s*=\s*"([^"]+)"', text)
    return {"compats": compats,
            "stdout_path": stdout.group(1) if stdout else None,
            "pl011_reg": reg_of("arm,pl011"),
            "gic_compats": [c for c in compats if "gic" in c],
            "gic_reg": reg_of("gic-v3") or reg_of("cortex-a15-gic")
                       or reg_of("arm,gic"),
            "cpu_count": len(re.findall(r"\bcpu@[0-9a-fA-F]+\s*\{", text)),
            "mem": (cells[1], cells[3]) if len(cells) >= 4 else None,
            "rodin": any(m in text for m in RODIN_MARKERS)}


def check_dt(info, *, smp, memory_mib):
    """Achados DT x virt. Lista vazia = DT compativel com a virt."""
    out = []
    pl011_ok = len(info["pl011_reg"]) >= 2 and info["pl011_reg"][1] == VIRT["pl011"]
    if not pl011_ok or (info["stdout_path"]
                        and "serial" not in info["stdout_path"]):
        out.append(f"CONSOLE_MISMATCH sem PL011 @0x09000000/ttyAMA0 "
                   f"stdout-path={info['stdout_path']!r}")
    if "mediatek,mt6577-uart" in info["compats"]:
        out.append("CONSOLE_MISMATCH stdout mt6577-uart nao emulado na virt")
    gic_ok = (any("cortex-a15-gic" in c or c == "arm,gic-v2"
                  for c in info["gic_compats"])
              and len(info["gic_reg"]) >= 2
              and info["gic_reg"][1] == VIRT["gic"])
    if not gic_ok:
        out.append(f"GIC_MISMATCH DT={info['gic_compats']} reg={info['gic_reg']} "
                   f"virt=GICv2 @0x08000000")
    if info["cpu_count"] != smp:
        out.append(f"CPU_MISMATCH DT={info['cpu_count']} CPUs smp={smp}")
    if info["mem"] != (VIRT["mem_base"], memory_mib * 1024 * 1024):
        out.append(f"MEM_MISMATCH DT={info['mem']} "
                   f"virt=0x40000000+{memory_mib}MiB")
    return out


def validate_manifest(data):
    if not isinstance(data, dict):
        _fail("manifesto nao e objeto JSON")
    unknown = set(data) - MANIFEST_KEYS
    if unknown:
        _fail(f"chaves desconhecidas (fail-closed): {sorted(unknown)}")
    if data.get("marker") != MARKER:
        _fail(f"marker deve ser {MARKER!r}, veio {data.get('marker')!r}")
    for key in ("flashable", "authorizes_flash", "probe_mt6899_proven"):
        if data.get(key) is not False:
            _fail(f"{key} deve ser false explicito, veio {data.get(key)!r}")
    if data.get("hw_proof_percent") != 0 or isinstance(
            data.get("hw_proof_percent"), bool):
        _fail(f"hw_proof_percent deve ser 0, veio {data.get('hw_proof_percent')!r}")
    if data.get("lane") != LANE:
        _fail(f"lane deve ser {LANE!r}, veio {data.get('lane')!r}")
    timeout = validate_timeout(data.get("timeout_s", DEFAULT_TIMEOUT_S))
    if data.get("machine", "virt") != "virt":
        _fail(f"machine deve ser 'virt', veio {data.get('machine')!r}")
    cpu = data.get("cpu", "cortex-a72")
    if cpu not in ALLOWED_CPUS:
        _fail(f"cpu nao permitida {cpu!r}; {sorted(ALLOWED_CPUS)}")
    mem, smp = data.get("memory_mib", 512), data.get("smp", 2)
    if isinstance(mem, bool) or not isinstance(mem, int) or not 256 <= mem <= 4096:
        _fail(f"memory_mib fora de [256,4096]: {mem!r}")
    if isinstance(smp, bool) or not isinstance(smp, int) or not 1 <= smp <= 8:
        _fail(f"smp fora de [1,8]: {smp!r}")
    cmdline = data.get("cmdline", "console=ttyAMA0 rdinit=/init panic=-1")
    if not isinstance(cmdline, str) or not cmdline.strip() or "\n" in cmdline:
        _fail(f"cmdline invalida: {cmdline!r}")
    _scan("cmdline", cmdline)
    for tok in cmdline.split():
        if not CMDLINE_OK.match(tok):
            _fail(f"cmdline fora da allowlist: {tok!r}")
    if "console=ttyAMA0" not in cmdline.split():
        _fail("cmdline sem console=ttyAMA0 (sem prova capturavel)")
    if data.get("extra_qemu_args"):
        _fail(f"extra_qemu_args proibido (argv fechado): {data['extra_qemu_args']!r}")
    kernel = validate_artifact("kernel", data.get("kernel"),
                               data.get("kernel_sha256"))
    initrd = validate_artifact("initrd", data.get("initrd"),
                               data.get("initrd_sha256"))
    dt_mode = data.get("dt_mode", "none")
    if dt_mode not in DT_MODES:
        _fail(f"dt_mode invalido {dt_mode!r}; {sorted(DT_MODES)}")
    dt = validate_artifact("dt", data.get("dt_path"), data.get("dt_sha256"),
                           required=(dt_mode != "none"))
    if dt_mode == "none" and dt is not None:
        _fail("dt_mode=none com dt_path presente (ambiguo, fail-closed)")
    diagnostic = False
    if dt is not None:
        if dt.suffix.lower() != ".dts":
            _fail("dt_path deve ser .dts texto; DTB binario nao e verificavel")
        try:
            info = parse_dts(dt.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as e:
            _fail(f"DT ilegivel/nao-UTF8: {e}")
        findings = check_dt(info, smp=smp, memory_mib=mem)
        if dt_mode == "virt_dts":
            if findings:
                _fail("REJECTED DT x virt: " + "; ".join(findings))
            if info["rodin"]:
                _fail("FALSE_PASS_RISK: DT virt com nos mt6899/rodin em "
                      "modo virt_dts; use diagnostic_dts (teto DIAGNOSTIC_ONLY)")
        else:  # diagnostic_dts
            if findings:
                _fail("REJECTED DT x virt (nem diagnostico roda): "
                      + "; ".join(findings))
            if not info["rodin"]:
                _fail("diagnostic_dts sem nos mt6899/rodin: modo ambiguo")
            diagnostic = True
    return {"marker": MARKER, "flashable": False, "lane": LANE,
            "probe_mt6899_proven": False, "hw_proof_percent": 0,
            "timeout_s": timeout, "machine": "virt", "cpu": cpu,
            "memory_mib": mem, "smp": smp, "cmdline": cmdline,
            "kernel": str(kernel), "initrd": str(initrd),
            "dt_mode": dt_mode, "dt_path": str(dt) if dt else None,
            "diagnostic_only": diagnostic}


def load_manifest(path):
    if path.is_symlink() or not path.is_file():
        _fail(f"manifesto ausente/nao-regular: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        _fail(f"manifesto ilegivel/JSON invalido: {e}")
    return validate_manifest(data)


def build_qemu_argv(m, qemu_bin="qemu-system-aarch64"):
    """Argv fechado: virt, sem -dtb/-drive/-netdev/-pflash/-device."""
    if Path(qemu_bin).name != "qemu-system-aarch64":
        _fail(f"binario QEMU inesperado: {qemu_bin!r}")
    argv = [qemu_bin, "-machine", "virt,accel=tcg", "-cpu", m["cpu"],
            "-m", str(m["memory_mib"]), "-smp", str(m["smp"]),
            "-nographic", "-no-reboot", "-kernel", m["kernel"],
            "-initrd", m["initrd"], "-append", m["cmdline"],
            "-net", "none", "-serial", "stdio", "-monitor", "none"]
    for a in argv:
        _scan("argv", a)
    for banned in ("-drive", "-hda", "-hdb", "-sd", "-pflash", "-bios",
                   "-device", "-netdev", "-blockdev", "-dtb"):
        if banned in argv:
            _fail(f"opcao QEMU proibida no argv: {banned} ({MARKER})")
    return argv


def check_log_text(text, *, elapsed_s=None, timeout_s=DEFAULT_TIMEOUT_S,
                   diagnostic_only=False):
    validate_timeout(timeout_s)
    if elapsed_s is not None:
        if isinstance(elapsed_s, bool) or not isinstance(elapsed_s, (int, float)):
            _fail(f"elapsed nao numerico: {elapsed_s!r}")
        if elapsed_s < 0 or elapsed_s > MAX_TIMEOUT_S or elapsed_s > timeout_s:
            _fail(f"elapsed={elapsed_s}s viola teto timeout={timeout_s}s max=60s")
    if not isinstance(text, str) or not text.strip():
        _fail("INCONCLUSIVE_ZERO_BYTES: log vazio nunca e PASS nem prova de DT")
    if "\x00" in text:
        _fail("log contem NUL (binario/truncado)")
    if len(text.encode("utf-8", "ignore")) > MAX_LOG_BYTES:
        _fail(f"log > {MAX_LOG_BYTES} bytes")
    head = "\n".join(text.splitlines()[:5])
    if MARKER not in head or f"lane={LANE}" not in head:
        _fail(f"log sem cabecalho '{MARKER} lane={LANE}' nas 5 primeiras linhas")
    for pat in LOG_GIC_FAIL:
        hit = re.search(pat, text, re.IGNORECASE)
        if hit:
            _fail(f"GIC_OF_INIT_FALHA_DT_RODIN_NA_VIRT: {hit.group(0)!r} "
                  f"(esperado com mt6899-rodin.dtb na virt; smoke virt "
                  f"nao credita celula DT rodin)")
    for pat in LOG_DT_RODIN:
        hit = re.search(pat, text, re.IGNORECASE)
        # diagnostic_dts (virt-shaped + nos mt6899) ja tem teto
        # DIAGNOSTIC_ONLY; model rodin = DT rodin inteiro, nem isso.
        if hit and (not diagnostic_only or "Machine model" in pat):
            _fail(f"DT_RODIN_NAO_CREDITADO: log evidencia DT rodin na "
                  f"virt ({hit.group(0)!r}); smoke virt usa DTB da virt "
                  f"e nao credita celula DT rodin")
    for pat in FORBIDDEN_LOG:
        hit = re.search(pat, text, re.IGNORECASE)
        if hit:
            _fail(f"log contem padrao proibido /{pat}/: {hit.group(0)!r}")
    pos, found = -1, []
    for milestone in MILESTONES:
        idx = text.find(milestone, pos + 1)
        if idx < 0:
            _fail(f"marco obrigatorio ausente/fora de ordem: {milestone!r}")
        pos, found = idx, found + [milestone]
    if text.count(SENTINEL) != 1:
        _fail(f"sentinela {SENTINEL} deve aparecer exatamente 1x")
    verdict = "DIAGNOSTIC_ONLY" if diagnostic_only else "PASS_QEMU_ONLY"
    return {"verdict": verdict, "marker": MARKER, "lane": LANE,
            "flashable": False, "authorizes_flash": False,
            "probe_mt6899_proven": False, "hw_proof_percent": 0,
            "dt_rodin_credited": False,
            "dtb_source": "diagnostic-dts" if diagnostic_only
                          else "virt-generated",
            "milestones": found, "elapsed_s": elapsed_s,
            "timeout_s": timeout_s}


def check_bundle(manifest_path, log_path, *, elapsed_s=None):
    m = load_manifest(Path(manifest_path))
    log_path = Path(log_path)
    if log_path.is_symlink() or not log_path.is_file():
        _fail(f"log ausente/nao-regular: {log_path}")
    if log_path.stat().st_size > MAX_LOG_BYTES:
        _fail(f"log > {MAX_LOG_BYTES} bytes: {log_path}")
    try:
        text = log_path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        _fail(f"log ilegivel/nao-UTF8: {e}")
    result = check_log_text(text, elapsed_s=elapsed_s,
                            timeout_s=m["timeout_s"],
                            diagnostic_only=m["diagnostic_only"])
    result["dt_mode"] = m["dt_mode"]
    result["argv"] = build_qemu_argv(m)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description=f"{LANE} {MARKER} teto 60s")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "argv"):
        p = sub.add_parser(name)
        p.add_argument("--manifest", required=True, type=Path)
        if name == "check":
            p.add_argument("--log", required=True, type=Path)
            p.add_argument("--elapsed", type=float, default=None)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "argv":
            m = load_manifest(args.manifest)
            print(json.dumps({"marker": MARKER, "lane": LANE,
                              "timeout_s": m["timeout_s"],
                              "diagnostic_only": m["diagnostic_only"],
                              "probe_mt6899_proven": False,
                              "argv": build_qemu_argv(m)}, indent=2))
            return 3 if m["diagnostic_only"] else 0
        r = check_bundle(args.manifest, args.log, elapsed_s=args.elapsed)
        print(json.dumps(r, indent=2))
        return 3 if r["verdict"] == "DIAGNOSTIC_ONLY" else 0
    except CheckFail as e:
        print(f"FAIL {MARKER}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
