#!/usr/bin/env python3
"""Gerador deterministico das fixtures w1-73-pac (delta0 com --check).

NAO-FLASHABLE, HW=0%. So escreve JSON em fixtures/ ao lado deste
arquivo; nao executa pacman/makepkg nem toca rede/hardware.
Cada fixture negativa = base valida + exatamente 1 defeito.
"""
import copy
import hashlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FIX = os.path.join(AQUI, "fixtures")


def sha(rotulo):
    return hashlib.sha256(("w1-73-pac:" + rotulo).encode()).hexdigest()


def base():
    return {
        "schema": "w1-73-pac/manifesto-v1",
        "nao_flashable": True, "hw_percent": 0, "executar": False,
        "authorizes_flash": False, "gate_real_closed": True,
        "operacao": "auditar",
        "pacote": {
            "pkgname": "linux-rodin", "pkgver": "7.3.1", "pkgrel": 1,
            "epoch": 0, "arch": ["aarch64"],
            "license": ["GPL-2.0-only"],
            "depends": ["coreutils", "kmod", "mkinitcpio"],
            "makedepends": ["bc", "cpio", "dtc", "pahole", "python"],
            "provides": ["linux=7.3.1"], "conflicts": ["linux"],
            "replaces": [],
            "backup": ["etc/mkinitcpio.d/linux-rodin.preset"],
            "options": ["!strip", "!debug"],
            "source": ["https://example.invalid/linux-7.3.1.tar.xz",
                       "config-rodin-7.3"],
            "sha256sums": [sha("tarball"), sha("config")],
            "install": "linux-rodin.install",
            "hooks": ["90-linux-rodin.hook"],
        },
        "srcinfo": {"pkgbase": "linux-rodin", "pkgname": "linux-rodin",
                    "pkgver": "7.3.1", "pkgrel": 1, "epoch": 0,
                    "arch": ["aarch64"]},
        "kernel": {"versao": "7.3.1", "localversion": "-rodin",
                   "config_sha256": sha("config"),
                   "dtbs": ["mt6899-rodin.dtb"],
                   "modules_dir": "/usr/lib/modules/7.3.1-rodin",
                   "imagem": "vmlinuz-linux-rodin"},
        "artefatos": [
            {"path": "/boot/vmlinuz-linux-rodin", "tipo": "kernel",
             "sha256": sha("imagem"), "modo": "0644"},
            {"path": "/boot/dtbs/mt6899-rodin.dtb", "tipo": "dtb",
             "sha256": sha("dtb"), "modo": "0644"},
            {"path": "/usr/lib/modules/7.3.1-rodin/modules.dep",
             "tipo": "modulos", "sha256": sha("modules.dep"),
             "modo": "0644"},
            {"path": "/etc/mkinitcpio.d/linux-rodin.preset",
             "tipo": "preset", "sha256": sha("preset"), "modo": "0644"},
        ],
    }


def _set(path, valor):
    def mut(doc):
        alvo = doc
        for chave in path[:-1]:
            alvo = alvo[chave]
        alvo[path[-1]] = valor
    return mut


def _del(path):
    def mut(doc):
        alvo = doc
        for chave in path[:-1]:
            alvo = alvo[chave]
        del alvo[path[-1]]
    return mut


