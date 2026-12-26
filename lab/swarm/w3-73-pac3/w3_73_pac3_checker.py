#!/usr/bin/env python3
"""w3-73-pac3: auditor offline de transacao pacman declarada (kernel 7.3).

NAO-FLASHABLE, HW=0%. Nao executa pacman/makepkg/mkinitcpio, nao le
/etc/pacman.conf, banco local, cache ou keyring reais, nao instala,
remove, atualiza nem faz downgrade de nada. Audita apenas um plano de
transacao JSON declarado: politica do pacman.conf, alvos e versoes,
assinaturas, hooks ALPM, protecao do kernel em execucao, rollback por
cache, arquivos de configuracao e espaco. Fail-closed: qualquer desvio
reprova; intencao de executar ou token de comando/bypass recusa (rc2).
"""
import json
import re
import sys

SCHEMA = "w3-73-pac3/transacao-v1"
# Tokens que indicam intencao de executar de verdade ou de contornar
# verificacoes do pacman. Presenca em qualquer string => rc2, antes
# de qualquer outra regra. (Nomes de campo nao sao strings de valor.)
PERIGOSOS = (
    "pacman -s", "pacman -u", "pacman -r", "-syu", "makepkg",
    "mkinitcpio -p", "fastboot", "dd if=", "/dev/block", "mkfs",
    "reboot", "systemctl reboot", "rm -rf", "--noconfirm",
    "--overwrite", "--force", "--nodeps", "--assume-installed",
    "--ignorearch", "siglevel = never", "siglevel=never",
)
TOPO = {"schema", "executar", "authorizes_flash", "nao_flashable",
        "operacao", "hw_percent", "gate_real_closed", "sistema",
        "transacao", "kernel_guard", "rollback", "config_files", "espaco"}
SISTEMA = {"arch", "siglevel", "local_file_siglevel", "ignore_pkg",
           "hold_pkg", "check_space", "db_lock_presente",
           "partial_upgrade", "keyring_idade_dias",
           "keyring_revogacoes_pendentes", "criticos_instalados",
           "pacman_conf_sha256"}
TRANSACAO = {"tipo", "alvos", "dependencias_resolvidas",
             "conflitos_nao_resolvidos", "file_conflicts", "hooks"}
ALVO = {"pkgname", "versao_atual", "versao_alvo", "repo", "sha256",
        "assinatura", "tamanho_kib"}
HOOK = {"nome", "fase", "ordem", "dispara_em"}
GUARD = {"versao_rodando", "versao_alvo", "remove_modulos_rodando",
         "altera_boot_entry", "regenera_initramfs_declarado",
         "preset_presente"}
ROLLBACK = {"cache_anterior_presente", "cache_anterior_sha256",
            "pacotes_no_cache", "downgrade_exige_cache"}
CONFIG = {"path", "estado", "merge_pendente"}
ESPACO = {"livre_mib", "necessario_mib"}

