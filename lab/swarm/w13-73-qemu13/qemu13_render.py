"""Render deterministico + orcamento de complexidade do workflow minimo.

1 job, 3 steps (checkout sem credencial, apt do QEMU, smoke), 1 trigger,
1 permissao. Sem matrix/cache/artifact/env/inputs/secrets: cada knob a
mais e superficie onde um verde falso pode se esconder. O render so
existe a partir de spec validada (qemu13_spec) e e re-conferido aqui:
ordem sha -> qemu -> grep -> echo, 1 invocacao, nenhum mascara-rc.
"""
import hashlib

from qemu13_spec import Reject, SENTINEL

MAX_LINES, MAX_STEPS, MAX_JOBS = 40, 3, 1
RENDER_FORBIDDEN = ("|| true", "|| :", "set +e", "continue-on-error",
                    "if: always", "secrets.", "accel=kvm", "-dtb", "-drive",
                    "-pflash", "-bios", "-device", "-netdev", "fastboot",
                    "/dev/null", "exit 0")


def render(spec):
    lines = [
        "# Gerado por w13-73-qemu13 a partir de spec fechada. NAO-FLASHABLE HW=0.",
        "name: qemu13-smoke-7.3",
        '"on":',
        "  workflow_dispatch:",
        "permissions:",
        "  contents: read",
        "jobs:",
        "  qemu-smoke:",
        f"    runs-on: {spec['runner']}",
        f"    timeout-minutes: {spec['job_timeout_minutes']}",
        "    steps:",
        "      - uses: actions/checkout@v4",
        "        with:",
        "          persist-credentials: false",
        "      - name: install qemu tcg only",
        "        run: sudo apt-get update && sudo apt-get install -y"
        " --no-install-recommends qemu-system-arm",
        "      - name: qemu virt smoke NAO-FLASHABLE HW=0",
        "        shell: bash",
        "        run: |",
        "          set -euo pipefail",
        f"          sha256sum -c {spec['sha256_path']}",
        f"          timeout {spec['timeout_s']} qemu-system-aarch64"
        f" -machine virt,accel=tcg -cpu {spec['cpu']} -m {spec['memory_mib']}"
        f" -smp {spec['smp']} -nographic -no-reboot"
        f" -kernel {spec['kernel_path']} -initrd {spec['initrd_path']}"
        ' -append "console=ttyAMA0 rdinit=/init panic=-1"'
        " -net none -serial stdio -monitor none > serial.log 2>&1",
        f'          grep -q "{SENTINEL}" serial.log',
        '          echo "QEMU13_SMOKE_OK virt-only NAO-FLASHABLE HW=0'
        ' authorizes=false"',
    ]
    text = "\n".join(lines) + "\n"
    verify_rendered(text, spec)
    return text


def verify_rendered(text, spec):
    """Fail-closed sobre o proprio artefato gerado (defesa em profundidade)."""
    lines = text.splitlines()
    if len(lines) > MAX_LINES:
        raise Reject("COMPLEXITY_LINES", str(len(lines)))
    steps = sum(1 for ln in lines if ln.startswith("      - "))
    if steps != MAX_STEPS:
        raise Reject("COMPLEXITY_STEPS", str(steps))
    if text.count("runs-on:") != MAX_JOBS or text.count("workflow_dispatch:") != 1:
        raise Reject("COMPLEXITY_JOBS_OR_TRIGGER")
    if text.count("qemu-system-aarch64") != 1:
        raise Reject("QEMU_INVOCATION_COUNT")
    for tok in RENDER_FORBIDDEN:
        if tok in text:
            raise Reject("RENDER_FORBIDDEN_TOKEN", tok)
    for tok in ("sha256sum -c", "qemu-system-aarch64", "grep -q",
                "QEMU13_SMOKE_OK", "set -euo pipefail"):
        if tok not in text:
            raise Reject("MISSING_RENDER_TOKEN", tok)
    order = [text.index("sha256sum -c"), text.index("qemu-system-aarch64"),
             text.index("grep -q"), text.index("QEMU13_SMOKE_OK")]
    if order != sorted(order):
        raise Reject("ORDER_SHA_QEMU_GREP_ECHO")
    if f"timeout {spec['timeout_s']} qemu" not in text or spec["timeout_s"] > 60:
        raise Reject("TIMEOUT_NOT_ENCODED")
    if "contents: read" not in text or "write" in text:
        raise Reject("PERMISSIONS_IN_RENDER")
    return True


def render_sha256(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
