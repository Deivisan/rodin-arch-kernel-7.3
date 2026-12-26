#!/usr/bin/env python3
"""Checker QEMU fail-closed p/ kernel 7.3 rodin (smoke em virt, NAO-FLASHABLE).

NAO-FLASHABLE: este lane nunca grava, flasheia, reboota nem toca em
UFS/GPT/particao. So valida (a) manifesto, (b) argv QEMU montado por nos e
(c) log de boot capturado, com teto duro de 60s. Qualquer duvida = FAIL.

Uso:
  check_qemu.py check --manifest manifest.json --log boot.log [--elapsed 12.3]
  check_qemu.py argv  --manifest manifest.json     # imprime argv JSON, nao executa
  check_qemu.py run   --manifest manifest.json --log boot.log
                      # executa QEMU com timeout <=60s e depois checa o log

Exit: 0 = PASS, 2 = FAIL (fail-closed), nunca 0 por omissao.
Stdlib apenas. Sem rede, sem push, sem flash.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path

MARKER = "NAO-FLASHABLE"
MAX_TIMEOUT_S = 60
MIN_TIMEOUT_S = 1
DEFAULT_TIMEOUT_S = 45
MAX_LOG_BYTES = 8 * 1024 * 1024
MAX_KERNEL_BYTES = 256 * 1024 * 1024

# Marcos obrigatorios, nesta ordem, num boot virt+initramfs sadio.
REQUIRED_MILESTONES = (
    "Linux version 7.3",
    "Kernel command line:",
    "Run /init as init process",
    "W1-73-QEMU-OK",
)
# Qualquer ocorrencia reprova, mesmo com todos os marcos presentes.
FORBIDDEN_PATTERNS = (
    r"Kernel panic",
    r"Oops(?:\s|:|-)",
    r"\bBUG:",
    r"Call trace:",
    r"Unable to mount root fs",
    r"No working init found",
    r"watchdog.*(?:bite|timeout|reset)",
    r"Internal error:",
    r"rcu:.*stall",
    r"hung_task|blocked for more than",
)
# Tokens que jamais podem aparecer em argv/manifesto/cmdline deste lane.
FORBIDDEN_TOKENS = (
    "fastboot", "flash", "vbmeta", "vendor_boot", "boot.img", "super.img",
    "preloader", "lk.bin", "sp_flash", "mtkclient", "brom",
    "/dev/block", "/dev/sd", "/dev/mmcblk", "/dev/nvme", "/dev/ufs",
    "dd if=", "mkfs", "sgdisk", "parted",
)
# Nomes de artefato flashavel: rejeitados mesmo como arquivo comum.
FLASHABLE_BASENAMES = {
    "boot.img", "vendor_boot.img", "vbmeta.img", "super.img",
    "dtbo.img", "init_boot.img", "recovery.img", "preloader.bin",
}
ALLOWED_MACHINE = "virt"
ALLOWED_CPUS = {"cortex-a72", "cortex-a53", "max", "host"}
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


class CheckFail(Exception):
    """Reprovacao fail-closed com motivo legivel."""


def _fail(msg: str) -> None:
    raise CheckFail(msg)


def validate_timeout(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        _fail(f"timeout_s nao numerico: {value!r}")
    t = float(value)
    if not (MIN_TIMEOUT_S <= t <= MAX_TIMEOUT_S):
        _fail(f"timeout_s={t} fora de [{MIN_TIMEOUT_S},{MAX_TIMEOUT_S}]s (teto QEMU<=60s)")
    return t


def _scan_forbidden(label: str, text: str) -> None:
    low = text.lower()
    for tok in FORBIDDEN_TOKENS:
        if tok in low:
            _fail(f"{label} contem token proibido {tok!r} ({MARKER})")


def validate_artifact(label: str, raw: object, *, required: bool,
                      sha256: object = None) -> Path | None:
    if raw is None or raw == "":
        if required:
            _fail(f"{label}: caminho ausente no manifesto")
        return None
    if not isinstance(raw, str):
        _fail(f"{label}: caminho nao-string {raw!r}")
    _scan_forbidden(label, raw)
    p = Path(raw)
    if p.name.lower() in FLASHABLE_BASENAMES:
        _fail(f"{label}: {p.name} e artefato flashavel ({MARKER})")
    if str(p).startswith("/dev/"):
        _fail(f"{label}: device node proibido {p} ({MARKER})")
    # Sem symlink p/ fora / device: resolve e exige arquivo regular.
    if not p.is_file() or p.is_symlink():
        _fail(f"{label}: nao e arquivo regular (ou e symlink): {p}")
    size = p.stat().st_size
    if size == 0:
        _fail(f"{label}: arquivo vazio {p}")
    if size > MAX_KERNEL_BYTES:
        _fail(f"{label}: {size} bytes > teto {MAX_KERNEL_BYTES} {p}")
    if sha256 is not None:
        if not isinstance(sha256, str) or not SHA256_RE.match(sha256):
            _fail(f"{label}_sha256 malformado: {sha256!r}")
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        if digest != sha256:
            _fail(f"{label}_sha256 diverge: manifesto={sha256} real={digest}")
    return p


def load_manifest(path: Path) -> dict:
    if not path.is_file() or path.is_symlink():
        _fail(f"manifesto ausente/nao-regular: {path}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        _fail(f"manifesto ilegivel/JSON invalido: {e}")
    if not isinstance(data, dict):
        _fail("manifesto nao e objeto JSON")
    return validate_manifest(data)


def validate_manifest(data: dict) -> dict:
    """Valida e devolve manifesto normalizado. Fail-closed em tudo."""
    if data.get("marker") != MARKER:
        _fail(f"marker deve ser {MARKER!r}, veio {data.get('marker')!r}")
    if data.get("flashable") is not False:
        _fail(f"flashable deve ser false explicito, veio {data.get('flashable')!r}")
    if data.get("lane") != "w1-73-qemu":
        _fail(f"lane deve ser 'w1-73-qemu', veio {data.get('lane')!r}")
    timeout = validate_timeout(data.get("timeout_s", DEFAULT_TIMEOUT_S))
    machine = data.get("machine", ALLOWED_MACHINE)
    if machine != ALLOWED_MACHINE:
        _fail(f"machine deve ser {ALLOWED_MACHINE!r} (nunca maquina do rodin), veio {machine!r}")
    cpu = data.get("cpu", "cortex-a72")
    if cpu not in ALLOWED_CPUS:
        _fail(f"cpu nao permitida {cpu!r}; permitidas {sorted(ALLOWED_CPUS)}")
    mem = data.get("memory_mib", 1024)
    if isinstance(mem, bool) or not isinstance(mem, int) or not (256 <= mem <= 4096):
        _fail(f"memory_mib fora de [256,4096]: {mem!r}")
    smp = data.get("smp", 2)
    if isinstance(smp, bool) or not isinstance(smp, int) or not (1 <= smp <= 8):
        _fail(f"smp fora de [1,8]: {smp!r}")
    cmdline = data.get("cmdline", "console=ttyAMA0 earlycon panic=-1")
    if not isinstance(cmdline, str) or not cmdline.strip() or "\n" in cmdline:
        _fail(f"cmdline invalida: {cmdline!r}")
    _scan_forbidden("cmdline", cmdline)
    if "console=ttyAMA0" not in cmdline:
        _fail("cmdline sem console=ttyAMA0: log nao seria capturavel (fail-closed)")
    kernel = validate_artifact("kernel", data.get("kernel"), required=True,
                               sha256=data.get("kernel_sha256"))
    if data.get("kernel_sha256") is None:
        _fail("kernel_sha256 obrigatorio (identidade do artefato, fail-closed)")
    initrd = validate_artifact("initrd", data.get("initrd"), required=True,
                               sha256=data.get("initrd_sha256"))
    dtb = validate_artifact("dtb", data.get("dtb"), required=False,
                            sha256=data.get("dtb_sha256"))
    extra = data.get("extra_qemu_args", [])
    if extra:
        _fail(f"extra_qemu_args proibido neste lane (argv e fechado): {extra!r}")
    unknown = set(data) - {
        "marker", "flashable", "lane", "timeout_s", "machine", "cpu",
        "memory_mib", "smp", "cmdline", "kernel", "kernel_sha256",
        "initrd", "initrd_sha256", "dtb", "dtb_sha256", "extra_qemu_args",
    }
    if unknown:
        _fail(f"chaves desconhecidas no manifesto (fail-closed): {sorted(unknown)}")
    return {
        "marker": MARKER, "flashable": False, "lane": "w1-73-qemu",
        "timeout_s": timeout, "machine": machine, "cpu": cpu,
        "memory_mib": mem, "smp": smp, "cmdline": cmdline,
        "kernel": str(kernel), "initrd": str(initrd),
        "dtb": str(dtb) if dtb else None,
    }


def build_qemu_argv(m: dict, qemu_bin: str = "qemu-system-aarch64") -> list[str]:
    """Argv fechado: virt+nographic+kernel/initrd, sem drive/rede/flash."""
    if Path(qemu_bin).name != "qemu-system-aarch64":
        _fail(f"binario QEMU inesperado: {qemu_bin!r}")
    argv = [
        qemu_bin,
        "-machine", m["machine"],
        "-cpu", m["cpu"],
        "-m", str(m["memory_mib"]),
        "-smp", str(m["smp"]),
        "-nographic", "-no-reboot",
        "-kernel", m["kernel"],
        "-initrd", m["initrd"],
        "-append", m["cmdline"],
        "-net", "none",
        "-serial", "stdio",
        "-monitor", "none",
    ]
    if m.get("dtb"):
        argv += ["-dtb", m["dtb"]]
    for a in argv:
        _scan_forbidden("argv", a)
    # Defesa em profundidade: nenhuma opcao de disco/block neste lane.
    for banned in ("-drive", "-hda", "-hdb", "-sd", "-pflash", "-bios", "-device"):
        if banned in argv:
            _fail(f"opcao QEMU proibida no argv: {banned} ({MARKER})")
    return argv


def check_log_text(text: str, *, elapsed_s: float | None = None,
                   timeout_s: float = DEFAULT_TIMEOUT_S) -> dict:
    """Valida log de boot. Vazio/truncado/binario/fora de ordem = FAIL."""
    validate_timeout(timeout_s)
    if elapsed_s is not None:
        if isinstance(elapsed_s, bool) or not isinstance(elapsed_s, (int, float)):
            _fail(f"elapsed nao numerico: {elapsed_s!r}")
        if elapsed_s < 0 or elapsed_s > MAX_TIMEOUT_S or elapsed_s > timeout_s:
            _fail(f"elapsed={elapsed_s}s viola teto (timeout={timeout_s}s, max {MAX_TIMEOUT_S}s)")
    if not isinstance(text, str) or not text.strip():
        _fail("log vazio/ausente (fail-closed)")
    if "\x00" in text:
        _fail("log contem NUL (binario/truncado, fail-closed)")
    if len(text.encode("utf-8", "ignore")) > MAX_LOG_BYTES:
        _fail(f"log > {MAX_LOG_BYTES} bytes (fail-closed)")
    if MARKER not in "\n".join(text.splitlines()[:5]):
        _fail(f"log sem cabecalho {MARKER} nas 5 primeiras linhas (fail-closed)")
    for pat in FORBIDDEN_PATTERNS:
        hit = re.search(pat, text, re.IGNORECASE)
        if hit:
            _fail(f"log contem padrao proibido /{pat}/: {hit.group(0)!r}")
    pos = -1
    found = []
    for milestone in REQUIRED_MILESTONES:
        idx = text.find(milestone, pos + 1)
        if idx < 0:
            _fail(f"marco obrigatorio ausente/fora de ordem: {milestone!r}")
        pos, found = idx, found + [milestone]
    if text.count("W1-73-QEMU-OK") != 1:
        _fail("sentinela W1-73-QEMU-OK deve aparecer exatamente 1x")
    return {"milestones": found, "elapsed_s": elapsed_s,
            "timeout_s": timeout_s, "marker": MARKER, "verdict": "PASS"}


def check_log_file(path: Path, **kw) -> dict:
    if not path.is_file() or path.is_symlink():
        _fail(f"log ausente/nao-regular: {path}")
    if path.stat().st_size > MAX_LOG_BYTES:
        _fail(f"log > {MAX_LOG_BYTES} bytes: {path}")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as e:
        _fail(f"log ilegivel/nao-UTF8: {e}")
    return check_log_text(text, **kw)


def run_qemu(m: dict, log_path: Path, qemu_bin: str = "qemu-system-aarch64") -> dict:
    """Executa com teto duro <=60s; timeout/erro/binario ausente = FAIL."""
    argv = build_qemu_argv(m, qemu_bin)
    header = f"{MARKER} lane=w1-73-qemu timeout_s={m['timeout_s']} argv0={argv[0]}\n"
    start = time.monotonic()
    try:
        proc = subprocess.run(argv, capture_output=True, text=True,
                              timeout=m["timeout_s"], check=False)
        out, rc = (proc.stdout or "") + (proc.stderr or ""), proc.returncode
    except FileNotFoundError:
        _fail(f"{qemu_bin} nao encontrado no PATH (fail-closed, sem PASS presumido)")
    except subprocess.TimeoutExpired as e:
        partial = (e.stdout or b"")
        partial = partial.decode("utf-8", "replace") if isinstance(partial, bytes) else partial
        log_path.write_text(header + partial, encoding="utf-8")
        _fail(f"QEMU estourou timeout de {m['timeout_s']}s (teto {MAX_TIMEOUT_S}s); log parcial em {log_path}")
    elapsed = time.monotonic() - start
    log_path.write_text(header + out, encoding="utf-8")
    if rc != 0:
        _fail(f"QEMU saiu rc={rc} (fail-closed); log em {log_path}")
    return check_log_file(log_path, elapsed_s=elapsed, timeout_s=m["timeout_s"])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=f"QEMU checker {MARKER}, teto {MAX_TIMEOUT_S}s")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "argv", "run"):
        p = sub.add_parser(name)
        p.add_argument("--manifest", required=True, type=Path)
        if name in ("check", "run"):
            p.add_argument("--log", required=True, type=Path)
        if name == "check":
            p.add_argument("--elapsed", type=float, default=None)
        if name == "run":
            p.add_argument("--qemu-bin", default="qemu-system-aarch64")
    args = ap.parse_args(argv)
    try:
        m = load_manifest(args.manifest)
        if args.cmd == "argv":
            print(json.dumps({"marker": MARKER, "timeout_s": m["timeout_s"],
                              "argv": build_qemu_argv(m)}, indent=2))
        elif args.cmd == "check":
            r = check_log_file(args.log, elapsed_s=args.elapsed, timeout_s=m["timeout_s"])
            print(f"PASS {MARKER} milestones={len(r['milestones'])} timeout_s={m['timeout_s']}")
        else:
            r = run_qemu(m, args.log, args.qemu_bin)
            print(f"PASS {MARKER} elapsed_s={r['elapsed_s']:.2f} timeout_s={m['timeout_s']}")
        return 0
    except CheckFail as e:
        print(f"FAIL {MARKER}: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
