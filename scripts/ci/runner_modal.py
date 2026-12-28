#!/usr/bin/env python3
"""Runner GitHub Actions efêmero em sandbox Modal x64 (Arch, cross ARM64).

Sem credencial embutida: Modal via env/profile, GitHub via env em runtime.
Trava de orçamento local: recusa lançar se a estimativa estourar o teto.
Uso:  python runner_modal.py --preset 64 --dry-run
      GITHUB_TOKEN=... python runner_modal.py --preset 64
"""
import argparse, json, os, sys, urllib.request
from pathlib import Path

# Taxas sandbox Modal (não-preemptível), conferidas 2026-12-27 via web:
CORE_S = 0.00003942   # US$/core físico/s (1 core físico = 2 vCPU)
GIB_S = 0.00000667    # US$/GiB/s
# preset = vCPU alvo -> (cores físicos, GiB RAM)
PRESETS = {8: (4, 16), 16: (8, 32), 32: (16, 64), 64: (32, 128), 128: (64, 256)}
LEDGER = Path(__file__).with_name("orcamento-ledger.json")
RUNNER_VER = "2.339.1"  # actions/runner pinado 2026-12-27

def custo_hora(vcpu: int) -> float:
    cores, gib = PRESETS[vcpu]
    return cores * CORE_S * 3600 + gib * GIB_S * 3600

def estimativa(vcpu: int, minutos: float) -> float:
    return custo_hora(vcpu) * minutos / 60

def gasto_acumulado() -> float:
    if LEDGER.exists():
        return float(json.loads(LEDGER.read_text()).get("estimado_usd", 0))
    return 0.0

def registrar(valor: float) -> None:
    total = gasto_acumulado() + valor
    LEDGER.write_text(json.dumps({"estimado_usd": round(total, 4)}, indent=2))

def token_registro(repo: str) -> str:
    """Token de registro do runner (expira ~1h) via API do GitHub."""
    tok = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if not tok:
        sys.exit("defina GITHUB_TOKEN (fine-grained, Administration RW só neste repo)")
    req = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/actions/runners/registration-token",
        method="POST",
        headers={"Authorization": f"Bearer {tok}", "Accept": "application/vnd.github+json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["token"]

def imagem_arch(modal):
    """Arch Linux x64 + toolchain cross ARM64 + actions-runner oficial."""
    pkgs = ("base-devel git curl tar gzip icu openssl krb5 zlib python python-yaml python-jsonschema perl "
            "clang lld llvm aarch64-linux-gnu-gcc ccache dtc pahole bc flex "
            "bison libelf qemu-system-aarch64 zstd xz rsync sudo")
    url = (f"https://github.com/actions/runner/releases/download/"
           f"v{RUNNER_VER}/actions-runner-linux-x64-{RUNNER_VER}.tar.gz")
    return modal.Image.from_registry(
        "archlinux:latest",
        setup_dockerfile_commands=[
            "RUN pacman -Syu --noconfirm --needed " + pkgs +
            " && pacman -Scc --noconfirm",
            "RUN useradd -m -s /bin/bash runner"
            " && echo 'runner ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/runner",
            f"RUN curl -fsSL {url} -o /tmp/runner.tar.gz"
            " && tar xzf /tmp/runner.tar.gz -C /home/runner"
            " && rm /tmp/runner.tar.gz && chown -R runner:runner /home/runner",
            "USER runner",
            "WORKDIR /home/runner",
        ],
    )

def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preset", type=int, default=64, choices=sorted(PRESETS), help="vCPU alvo")
    ap.add_argument("--repo", default="Deivisan/rodin-arch-kernel-7.3")
    ap.add_argument("--timeout-min", type=int, default=30)
    ap.add_argument("--teto-usd", type=float, default=25.0, help="teto local configurado")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    est = estimativa(a.preset, a.timeout_min)
    print(f"preset {a.preset} vCPU = {PRESETS[a.preset][0]} cores físicos, "
          f"{PRESETS[a.preset][1]} GiB | US$ {custo_hora(a.preset):.3f}/h | "
          f"teto {a.timeout_min} min = US$ {est:.3f} | acumulado US$ {gasto_acumulado():.3f}")
    if gasto_acumulado() + est > a.teto_usd:
        sys.exit(f"BLOQUEADO: estimativa estoura teto local US$ {a.teto_usd} (teto local configurado)")
    if a.dry_run:
        print("dry-run: nada lançado, nada gasto.")
        return

    import modal  # só importa no lançamento real
    cores, gib = PRESETS[a.preset]
    app = modal.App.lookup("deivibuild-runner", create_if_missing=True)
    cache = modal.Volume.from_name("deivibuild-ccache", create_if_missing=True)
    reg = token_registro(a.repo)
    # Modal ignora USER da imagem: sandbox roda root e o runner recusa
    # root/sudo -> descer p/ usuario runner via su (env preservado).
    inner = (
        "cd /home/runner && ./config.sh --unattended --ephemeral "
        f"--url https://github.com/{a.repo} --token \"$REG_TOKEN\" "
        f"--name modal-{a.preset}vcpu --labels modal,x64,kernel{a.preset} "
        "--disableupdate && ./run.sh"
    )
    script = f"chown runner:runner /cache; export HOME=/home/runner; exec su runner -c '{inner}'"
    sb = modal.Sandbox.create(
        "bash", "-lc", script, app=app, image=imagem_arch(modal),
        # tupla (pedido, limite): trava burst e cobrança no preset exato
        cpu=(float(cores), float(cores)), memory=(gib * 1024, gib * 1024),
        timeout=a.timeout_min * 60,  # sem idle_timeout: matava build longo silencioso
        env={"REG_TOKEN": reg, "CCACHE_DIR": "/cache/ccache",
             "CCACHE_MAXSIZE": "20G", "ARCH": "arm64", "CROSS_COMPILE": "aarch64-linux-gnu-"},
        volumes={"/cache": cache},
    )
    registrar(est)
    print(f"sandbox lançado: {sb.object_id} (efêmero, 1 job, timeout {a.timeout_min} min)")

if __name__ == "__main__":
    main()