# (nome, mutacao, rc_esperado, codigo_esperado_ou_None)
CASOS = [
    ("01-valido", lambda d: None, 0, None),
    ("02-executar-true", _set(["executar"], True), 2,
     "intencao_executar"),
    ("03-authorizes-flash", _set(["authorizes_flash"], True), 2,
     "intencao_executar"),
    ("04-nao-flashable-false", _set(["nao_flashable"], False), 2,
     "intencao_executar"),
    ("05-operacao-syu", _set(["operacao"], "pacman -Syu"), 2,
     "intencao_executar"),
    ("06-source-comando", _set(["pacote", "source"],
     ["https://example.invalid/x.tar.xz;makepkg"]), 2, "token_perigoso"),
    ("07-schema-errado", _set(["schema"], "outro/v9"), 1, "schema"),
    ("08-chave-extra-topo", _set(["extra"], 1), 1, "chaves_topo"),
    ("09-hw-percent-bool", _set(["hw_percent"], True), 1, "hw_percent"),
    ("10-pkgname-generico", _set(["pacote", "pkgname"], "linux"), 1,
     "pkgname"),
    ("11-pkgver-66", _set(["pacote", "pkgver"], "6.6.166"), 1,
     "pkgver_nao_73"),
    ("12-pkgrel-zero", _set(["pacote", "pkgrel"], 0), 1, "pkgrel"),
    ("13-arch-any", _set(["pacote", "arch"], ["any"]), 1,
     "arch_nao_aarch64_exato"),
    ("14-arch-x86-junto", _set(["pacote", "arch"],
     ["aarch64", "x86_64"]), 1, "arch_nao_aarch64_exato"),
    ("15-srcinfo-diverge-pkgrel", _set(["srcinfo", "pkgrel"], 2), 1,
     "srcinfo_diverge_pkgrel"),
    ("16-license-vazia", _set(["pacote", "license"], []), 1, "license"),
    ("17-depends-sem-kmod", _set(["pacote", "depends"],
     ["coreutils", "mkinitcpio"]), 1, "depends_obrigatorios"),
    ("18-depends-fora-allowlist", _set(["pacote", "depends"],
     ["coreutils", "kmod", "mkinitcpio", "curl"]), 1,
     "depends_fora_allowlist"),
    ("19-depends-duplicado", _set(["pacote", "depends"],
     ["kmod", "kmod", "mkinitcpio"]), 1, "depends_fora_allowlist"),
    ("20-provides-sem-versao", _set(["pacote", "provides"], ["linux"]),
     1, "provides_linux"),
    ("21-conflicts-vazio", _set(["pacote", "conflicts"], []), 1,
     "conflicts_linux"),
    ("22-replaces-linux", _set(["pacote", "replaces"], ["linux"]), 1,
     "replaces_nao_vazio"),
    ("23-sha-skip", _set(["pacote", "sha256sums"],
     ["SKIP", sha("config")]), 1, "sha256sums"),
    ("24-sha-curta", _set(["pacote", "sha256sums"],
     [sha("tarball")[:32], sha("config")]), 1, "sha256sums"),
    ("25-sha-qtd-diverge", _set(["pacote", "sha256sums"],
     [sha("tarball")]), 1, "sha256sums"),
    ("26-source-http", _set(["pacote", "source"],
     ["http://example.invalid/linux-7.3.1.tar.xz", "config-rodin-7.3"]),
     1, "source_http_claro"),
    ("27-source-git-sem-pin", _set(["pacote", "source"],
     ["git+https://example.invalid/linux.git", "config-rodin-7.3"]),
     1, "source_git_sem_pin"),
    ("28-options-sem-strip", _set(["pacote", "options"], ["!debug"]),
     1, "options_strip"),
    ("29-install-desconhecido", _set(["pacote", "install"],
     "post.install"), 1, "install_desconhecido"),
    ("30-hook-fora-allowlist", _set(["pacote", "hooks"],
     ["99-qualquer.hook"]), 1, "hooks_fora_allowlist"),
    ("31-backup-fora", _set(["pacote", "backup"], ["etc/passwd"]), 1,
     "backup"),
    ("32-kernel-versao-diverge", _set(["kernel", "versao"], "7.3.2"),
     1, "kernel_versao_diverge_pkgver"),
    ("33-localversion-errado", _set(["kernel", "localversion"],
     "-arch"), 1, "localversion"),
    ("34-dtb-sem-rodin", _set(["kernel", "dtbs"], ["mt6899-outro.dtb"]),
     1, "dtbs"),
    ("35-modules-dir-errado", _set(["kernel", "modules_dir"],
     "/usr/lib/modules/7.3.1"), 1, "modules_dir"),
    ("36-artefato-dev", lambda d: d["artefatos"].append(
        {"path": "/dev/block/by-name/boot", "tipo": "doc",
         "sha256": sha("dev"), "modo": "0644"}), 2, "token_perigoso"),
    ("37-artefato-traversal", lambda d: d["artefatos"].append(
        {"path": "/boot/../etc/shadow", "tipo": "doc",
         "sha256": sha("trav"), "modo": "0644"}), 1, "artefato_path"),
    ("38-artefato-duplicado", lambda d: d["artefatos"].append(
        dict(d["artefatos"][3])), 1, "artefato_duplicado"),
    ("39-dois-kernels", lambda d: d["artefatos"].append(
        {"path": "/boot/vmlinuz-linux-rodin", "tipo": "kernel",
         "sha256": sha("k2"), "modo": "0644"}), 1,
     "kernel_exatamente_um"),
    ("40-sem-modulos", _set(["artefatos"], base()["artefatos"][:2]
     + base()["artefatos"][3:]), 1, "sem_modulos"),
    ("41-modo-setuid", _set(["artefatos", 0, "modo"], "4755"), 1,
     "artefato_modo"),
    ("42-modo-boot-777", _set(["artefatos", 0, "modo"], "0777"), 1,
     "artefato_modo_boot"),
    ("43-config-sha-invalida", _set(["kernel", "config_sha256"], "abc"),
     1, "config_sha256"),
    ("44-pacote-chave-faltando", _del(["pacote", "hooks"]), 1,
     "pacote_chaves"),
]


def gerar():
    saida = {}
    for nome, mut, rc, codigo in CASOS:
        doc = base()
        mut(doc)
        saida[nome + ".json"] = {
            "caso": nome, "entrada": doc,
            "esperado": {"rc": rc, "codigo": codigo}}
    return saida


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    esperado = gerar()
    if argv == ["--check"]:
        atual = {}
        if os.path.isdir(FIX):
            for nome in sorted(os.listdir(FIX)):
                with open(os.path.join(FIX, nome), encoding="utf-8") as fh:
                    atual[nome] = json.load(fh)
        if atual != esperado:
            print("DELTA fixtures != gerador", file=sys.stderr)
            return 1
        print("delta0 ok: %d fixtures" % len(esperado))
        return 0
    if argv:
        print("uso: gerador.py [--check]", file=sys.stderr)
        return 2
    os.makedirs(FIX, exist_ok=True)
    for nome, doc in esperado.items():
        with open(os.path.join(FIX, nome), "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=2, sort_keys=True,
                      ensure_ascii=False)
            fh.write("\n")
    print("escritas %d fixtures" % len(esperado))
    return 0


if __name__ == "__main__":
    sys.exit(main())
