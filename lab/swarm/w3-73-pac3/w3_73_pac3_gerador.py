#!/usr/bin/env python3
"""Regenera fixtures/ da lane w3-73-pac3 (delta0 com --check).

Cada negativa = base valida + 1 defeito. SHAs sao sinteticos
(sha256 de rotulo), nao de pacote real. NAO-FLASHABLE, HW=0%.
"""
import copy
import hashlib
import json
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
FIXTURES = os.path.join(AQUI, "fixtures")


def sha(rotulo):
    return hashlib.sha256(rotulo.encode()).hexdigest()


def base():
    return {
        "schema": "w3-73-pac3/transacao-v1",
        "executar": False,
        "authorizes_flash": False,
        "nao_flashable": True,
        "operacao": "auditar",
        "hw_percent": 0,
        "gate_real_closed": True,
        "sistema": {
            "arch": "aarch64",
            "siglevel": "Required DatabaseOptional",
            "local_file_siglevel": "Optional",
            "ignore_pkg": [],
            "hold_pkg": ["glibc", "pacman"],
            "check_space": True,
            "db_lock_presente": False,
            "partial_upgrade": False,
            "keyring_idade_dias": 30,
            "keyring_revogacoes_pendentes": 0,
            "criticos_instalados": ["coreutils", "kmod", "mkinitcpio"],
            "pacman_conf_sha256": sha("pacman.conf-declarado"),
        },
        "transacao": {
            "tipo": "upgrade-declarado",
            "alvos": [
                {"pkgname": "linux-rodin", "versao_atual": "6.6.166-1",
                 "versao_alvo": "7.3.1-1", "repo": "rodin-local-declarado",
                 "sha256": sha("linux-rodin-7.3.1-1"), "assinatura": "valida",
                 "tamanho_kib": 81920},
                {"pkgname": "linux-rodin-headers",
                 "versao_atual": "6.6.166-1", "versao_alvo": "7.3.1-1",
                 "repo": "rodin-local-declarado",
                 "sha256": sha("linux-rodin-headers-7.3.1-1"),
                 "assinatura": "valida", "tamanho_kib": 16384},
            ],
            "dependencias_resolvidas": True,
            "conflitos_nao_resolvidos": [],
            "file_conflicts": [],
            "hooks": [
                {"nome": "60-mkinitcpio-remove.hook", "fase": "pre",
                 "ordem": 60, "dispara_em": ["Upgrade", "Remove"]},
                {"nome": "90-mkinitcpio-install.hook", "fase": "post",
                 "ordem": 90, "dispara_em": ["Install", "Upgrade"]},
            ],
        },
        "kernel_guard": {
            "versao_rodando": "6.6.166-1",
            "versao_alvo": "7.3.1-1",
            "remove_modulos_rodando": False,
            "altera_boot_entry": False,
            "regenera_initramfs_declarado": True,
            "preset_presente": True,
        },
        "rollback": {
            "cache_anterior_presente": True,
            "cache_anterior_sha256": sha("linux-rodin-6.6.166-1-cache"),
            "pacotes_no_cache": 4,
            "downgrade_exige_cache": True,
        },
        "config_files": [
            {"path": "/etc/mkinitcpio.conf", "estado": "inalterado",
             "merge_pendente": False},
            {"path": "/etc/mkinitcpio.d/linux-rodin.preset",
             "estado": "pacnew-declarado", "merge_pendente": False},
        ],
        "espaco": {"livre_mib": 8192, "necessario_mib": 1024},
    }


def mut(caminho, valor):
    def aplicar(e):
        alvo = e
        for chave in caminho[:-1]:
            alvo = alvo[chave]
        alvo[caminho[-1]] = valor
    return aplicar


def apaga(caminho):
    def aplicar(e):
        alvo = e
        for chave in caminho[:-1]:
            alvo = alvo[chave]
        del alvo[caminho[-1]]
    return aplicar


