#!/usr/bin/env python3
"""w1-73-pac: checker offline de manifesto pacman/Arch do kernel 7.3 rodin.

NAO-FLASHABLE, HW=0%. Audita um manifesto DECLARADO (JSON) de pacote
Arch (estilo PKGBUILD/.SRCINFO) para um futuro linux-rodin 7.3/aarch64:
identidade, versao, arch, licenca, depends/makedepends, provides/
conflicts, sources+sha256sums, backup/options/install/hooks, DTBs e
artefatos instalados. Nao executa pacman/makepkg/mkinitcpio, nao le
/etc/pacman.conf nem o banco local, nao instala/remove nada, nao toca
hardware/UFS/boot. Convencoes de caminho sao declaradas no doc da lane,
nao sao captura de HW nem de um PKGBUILD real existente.

Fail-closed: schema estrito (chaves exatas em todo nivel, bool nao e
int, listas sem duplicado/vazio), qualquer desvio = FAIL_CLOSED (rc1).
Pedido de executar/flashar ou token de comando perigoso em qualquer
string = RECUSADO_NUNCA_EXECUTAR (rc2), antes de qualquer outra regra.
"""
import argparse
import json
import re
import sys

SCHEMA = "w1-73-pac/manifesto-v1"
BLOCKING = ["external_anchor", "real_pkgbuild_review",
            "hw_boot_one_block_rollback", "deivison_explicit_ok"]
TOP_KEYS = {"schema", "nao_flashable", "hw_percent", "executar",
            "authorizes_flash", "gate_real_closed", "operacao",
            "pacote", "srcinfo", "kernel", "artefatos"}
PACOTE_KEYS = {"pkgname", "pkgver", "pkgrel", "epoch", "arch", "license",
               "depends", "makedepends", "provides", "conflicts",
               "replaces", "backup", "options", "source", "sha256sums",
               "install", "hooks"}
SRCINFO_KEYS = {"pkgbase", "pkgname", "pkgver", "pkgrel", "epoch", "arch"}
KERNEL_KEYS = {"versao", "localversion", "config_sha256", "dtbs",
               "modules_dir", "imagem"}
ARTEFATO_KEYS = {"path", "tipo", "sha256", "modo"}

PKGNAME_OK = {"linux-rodin", "linux-rodin-headers"}
LICENSE_OK = {"GPL-2.0-only", "GPL-2.0-or-later"}
DEPENDS_OK = {"coreutils", "kmod", "mkinitcpio"}
DEPENDS_OBRIG = {"kmod", "mkinitcpio"}
MAKEDEPENDS_OK = {"bc", "cpio", "dtc", "pahole", "python", "rsync"}
BACKUP_OK = {"etc/mkinitcpio.d/linux-rodin.preset"}
OPTIONS_OK = {"!strip", "!debug"}
HOOKS_OK = {"90-linux-rodin.hook"}
TIPOS_OK = {"kernel", "dtb", "modulos", "preset", "doc"}
PREFIXOS_OK = ("/boot/", "/usr/lib/modules/", "/usr/share/doc/",
               "/etc/mkinitcpio.d/")
# Tokens que transformam auditoria em execucao: recusa dura (rc2).
# NB: "flash" sozinho nao entra: chaves legitimas nao_flashable/
# authorizes_flash o contem; intencao de flash e o campo booleano.
PERIGOSOS = ("pacman -s", "-syu", "makepkg", "fastboot", "dd if=",
             "/dev/block", "flashar", "reboot", "mkfs", "pacman -r",
             "pacman -u", "alpm", "scriptlet:")
RE_PKGVER = re.compile(r"^7\.3(\.\d+)?$")
RE_NOME = re.compile(r"^[a-z0-9][a-z0-9@._+-]*$")
RE_SHA = re.compile(r"^[0-9a-f]{64}$")
RE_MODO = re.compile(r"^0[0-7]{3}$")
RE_DTB = re.compile(r"^[a-z0-9][a-z0-9._-]*\.dtb$")
RE_GITPIN = re.compile(r"#commit=[0-9a-f]{40}$")
SHELL_META = set(";|&$`\\'\"<>\n\r\t ")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def is_str(v):
    return isinstance(v, str) and bool(v.strip())


def _scan_perigoso(obj):
    if isinstance(obj, str):
        low = obj.lower()
        return any(t in low for t in PERIGOSOS)
    if isinstance(obj, list):
        return any(_scan_perigoso(x) for x in obj)
    if isinstance(obj, dict):
        return any(_scan_perigoso(k) or _scan_perigoso(v)
                   for k, v in obj.items())
    return False


def _lista_str(v):
    return (isinstance(v, list) and all(is_str(x) for x in v)
            and len(set(v)) == len(v))


