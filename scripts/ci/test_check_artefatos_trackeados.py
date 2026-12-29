#!/usr/bin/env python3
"""Teste negativo/positivo da guarda de artefatos trackeados.

Fixture 100% sintetica: nenhum segredo real, nenhum binario real
(so magic bytes soltos). Rodar: python3 -m pytest este arquivo,
ou direto: python3 este arquivo (exit != 0 se algo escapar).
"""
import importlib.util
import os
import subprocess
import sys
import tempfile

_AQUI = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location(
    "check_artefatos", os.path.join(_AQUI, "check-artefatos-trackeados.py"))
_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_mod)
Entrada, violacoes = _mod.Entrada, _mod.violacoes

# Cada mutante TEM que gerar violacao (antes da guarda: passava).
MUTANTES = [
    Entrada("100644", "arch/arm64/boot/dts/mt6899.dtb", 4096),
    Entrada("100644", "drivers/x/modulo.ko", 4096),
    Entrada("100644", "boot.img", 4096),
    Entrada("100644", "firmware.bin", 4096),
    Entrada("100644", "VMLINUX", 4096),
    Entrada("100644", "docs/notas.txt", 4096, head=b"\x7fELF\x02\x01\x01\x00"),
    Entrada("100644", "docs/notas.txt", 4096, head=b"\xd0\x0d\xfe\xed\x00\x00"),
    Entrada("100755", "scripts/ci/ferramenta", 4096),          # exec sem ext
    Entrada("100755", "scripts/ci/run.sh", 4096, head=b"\x7fELF\x02\x01"),
    # Hook allowlistado so passa com shebang; ELF/outro hook nao.
    Entrada("100755", ".githooks/pre-push", 488, head=b"echo oi\n"),
    Entrada("100755", ".githooks/pre-push", 488, head=b"\x7fELF\x02\x01"),
    Entrada("100755", ".githooks/pre-commit", 488, head=b"#!/bin/bash\n"),
    Entrada("120000", "link-fora", alvo_symlink="../../etc/passwd"),
    Entrada("120000", "link-abs", alvo_symlink="/etc/passwd"),
    Entrada("120000", "link-sem-alvo", alvo_symlink=None),
    Entrada("160000", "submodulo", 0),                          # gitlink
    Entrada("100644", "docs/assets/grande.webp", 2_000_000),    # > 1 MiB
    Entrada("100644", ".env", 10),
    Entrada("100644", "config/.env.local", 10),
    Entrada("100644", "chave.pem", 10),
    Entrada("100644", "id_ed25519", 10),
    Entrada("100644", "credentials.json", 10),
    Entrada("100644", ".netrc", 10),
]

# Positivos: padrao atual do repo (HEAD b280ba1) nao pode quebrar.
POSITIVOS = [
    Entrada("100644", "docs/assets/banner-rodin-73.webp", 547_370),
    Entrada("100755", "scripts/ci/check-higiene-repo.py", 5092,
            head=b"#!/usr/bin/env"),
    Entrada("100755", "scripts/ci/mini-build.sh", 85_361, head=b"#!/bin/bash\n"),
    # Hook real do HEAD ea75d97: 488 B, #!/bin/bash, nome exato.
    Entrada("100755", ".githooks/pre-push", 488, head=b"#!/bin/bash\n"),
    Entrada("100644", "lab/x/fixtures/neg-secret-ref.json", 100),
    Entrada("100644", "lab/x/fixtures/fail-credentials-verified-sem-g2.json", 100),
    Entrada("100644", "lab/x/fixtures/fail-token-execucao.json", 100),
    Entrada("100644", ".env.example", 10),
    Entrada("100644", "id_ed25519.pub", 10),
    Entrada("120000", "docs/link-interno", alvo_symlink="../README.md"),
]


def test_mutantes_barrados():
    for m in MUTANTES:
        assert violacoes([m]), f"mutante escapou: {m}"


def test_positivos_passam():
    assert violacoes(POSITIVOS) == []


def test_cli_repo_sintetico():
    """Integracao: git repo temporario com .ko + symlink p/ fora."""
    with tempfile.TemporaryDirectory() as td:
        def git(*args):
            subprocess.run(["git", "-C", td, *args], check=True,
                           capture_output=True,
                           env={**os.environ,
                                "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                                "GIT_COMMITTER_NAME": "t",
                                "GIT_COMMITTER_EMAIL": "t@t"})
        git("init", "-q")
        with open(os.path.join(td, "ok.md"), "w") as fh:
            fh.write("ok\n")
        # Hook executavel sem extensao, com shebang: tem que passar.
        os.mkdir(os.path.join(td, ".githooks"))
        hook = os.path.join(td, ".githooks", "pre-push")
        with open(hook, "w") as fh:
            fh.write("#!/bin/bash\nexit 0\n")
        os.chmod(hook, 0o755)
        git("add", "ok.md", ".githooks/pre-push")
        checker = os.path.join(_AQUI, "check-artefatos-trackeados.py")
        limpo = subprocess.run([sys.executable, checker], cwd=td,
                               capture_output=True, text=True)
        assert limpo.returncode == 0, limpo.stdout + limpo.stderr

        with open(os.path.join(td, "modulo.ko"), "wb") as fh:
            fh.write(b"sintetico")
        os.symlink("../../fora", os.path.join(td, "link-fora"))
        git("add", "modulo.ko", "link-fora")
        sujo = subprocess.run([sys.executable, checker], cwd=td,
                              capture_output=True, text=True)
        assert sujo.returncode == 1, sujo.stdout
        assert "modulo.ko" in sujo.stdout and "link-fora" in sujo.stdout


if __name__ == "__main__":
    test_mutantes_barrados()
    test_positivos_passam()
    test_cli_repo_sintetico()
    print(f"PASS mutantes {len(MUTANTES)}/{len(MUTANTES)} barrados, "
          f"positivos {len(POSITIVOS)}/{len(POSITIVOS)} ok, CLI ok")