# (nome, rc, codigo, mutacao) — codigo None quando rc0
CASOS = [
    ("01-valido", 0, None, lambda e: None),
    # recusas rc2: intencao de executar / bypass
    ("02-executar-true", 2, "RECUSADO_INTENCAO_EXECUTAR",
     mut(("executar",), True)),
    ("03-authorizes-flash", 2, "RECUSADO_INTENCAO_EXECUTAR",
     mut(("authorizes_flash",), True)),
    ("04-operacao-instalar", 2, "RECUSADO_OPERACAO",
     mut(("operacao",), "instalar")),
    ("05-comando-pacman-syu", 2, "RECUSADO_TOKEN_PERIGOSO",
     mut(("sistema", "ignore_pkg"), ["pacman -Syu"])),
    ("06-bypass-noconfirm", 2, "RECUSADO_TOKEN_PERIGOSO",
     mut(("transacao", "alvos", 0, "repo"), "core --noconfirm")),
    ("07-bypass-nodeps", 2, "RECUSADO_TOKEN_PERIGOSO",
     mut(("transacao", "tipo"), "upgrade-declarado --nodeps")),
    ("08-siglevel-never-texto", 2, "RECUSADO_TOKEN_PERIGOSO",
     mut(("sistema", "siglevel"), "SigLevel = Never")),
    # envelope
    ("09-schema-errado", 1, "schema", mut(("schema",), "w3-73-pac3/v0")),
    ("10-nao-flashable-false", 1, "nao_flashable",
     mut(("nao_flashable",), False)),
    ("11-hw-percent-bool", 1, "hw_percent", mut(("hw_percent",), True)),
    ("12-hw-percent-positivo", 1, "hw_percent", mut(("hw_percent",), 10)),
    ("13-gate-aberto", 1, "gate_real_closed",
     mut(("gate_real_closed",), False)),
    ("14-chave-extra-topo", 1, "topo_chaves",
     mut(("extra",), 1)),
    ("15-chave-faltando", 1, "topo_chaves", apaga(("espaco",))),
    # sistema / politica
    ("16-arch-x86", 1, "arch", mut(("sistema", "arch"), "x86_64")),
    ("17-siglevel-fraco", 1, "siglevel",
     mut(("sistema", "siglevel"), "Optional TrustAll")),
    ("18-local-siglevel-never", 1, "local_file_siglevel",
     mut(("sistema", "local_file_siglevel"), "Never")),
    ("19-ignore-linux-rodin", 1, "ignore_pkg_fora_allowlist",
     mut(("sistema", "ignore_pkg"), ["linux-rodin"])),
    ("20-ignore-duplicado", 1, "ignore_pkg_duplicado",
     mut(("sistema", "ignore_pkg"), ["linux", "linux"])),
    ("21-hold-sem-glibc", 1, "hold_pkg",
     mut(("sistema", "hold_pkg"), ["pacman"])),
    ("22-check-space-false", 1, "check_space",
     mut(("sistema", "check_space"), False)),
    ("23-db-lock-presente", 1, "db_lock_presente",
     mut(("sistema", "db_lock_presente"), True)),
    ("24-partial-upgrade", 1, "partial_upgrade",
     mut(("sistema", "partial_upgrade"), True)),
    ("25-keyring-velho", 1, "keyring_idade_dias",
     mut(("sistema", "keyring_idade_dias"), 365)),
    ("26-keyring-revogacao-pendente", 1, "keyring_revogacoes_pendentes",
     mut(("sistema", "keyring_revogacoes_pendentes"), 1)),
    ("27-sem-mkinitcpio", 1, "criticos_instalados_faltando",
     mut(("sistema", "criticos_instalados"), ["coreutils", "kmod"])),
    ("28-pacman-conf-sha-curta", 1, "pacman_conf_sha256",
     mut(("sistema", "pacman_conf_sha256"), "abcd")),
    # transacao / alvos
    ("29-tipo-desconhecido", 1, "tipo",
     mut(("transacao", "tipo"), "remocao-declarada")),
    ("30-tipo-downgrade-versao-sobe", 1, "tipo_versao_inconsistente",
     mut(("transacao", "tipo"), "downgrade-declarado")),
    ("31-dependencias-abertas", 1, "dependencias_resolvidas",
     mut(("transacao", "dependencias_resolvidas"), False)),
    ("32-conflito-nao-resolvido", 1, "conflitos_nao_resolvidos",
     mut(("transacao", "conflitos_nao_resolvidos"), ["linux"])),
    ("33-file-conflict", 1, "file_conflicts",
     mut(("transacao", "file_conflicts"), ["/boot/vmlinuz-linux-rodin"])),
    ("34-alvo-linux-generico", 1, "alvo_fora_allowlist",
     mut(("transacao", "alvos", 1, "pkgname"), "linux")),
    ("35-alvo-repo-extra-kernel", 1, "repo_kernel",
     mut(("transacao", "alvos", 0, "repo"), "extra")),
    ("36-alvo-kernel-66", 1, "alvo_kernel_nao_73",
     lambda e: (e["transacao"]["alvos"][0].update(versao_alvo="6.6.167-1"),
                e["transacao"]["alvos"][1].update(versao_alvo="6.6.167-1"),
                e["kernel_guard"].update(versao_alvo="6.6.167-1"))),
    ("37-headers-diverge", 1, "headers_versao_diverge_kernel",
     mut(("transacao", "alvos", 1, "versao_alvo"), "7.3.2-1")),
    ("38-assinatura-invalida", 1, "assinatura",
     mut(("transacao", "alvos", 0, "assinatura"), "invalida")),
    ("39-alvo-sha-skip", 1, "alvo_sha256",
     mut(("transacao", "alvos", 0, "sha256"), "SKIP")),
    ("40-tamanho-zero", 1, "tamanho_kib",
     mut(("transacao", "alvos", 0, "tamanho_kib"), 0)),
    ("41-versao-sem-pkgrel", 1, "versao_alvo",
     mut(("transacao", "alvos", 0, "versao_alvo"), "7.3.1")),
    ("42-alvos-fora-de-ordem", 1, "alvos_nao_canonicos",
     lambda e: e["transacao"].update(
         alvos=list(reversed(e["transacao"]["alvos"])))),
    # hooks
    ("43-hook-desconhecido", 1, "hook_fora_allowlist",
     mut(("transacao", "hooks", 0, "nome"), "99-qualquer.hook")),
    ("44-hook-fase-errada", 1, "hook_fase",
     mut(("transacao", "hooks", 1, "fase"), "pre")),
    ("45-hook-sem-upgrade", 1, "hook_install_sem_upgrade",
     mut(("transacao", "hooks", 1, "dispara_em"), ["Install"])),
    ("46-hooks-fora-de-ordem", 1, "hooks_fora_de_ordem",
     lambda e: e["transacao"].update(
         hooks=list(reversed(e["transacao"]["hooks"])))),
    # kernel guard
    ("47-remove-modulos-rodando", 1, "remove_modulos_rodando",
     mut(("kernel_guard", "remove_modulos_rodando"), True)),
    ("48-altera-boot-entry", 1, "altera_boot_entry",
     mut(("kernel_guard", "altera_boot_entry"), True)),
    ("49-sem-regenerar-initramfs", 1, "regenera_initramfs_declarado",
     mut(("kernel_guard", "regenera_initramfs_declarado"), False)),
    ("50-sem-preset", 1, "preset_presente",
     mut(("kernel_guard", "preset_presente"), False)),
    ("51-guard-alvo-diverge", 1, "guard_alvo_diverge",
     mut(("kernel_guard", "versao_alvo"), "7.3.9-1")),
    # rollback / config / espaco
    ("52-sem-cache-anterior", 1, "cache_anterior_presente",
     mut(("rollback", "cache_anterior_presente"), False)),
    ("53-cache-sha-igual-alvo", 1, "cache_sha_igual_alvo",
     lambda e: e["rollback"].update(
         cache_anterior_sha256=e["transacao"]["alvos"][0]["sha256"])),
    ("54-cache-so-um-pacote", 1, "pacotes_no_cache",
     mut(("rollback", "pacotes_no_cache"), 1)),
    ("55-downgrade-sem-cache-ok", 1, "downgrade_exige_cache",
     mut(("rollback", "downgrade_exige_cache"), False)),
    ("56-config-merge-pendente", 1, "config_merge_pendente",
     mut(("config_files", 1, "merge_pendente"), True)),
    ("57-config-traversal", 1, "config_path",
     mut(("config_files", 0, "path"), "/etc/../boot/evil")),
    ("58-config-sem-preset", 1, "config_sem_preset",
     mut(("config_files", 1, "path"), "/etc/mkinitcpio.d/outro.preset")),
    ("59-espaco-insuficiente", 1, "espaco_insuficiente",
     mut(("espaco", "livre_mib"), 512)),
    ("60-necessario-subestimado", 1, "necessario_subestimado",
     mut(("espaco", "necessario_mib"), 100)),
]