SIGLEVELS = {"Required DatabaseOptional", "Required TrustedOnly"}
LOCAL_SIGLEVELS = {"Required", "Optional"}
IGNORE_PERMITIDOS = {"linux", "linux-headers", "linux-lts"}  # nunca rodin
HOLD_PERMITIDOS = {"pacman", "glibc"}
CRITICOS = {"coreutils", "kmod", "mkinitcpio"}
TIPOS = {"upgrade-declarado", "downgrade-declarado", "reinstalacao-declarada"}
ALVOS_PERMITIDOS = {"linux-rodin", "linux-rodin-headers", "kmod", "mkinitcpio"}
REPOS = {"rodin-local-declarado", "core", "extra"}
HOOKS_ESPERADOS = {  # nome -> (fase, ordem): convencao declarada da lane
    "60-mkinitcpio-remove.hook": ("pre", 60),
    "90-mkinitcpio-install.hook": ("post", 90),
}
DISPAROS = ["Install", "Upgrade", "Remove"]
ESTADOS_CONFIG = {"inalterado", "pacnew-declarado", "pacsave-declarado"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
VERSAO_RE = re.compile(r"^(?:([0-9]+):)?([0-9]+(?:\.[0-9]+)*)-([0-9]+)$")
PATH_RE = re.compile(r"^/etc/[A-Za-z0-9._/-]+$")


class Falha(Exception):
    def __init__(self, codigo):
        self.codigo = codigo


def strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from strings(v)


def exige(cond, codigo):
    if not cond:
        raise Falha(codigo)


def chaves(obj, esperado, codigo):
    exige(isinstance(obj, dict) and set(obj) == esperado, codigo)


def eh_bool(v):
    return type(v) is bool


def eh_int(v, lo, hi):
    return type(v) is int and lo <= v <= hi


def lista_str(v, codigo):
    exige(isinstance(v, list) and all(isinstance(x, str) and x for x in v),
          codigo)
    exige(len(v) == len(set(v)), codigo + "_duplicado")
    exige(v == sorted(v), codigo + "_nao_canonica")
    return v


def parse_versao(v, codigo):
    exige(isinstance(v, str), codigo)
    m = VERSAO_RE.match(v)
    exige(m is not None, codigo)
    epoch = int(m.group(1)) if m.group(1) else 0
    partes = tuple(int(p) for p in m.group(2).split("."))
    pkgrel = int(m.group(3))
    exige(pkgrel >= 1, codigo)
    return epoch, partes, pkgrel, m.group(2)


def cmp_versao(a, b):
    ea, pa, ra, _ = a
    eb, pb, rb, _ = b
    if ea != eb:
        return 1 if ea > eb else -1
    n = max(len(pa), len(pb))
    pa += (0,) * (n - len(pa))
    pb += (0,) * (n - len(pb))
    if pa != pb:
        return 1 if pa > pb else -1
    return (ra > rb) - (ra < rb)


def auditar(e):
    # --- recusa (rc2): intencao de executar / bypass, antes de tudo ---
    if isinstance(e, dict):
        if e.get("executar") is True or e.get("authorizes_flash") is True:
            raise Falha("RECUSADO_INTENCAO_EXECUTAR")
        if "operacao" in e and e.get("operacao") != "auditar":
            raise Falha("RECUSADO_OPERACAO")
    for s in strings(e):
        baixo = s.lower()
        if any(t in baixo for t in PERIGOSOS):
            raise Falha("RECUSADO_TOKEN_PERIGOSO")

    # --- intencao / envelope ---
    chaves(e, TOPO, "topo_chaves")
    exige(e["schema"] == SCHEMA, "schema")
    exige(e["executar"] is False, "executar")
    exige(e["authorizes_flash"] is False, "authorizes_flash")
    exige(e["nao_flashable"] is True, "nao_flashable")
    exige(e["operacao"] == "auditar", "operacao")
    exige(type(e["hw_percent"]) is int and e["hw_percent"] == 0, "hw_percent")
    exige(e["gate_real_closed"] is True, "gate_real_closed")

    # --- sistema / politica pacman.conf declarada ---
    s = e["sistema"]
    chaves(s, SISTEMA, "sistema_chaves")
    exige(s["arch"] == "aarch64", "arch")
    exige(s["siglevel"] in SIGLEVELS, "siglevel")
    exige(s["local_file_siglevel"] in LOCAL_SIGLEVELS, "local_file_siglevel")
    ignore = lista_str(s["ignore_pkg"], "ignore_pkg")
    # IgnorePkg no kernel rodin travaria o upgrade em silencio; fora da
    # allowlist (ex.: linux-rodin) tambem reprova.
    exige(set(ignore) <= IGNORE_PERMITIDOS, "ignore_pkg_fora_allowlist")
    hold = lista_str(s["hold_pkg"], "hold_pkg")
    exige(set(hold) == HOLD_PERMITIDOS, "hold_pkg")
    exige(s["check_space"] is True, "check_space")
    exige(s["db_lock_presente"] is False, "db_lock_presente")
    exige(s["partial_upgrade"] is False, "partial_upgrade")
    exige(eh_int(s["keyring_idade_dias"], 0, 180), "keyring_idade_dias")
    exige(eh_int(s["keyring_revogacoes_pendentes"], 0, 0),
          "keyring_revogacoes_pendentes")
    criticos = lista_str(s["criticos_instalados"], "criticos_instalados")
    exige(CRITICOS <= set(criticos), "criticos_instalados_faltando")
    exige(isinstance(s["pacman_conf_sha256"], str)
          and SHA_RE.match(s["pacman_conf_sha256"]), "pacman_conf_sha256")

    # --- transacao ---
    t = e["transacao"]
    chaves(t, TRANSACAO, "transacao_chaves")
    exige(t["tipo"] in TIPOS, "tipo")
    exige(t["dependencias_resolvidas"] is True, "dependencias_resolvidas")
    exige(t["conflitos_nao_resolvidos"] == [], "conflitos_nao_resolvidos")
    exige(t["file_conflicts"] == [], "file_conflicts")

    alvos = t["alvos"]
    exige(isinstance(alvos, list) and 1 <= len(alvos) <= 4, "alvos_qtd")
    nomes = []
    parsed = {}
    total_kib = 0
    for a in alvos:
        chaves(a, ALVO, "alvo_chaves")
        nome = a["pkgname"]
        exige(nome in ALVOS_PERMITIDOS, "alvo_fora_allowlist")
        nomes.append(nome)
        atual = parse_versao(a["versao_atual"], "versao_atual")
        alvo = parse_versao(a["versao_alvo"], "versao_alvo")
        parsed[nome] = (atual, alvo)
        c = cmp_versao(alvo, atual)
        esperado = {"upgrade-declarado": 1, "downgrade-declarado": -1,
                    "reinstalacao-declarada": 0}[t["tipo"]]
        exige(c == esperado, "tipo_versao_inconsistente")
        exige(a["repo"] in REPOS, "repo")
        if nome.startswith("linux-rodin"):
            exige(a["repo"] == "rodin-local-declarado", "repo_kernel")
            exige(alvo[3].startswith("7.3"), "alvo_kernel_nao_73")
        exige(isinstance(a["sha256"], str) and SHA_RE.match(a["sha256"]),
              "alvo_sha256")
        exige(a["assinatura"] == "valida", "assinatura")
        exige(eh_int(a["tamanho_kib"], 1, 2 * 1024 * 1024), "tamanho_kib")
        total_kib += a["tamanho_kib"]
    exige(nomes == sorted(nomes), "alvos_nao_canonicos")
    exige(len(nomes) == len(set(nomes)), "alvo_duplicado")
    exige("linux-rodin" in parsed, "sem_linux_rodin")
    if "linux-rodin-headers" in parsed:
        k_atual, k_alvo = parsed["linux-rodin"]
        h_atual, h_alvo = parsed["linux-rodin-headers"]
        exige(h_atual == k_atual and h_alvo == k_alvo,
              "headers_versao_diverge_kernel")
    shas = [a["sha256"] for a in alvos]
    exige(len(shas) == len(set(shas)), "alvo_sha_duplicado")

    # --- hooks ALPM ---
    hooks = t["hooks"]
    exige(isinstance(hooks, list) and len(hooks) == len(HOOKS_ESPERADOS),
          "hooks_qtd")
    vistos = []
    for h in hooks:
        chaves(h, HOOK, "hook_chaves")
        exige(h["nome"] in HOOKS_ESPERADOS, "hook_fora_allowlist")
        fase, ordem = HOOKS_ESPERADOS[h["nome"]]
        exige(h["fase"] == fase, "hook_fase")
        exige(type(h["ordem"]) is int and h["ordem"] == ordem, "hook_ordem")
        disparos = h["dispara_em"]
        exige(isinstance(disparos, list) and disparos
              and all(d in DISPAROS for d in disparos), "hook_dispara_em")
        exige(disparos == [d for d in DISPAROS if d in disparos]
              and len(disparos) == len(set(disparos)),
              "hook_dispara_em_nao_canonico")
        if h["nome"] == "90-mkinitcpio-install.hook":
            exige({"Install", "Upgrade"} <= set(disparos),
                  "hook_install_sem_upgrade")
        vistos.append(h["ordem"])
    exige(vistos == sorted(vistos) and len(set(vistos)) == len(vistos),
          "hooks_fora_de_ordem")

    # --- protecao do kernel em execucao ---
    g = e["kernel_guard"]
    chaves(g, GUARD, "kernel_guard_chaves")
    rodando = parse_versao(g["versao_rodando"], "versao_rodando")
    guard_alvo = parse_versao(g["versao_alvo"], "guard_versao_alvo")
    exige(guard_alvo == parsed["linux-rodin"][1], "guard_alvo_diverge")
    exige(cmp_versao(rodando, guard_alvo) != 0, "rodando_igual_alvo")
    exige(g["remove_modulos_rodando"] is False, "remove_modulos_rodando")
    exige(g["altera_boot_entry"] is False, "altera_boot_entry")
    exige(g["regenera_initramfs_declarado"] is True,
          "regenera_initramfs_declarado")
    exige(g["preset_presente"] is True, "preset_presente")

    # --- rollback por cache ---
    r = e["rollback"]
    chaves(r, ROLLBACK, "rollback_chaves")
    exige(r["cache_anterior_presente"] is True, "cache_anterior_presente")
    exige(isinstance(r["cache_anterior_sha256"], str)
          and SHA_RE.match(r["cache_anterior_sha256"]),
          "cache_anterior_sha256")
    exige(r["cache_anterior_sha256"] not in shas, "cache_sha_igual_alvo")
    exige(eh_int(r["pacotes_no_cache"], 2, 10000), "pacotes_no_cache")
    exige(r["downgrade_exige_cache"] is True, "downgrade_exige_cache")

    # --- arquivos de configuracao (.pacnew/.pacsave) ---
    configs = e["config_files"]
    exige(isinstance(configs, list) and 1 <= len(configs) <= 16,
          "config_files_qtd")
    paths = []
    for c in configs:
        chaves(c, CONFIG, "config_chaves")
        exige(isinstance(c["path"], str) and PATH_RE.match(c["path"])
              and ".." not in c["path"] and "//" not in c["path"],
              "config_path")
        exige(c["estado"] in ESTADOS_CONFIG, "config_estado")
        exige(c["merge_pendente"] is False, "config_merge_pendente")
        paths.append(c["path"])
    exige(paths == sorted(paths), "config_nao_canonica")
    exige(len(paths) == len(set(paths)), "config_duplicada")
    exige("/etc/mkinitcpio.d/linux-rodin.preset" in paths,
          "config_sem_preset")

    # --- espaco: livre cobre necessario; necessario cobre alvos+margem ---
    esp = e["espaco"]
    chaves(esp, ESPACO, "espaco_chaves")
    exige(eh_int(esp["livre_mib"], 0, 10**7), "livre_mib")
    exige(eh_int(esp["necessario_mib"], 1, 10**7), "necessario_mib")
    minimo = (total_kib + 1023) // 1024 + 512  # alvos + margem initramfs
    exige(esp["necessario_mib"] >= minimo, "necessario_subestimado")
    exige(esp["livre_mib"] >= esp["necessario_mib"], "espaco_insuficiente")
    return True


def main(argv):
    if len(argv) != 2:
        print("uso: w3_73_pac3_checker.py <transacao.json|fixture.json>",
              file=sys.stderr)
        return 2
    try:
        with open(argv[1], encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL_CLOSED leitura: {exc}")
        return 1
    entrada = doc.get("entrada", doc) if isinstance(doc, dict) else doc
    try:
        auditar(entrada)
    except Falha as f:
        if f.codigo.startswith("RECUSADO"):
            print(f"RECUSADO_NUNCA_EXECUTAR {f.codigo} NAO-FLASHABLE")
            return 2
        print(f"FAIL_CLOSED {f.codigo} NAO-FLASHABLE")
        return 1
    print("PASS_OFFLINE_NAO_FLASHABLE w3-73-pac3 hw=0%")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
