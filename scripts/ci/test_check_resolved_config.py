#!/usr/bin/env python3
# Testes da guarda do .config resolvido (lane1814). Rodar:
#   python3 scripts/ci/test_check_resolved_config.py
import os
import subprocess
import sys
import shutil

AQUI = os.path.dirname(os.path.abspath(__file__))
GUARDA = os.path.join(AQUI, "check_resolved_config.py")

DEFCONFIG = """\
# NAO-FLASHABLE
CONFIG_ARCH_MEDIATEK=y
CONFIG_COMMON_CLK_MT6899=y
# CONFIG_DEVMEM is not set
# CONFIG_FTRACE is not set
"""
# Resolvido legitimo: default/select invisiveis (64BIT, HAVE_*) inclusos.
RESOLVIDO_OK = """\
CONFIG_64BIT=y
CONFIG_ARCH_MEDIATEK=y
CONFIG_COMMON_CLK_MT6899=y
CONFIG_COMMON_CLK_MEDIATEK=y
CONFIG_HAVE_CLK=y
CONFIG_CC_IS_CLANG=y
CONFIG_LOCALVERSION="-rodin"
# CONFIG_DEVMEM is not set
"""
ALLOWLIST = """\
# snapshot
CONFIG_64BIT=y
CONFIG_ARCH_MEDIATEK=y
CONFIG_COMMON_CLK_MEDIATEK=y
CONFIG_COMMON_CLK_MT6899=y
"""


def roda(defconfig=DEFCONFIG, resolvido=RESOLVIDO_OK, allowlist=ALLOWLIST,
         bootstrap=False):
    d = os.path.join(AQUI, f".tmp-teste-{os.getpid()}")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    try:
        caminhos = {}
        for nome, conteudo in (("defconfig", defconfig),
                               ("config", resolvido),
                               ("allowlist", allowlist)):
            caminhos[nome] = os.path.join(d, nome)
            if conteudo is not None:
                with open(caminhos[nome], "w", encoding="utf-8") as fh:
                    fh.write(conteudo)
        cmd = [sys.executable, GUARDA, "--defconfig", caminhos["defconfig"],
               "--config", caminhos["config"],
               "--allowlist", caminhos["allowlist"]]
        gerado = os.path.join(d, "gerado.txt")
        if bootstrap:
            cmd += ["--bootstrap-out", gerado]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        conteudo_gerado = ""
        if os.path.exists(gerado):
            with open(gerado, encoding="utf-8") as fh:
                conteudo_gerado = fh.read()
        return r.returncode, r.stdout + r.stderr, conteudo_gerado
    finally:
        shutil.rmtree(d, ignore_errors=True)


CASOS = [
    # (nome, kwargs, rc_esperado, trecho_esperado)
    ("legitimo default/select invisivel passa", {}, 0, "resolvido OK"),
    ("ausente que liga por select (UFS) reprova",
     {"resolvido": RESOLVIDO_OK + "CONFIG_SCSI_UFS_MEDIATEK=y\n"},
     1, "DENY resolvido: CONFIG_SCSI_UFS_MEDIATEK"),
    ("ausente generico novo reprova na allowlist",
     {"resolvido": RESOLVIDO_OK + "CONFIG_DRIVER_NOVO=m\n"},
     1, "ALLOWLIST: CONFIG_DRIVER_NOVO=m ligou"),
    ("pin violado com valor nao-y/m reprova",
     {"resolvido": RESOLVIDO_OK + "CONFIG_FTRACE=1\n"},
     1, "PIN violado: CONFIG_FTRACE"),
    ("snapshot simbolo removido reprova",
     {"resolvido": RESOLVIDO_OK.replace("CONFIG_64BIT=y\n", "")},
     1, "CONFIG_64BIT=y sumiu"),
    ("snapshot y->m reprova",
     {"resolvido": RESOLVIDO_OK.replace("CONFIG_COMMON_CLK_MT6899=y",
                                        "CONFIG_COMMON_CLK_MT6899=m")},
     1, "snapshot=y resolvido=m"),
    ("sem snapshot reprova (fail-closed)",
     {"allowlist": None}, 1, "allowlist"),
    ("duplicata no resolvido reprova",
     {"resolvido": RESOLVIDO_OK + "CONFIG_64BIT=y\n"}, 1, "duplicado"),
    ("malformada no resolvido reprova",
     {"resolvido": RESOLVIDO_OK + "lixo solto\n"}, 1, "malformada"),
    ("bootstrap gera sem volateis e passa",
     {"allowlist": None, "bootstrap": True}, 0, "BOOTSTRAP allowlist: 4"),
    ("capability probe toolchain fora do snapshot passa",
     {"resolvido": RESOLVIDO_OK + "CONFIG_ARM64_AS_HAS_MTE=y\n"
      "CONFIG_LD_ORPHAN_WARN=y\nCONFIG_HAS_LTO_CLANG=y\n"},
     0, "resolvido OK"),
    ("bootstrap nao perdoa deny",
     {"allowlist": None, "bootstrap": True,
      "resolvido": RESOLVIDO_OK + "CONFIG_KEXEC=y\n"},
     1, "DENY resolvido: CONFIG_KEXEC"),
]


def main():
    falhas = 0
    for nome, kwargs, rc_esperado, trecho in CASOS:
        rc, saida, gerado = roda(**kwargs)
        ok = rc == rc_esperado and trecho in saida
        if nome.startswith("bootstrap gera"):
            ok = ok and "CONFIG_HAVE_CLK" not in gerado \
                and "CONFIG_64BIT=y" in gerado
        print(f"{'PASS' if ok else 'FAIL'} {nome} (rc={rc})")
        if not ok:
            falhas += 1
            print(saida)
    print(f"{len(CASOS) - falhas}/{len(CASOS)} testes PASS")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