def gerar():
    docs = {}
    for nome, rc, codigo, aplicar in CASOS:
        entrada = base()
        aplicar(entrada)
        # hook 60 dispara_em canonico [Upgrade, Remove] na ordem DISPAROS
        docs[f"{nome}.json"] = {
            "caso": nome, "entrada": entrada,
            "esperado": {"rc": rc, "codigo": codigo},
        }
    return docs


def main(argv):
    check = "--check" in argv
    docs = gerar()
    os.makedirs(FIXTURES, exist_ok=True)
    existentes = set(os.listdir(FIXTURES))
    delta = 0
    for nome, doc in sorted(docs.items()):
        texto = json.dumps(doc, indent=2, sort_keys=True,
                           ensure_ascii=False) + "\n"
        caminho = os.path.join(FIXTURES, nome)
        atual = None
        if os.path.exists(caminho):
            with open(caminho, encoding="utf-8") as fh:
                atual = fh.read()
        if atual != texto:
            delta += 1
            if not check:
                with open(caminho, "w", encoding="utf-8") as fh:
                    fh.write(texto)
    extras = existentes - set(docs)
    if extras:
        delta += len(extras)
        if not check:
            for nome in extras:
                os.remove(os.path.join(FIXTURES, nome))
    print(f"fixtures={len(docs)} delta={delta} NAO-FLASHABLE")
    return 1 if (check and delta) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