def avaliar(doc):
    """Retorna (rc, veredito, [codigos ordenados]). Nunca executa nada."""
    if not isinstance(doc, dict):
        return 1, "FAIL_CLOSED", ["doc_nao_objeto"]
    # Recusa dura primeiro: intencao de executar/flashar nao se audita.
    if (doc.get("executar") is True or doc.get("authorizes_flash") is True
            or doc.get("nao_flashable") is False
            or doc.get("operacao") not in (None, "auditar")):
        return 2, "RECUSADO_NUNCA_EXECUTAR", ["intencao_executar"]
    if _scan_perigoso(doc):
        return 2, "RECUSADO_NUNCA_EXECUTAR", ["token_perigoso"]

    e = []
    if set(doc) != TOP_KEYS:
        e.append("chaves_topo")
    if doc.get("schema") != SCHEMA:
        e.append("schema")
    if doc.get("nao_flashable") is not True:
        e.append("nao_flashable")
    if doc.get("hw_percent") != 0 or not is_int(doc.get("hw_percent")):
        e.append("hw_percent")
    if doc.get("executar") is not False:
        e.append("executar")
    if doc.get("authorizes_flash") is not False:
        e.append("authorizes_flash")
    if doc.get("gate_real_closed") is not True:
        e.append("gate_real_closed")
    if doc.get("operacao") != "auditar":
        e.append("operacao")

    pac = doc.get("pacote")
    if not isinstance(pac, dict) or set(pac) != PACOTE_KEYS:
        return 1, "FAIL_CLOSED", sorted(set(e + ["pacote_chaves"]))
    src = doc.get("srcinfo")
    if not isinstance(src, dict) or set(src) != SRCINFO_KEYS:
        e.append("srcinfo_chaves")
        src = {}
    ker = doc.get("kernel")
    if not isinstance(ker, dict) or set(ker) != KERNEL_KEYS:
        e.append("kernel_chaves")
        ker = {}
    arts = doc.get("artefatos")
    if not isinstance(arts, list) or not arts:
        e.append("artefatos_vazio")
        arts = []

    # --- identidade / versao -------------------------------------------
    if pac.get("pkgname") not in PKGNAME_OK:
        e.append("pkgname")
    if not is_str(pac.get("pkgver")) or not RE_PKGVER.match(pac["pkgver"]):
        e.append("pkgver_nao_73")
    if not is_int(pac.get("pkgrel")) or not 1 <= pac["pkgrel"] <= 99:
        e.append("pkgrel")
    if not is_int(pac.get("epoch")) or pac["epoch"] < 0:
        e.append("epoch")
    if pac.get("arch") != ["aarch64"]:
        e.append("arch_nao_aarch64_exato")
    # .SRCINFO tem de espelhar o PKGBUILD declarado, campo a campo.
    if src:
        if src.get("pkgbase") != "linux-rodin":
            e.append("srcinfo_pkgbase")
        for campo in ("pkgname", "pkgver", "pkgrel", "epoch", "arch"):
            if src.get(campo) != pac.get(campo):
                e.append("srcinfo_diverge_" + campo)

    # --- licenca / dependencias ----------------------------------------
    if (not _lista_str(pac.get("license")) or not pac["license"]
            or not set(pac["license"]) <= LICENSE_OK):
        e.append("license")
    for campo, ok in (("depends", DEPENDS_OK),
                      ("makedepends", MAKEDEPENDS_OK)):
        v = pac.get(campo)
        if not _lista_str(v) or not set(v) <= ok:
            e.append(campo + "_fora_allowlist")
        elif any(not RE_NOME.match(x) for x in v):
            e.append(campo + "_nome")
    if _lista_str(pac.get("depends")) and not (
            DEPENDS_OBRIG <= set(pac["depends"])):
        e.append("depends_obrigatorios")
    # provides/conflicts de kernel: sem replaces (replaces silencioso
    # trocaria o kernel do sistema num -Syu futuro; aqui nem audita).
    pkgver = pac.get("pkgver") if is_str(pac.get("pkgver")) else ""
    if pac.get("provides") != ["linux=" + pkgver]:
        e.append("provides_linux")
    if pac.get("conflicts") != ["linux"]:
        e.append("conflicts_linux")
    if pac.get("replaces") != []:
        e.append("replaces_nao_vazio")

    # --- sources / checksums -------------------------------------------
    fonte, somas = pac.get("source"), pac.get("sha256sums")
    if not _lista_str(fonte) or not fonte:
        e.append("source_vazio")
        fonte = []
    for s in fonte if isinstance(fonte, list) else []:
        if SHELL_META & set(s):
            e.append("source_shell_meta")
        if s.startswith("http://"):
            e.append("source_http_claro")
        elif s.startswith("git+"):
            if not RE_GITPIN.search(s):
                e.append("source_git_sem_pin")
        elif "://" in s and not s.startswith("https://"):
            e.append("source_esquema")
        if ".." in s.split("/"):
            e.append("source_traversal")
    if (not isinstance(somas, list) or len(somas) != len(fonte)
            or any(not is_str(x) or not RE_SHA.match(x) for x in somas)):
        e.append("sha256sums")  # SKIP/maiuscula/curta: tudo cai aqui

    # --- backup / options / install / hooks ----------------------------
    if not _lista_str(pac.get("backup")) or not (
            set(pac["backup"]) <= BACKUP_OK):
        e.append("backup")
    if (not _lista_str(pac.get("options"))
            or not set(pac["options"]) <= OPTIONS_OK
            or "!strip" not in pac["options"]):
        e.append("options_strip")
    if pac.get("install") not in (None, "linux-rodin.install"):
        e.append("install_desconhecido")
    if not _lista_str(pac.get("hooks")) or not (
            set(pac["hooks"]) <= HOOKS_OK):
        e.append("hooks_fora_allowlist")

    # --- kernel declarado ----------------------------------------------
    versao = ker.get("versao")
    if not is_str(versao) or not versao.startswith(pkgver or "\0"):
        e.append("kernel_versao_diverge_pkgver")
    if ker.get("localversion") != "-rodin":
        e.append("localversion")
    if not is_str(ker.get("config_sha256")) or not RE_SHA.match(
            ker.get("config_sha256") or ""):
        e.append("config_sha256")
    dtbs = ker.get("dtbs")
    if (not _lista_str(dtbs) or not dtbs
            or any(not RE_DTB.match(x) for x in dtbs)
            or not any("rodin" in x for x in dtbs)):
        e.append("dtbs")
        dtbs = dtbs if _lista_str(dtbs) else []
    esperado_mod = ("/usr/lib/modules/" + versao + "-rodin"
                    if is_str(versao) else None)
    if ker.get("modules_dir") != esperado_mod:
        e.append("modules_dir")
    if ker.get("imagem") != "vmlinuz-linux-rodin":
        e.append("imagem")

    # --- artefatos instalados ------------------------------------------
    paths, tipos = [], []
    for a in arts:
        if not isinstance(a, dict) or set(a) != ARTEFATO_KEYS:
            e.append("artefato_chaves")
            continue
        p, t = a.get("path"), a.get("tipo")
        paths.append(p)
        tipos.append(t)
        if not is_str(p) or not p.startswith(PREFIXOS_OK) \
                or ".." in p.split("/") or SHELL_META & set(p):
            e.append("artefato_path")
        if t not in TIPOS_OK:
            e.append("artefato_tipo")
        if not is_str(a.get("sha256")) or not RE_SHA.match(a["sha256"]):
            e.append("artefato_sha256")
        if not is_str(a.get("modo")) or not RE_MODO.match(a["modo"]):
            e.append("artefato_modo")
        elif t in ("kernel", "dtb") and a["modo"] != "0644":
            e.append("artefato_modo_boot")
        if t == "modulos" and esperado_mod and is_str(p) and not (
                p.startswith(esperado_mod + "/")):
            e.append("modulos_fora_modules_dir")
        if t == "kernel" and p != "/boot/vmlinuz-linux-rodin":
            e.append("kernel_path")
    if len(set(map(str, paths))) != len(paths):
        e.append("artefato_duplicado")
    if tipos.count("kernel") != 1:
        e.append("kernel_exatamente_um")
    if "modulos" not in tipos:
        e.append("sem_modulos")
    for d in dtbs:
        if "/boot/dtbs/" + d not in paths:
            e.append("dtb_sem_artefato")
    if any(t == "dtb" and is_str(p)
           and p.rsplit("/", 1)[-1] not in dtbs
           for p, t in zip(paths, tipos)):
        e.append("artefato_dtb_nao_declarado")

    if e:
        return 1, "FAIL_CLOSED", sorted(set(e))
    return 0, "PASS_OFFLINE_NAO_FLASHABLE", []


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("arquivo", help="JSON do manifesto (ou fixture "
                                    "{entrada, esperado})")
    args = ap.parse_args(argv)
    try:
        with open(args.arquivo, encoding="utf-8") as fh:
            doc = json.load(fh)
    except (OSError, ValueError) as exc:
        print(json.dumps({"rc": 1, "veredito": "FAIL_CLOSED",
                          "erros": ["leitura:" + type(exc).__name__]}))
        return 1
    if isinstance(doc, dict) and set(doc) == {"caso", "entrada",
                                              "esperado"}:
        doc = doc["entrada"]
    rc, veredito, erros = avaliar(doc)
    print(json.dumps({"rc": rc, "veredito": veredito, "erros": erros,
                      "nao_flashable": True, "hw_percent": 0,
                      "blocking": BLOCKING}, sort_keys=True))
    return rc


if __name__ == "__main__":
    sys.exit(main())
