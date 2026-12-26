#!/usr/bin/env python3
"""w9-73-erofs9: contrato offline rootfs EROFS ro + overlay tmpfs +
integridade fs-verity/dm-verity, zero escrita UFS (rodin/MT6899, 7.3).

NAO-FLASHABLE, HW=0, authorizes=false. Nada aqui monta, formata,
habilita verity, abre dispositivo ou escreve em UFS: so audita um
manifesto JSON declarado. Fail-closed: chave exata, bool != int.
rc: 0 PASS, 1 FAIL, 2 RECUSADO_NUNCA_EXECUTAR / entrada ilegivel.
"""
import json
import re
import sys

TOP = {"schema", "kernel", "device", "soc", "nao_flashable",
       "hw_percent", "authorizes", "executes_hardware", "estado",
       "rootfs", "overlay", "integridade", "escrita_ufs", "gates"}
ROOTFS = {"tipo", "modo", "compressao", "tamanho_bytes", "sha256",
          "somente_leitura_nativo", "journal", "reparo_com_escrita"}
OVERLAY = {"tipo", "lower", "upper", "work", "persistente",
           "tamanho_tmpfs_bytes", "dirs_writable"}
INTEGRIDADE = {"fs_verity", "dm_verity", "hash_algo", "root_hash",
               "assinatura_exigida", "modo_verificacao", "em_falha"}
ESCRITA = {"writes", "trim", "discard", "journal_em_ufs",
           "swap_em_ufs", "overlay_em_ufs", "pacman_direto_no_rootfs",
           "atualizacao"}
GATE_IDS = ["G0-rootfs-erofs-ro", "G1-overlay-tmpfs",
            "G2-integridade-verity", "G3-zero-escrita-ufs",
            "G4-flash-autorizacao"]
COMPRESSAO = {"lz4", "lz4hc", "lzma", "zstd", "nenhuma"}
DIRS_OK = {"/etc", "/var", "/home", "/root"}
DIRS_EXIGIDOS = {"/etc", "/var"}
TMPFS_MAX = 4 * 1024 ** 3
HEX = re.compile(r"^[0-9a-f]+$")
IP = re.compile(r"\b\d{1,3}(?:\.\d{1,3}){3}\b")
PERIGOSOS = ("fastboot", "mkfs", "dd if=", "/dev/block", "remount,rw",
             "mount -o rw", "blkdiscard", "fstrim", "veritysetup format",
             "dmsetup create", "reboot")
SEGREDOS = {"content", "base64", "password", "senha", "token",
            "private_key", "chave_privada", "rpmb_key", "auth_key",
            "serial"}


def _bool(v):
    return type(v) is bool


def _int(v):
    return type(v) is int


def _scan(obj, erros, recusar):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in SEGREDOS:
                erros.append(f"chave de segredo/conteudo: {k}")
            _scan(v, erros, recusar)
    elif isinstance(obj, list):
        for v in obj:
            _scan(v, erros, recusar)
    elif isinstance(obj, str):
        low = obj.lower()
        # "nao_flashable" e nome de campo, nao string; valores com
        # token perigoso recusam. Excecao: nenhum valor legitimo os usa.
        for tok in PERIGOSOS:
            if tok in low:
                recusar.append(f"token perigoso: {tok}")
        if IP.search(obj):
            erros.append("IP literal proibido")
        if obj.startswith(("/home/", "~/")) or "/home/" in obj:
            erros.append("caminho de home proibido")
        if obj.endswith(".pyc"):
            erros.append(".pyc proibido")


def _exatas(obj, esperado, nome, erros):
    if not isinstance(obj, dict):
        erros.append(f"{nome}: nao e objeto")
        return False
    if set(obj) != esperado:
        erros.append(f"{nome}: chaves {sorted(set(obj) ^ esperado)}")
        return False
    return True


def check(m):
    """Retorna (rc, erros)."""
    erros, recusar = [], []
    if not isinstance(m, dict):
        return 1, ["topo nao e objeto"]
    _scan(m, erros, recusar)
    if recusar:
        return 2, recusar + erros
    if not _exatas(m, TOP, "topo", erros):
        return 1, erros
    if m["schema"] != "w9-73-erofs9/v1":
        erros.append("schema")
    if m["kernel"] != "7.3" or m["device"] != "rodin" or m["soc"] != "MT6899":
        erros.append("identidade kernel/device/soc")
    if m["nao_flashable"] is not True:
        erros.append("nao_flashable deve ser true exato")
    if not _int(m["hw_percent"]) or m["hw_percent"] != 0:
        erros.append("hw_percent deve ser inteiro 0")
    if m["authorizes"] is not False or m["executes_hardware"] is not False:
        erros.append("authorizes/executes_hardware devem ser false exato")
    estado = m["estado"]
    if estado not in ("desconhecido", "declarado"):
        erros.append("estado invalido")
        return 1, erros

    # Gates: ordem fixa, G4 sempre blocked.
    gates = m["gates"]
    if not isinstance(gates, list) or len(gates) != len(GATE_IDS):
        erros.append("gates: quantidade")
        gates = []
    for i, g in enumerate(gates):
        if not _exatas(g, {"id", "estado"}, f"gate[{i}]", erros):
            continue
        if g["id"] != GATE_IDS[i]:
            erros.append(f"gate[{i}]: id/ordem")
        esperado = "blocked" if i == 4 or estado == "desconhecido" \
            else "pass-offline"
        if g["estado"] != esperado:
            erros.append(f"gate[{i}]: estado deve ser {esperado}")

    blocos = ("rootfs", "overlay", "integridade", "escrita_ufs")
    if estado == "desconhecido":
        for b in blocos:
            if m[b] is not None:
                erros.append(f"{b}: desconhecido exige null (sem afirmar)")
        return (0 if not erros else 1), erros

    r = m["rootfs"]
    if _exatas(r, ROOTFS, "rootfs", erros):
        if r["tipo"] != "erofs":
            erros.append("rootfs.tipo deve ser erofs")
        if r["modo"] != "ro":
            erros.append("rootfs.modo deve ser ro")
        if r["compressao"] not in COMPRESSAO:
            erros.append("rootfs.compressao invalida")
        if not _int(r["tamanho_bytes"]) or r["tamanho_bytes"] <= 0:
            erros.append("rootfs.tamanho_bytes > 0")
        if not (isinstance(r["sha256"], str) and len(r["sha256"]) == 64
                and HEX.match(r["sha256"])):
            erros.append("rootfs.sha256 64hex minusculo")
        if r["somente_leitura_nativo"] is not True:
            erros.append("EROFS e somente-leitura nativo: declarar true")
        if r["journal"] is not False:
            erros.append("EROFS nao tem journal")
        if r["reparo_com_escrita"] is not False:
            erros.append("reparo com escrita no rootfs proibido")

    o = m["overlay"]
    if _exatas(o, OVERLAY, "overlay", erros):
        if o["tipo"] != "overlayfs" or o["lower"] != "erofs-ro":
            erros.append("overlay lower deve ser erofs-ro")
        if o["upper"] != "tmpfs" or o["work"] != "tmpfs":
            erros.append("overlay upper/work devem ser tmpfs (nunca UFS)")
        if o["persistente"] is not False:
            erros.append("overlay tmpfs nao e persistente")
        if not _int(o["tamanho_tmpfs_bytes"]) or not (
                0 < o["tamanho_tmpfs_bytes"] <= TMPFS_MAX):
            erros.append("tamanho_tmpfs_bytes fora de (0, 4GiB]")
        d = o["dirs_writable"]
        if not isinstance(d, list) or len(d) != len(set(d)) \
                or not set(d) <= DIRS_OK or not DIRS_EXIGIDOS <= set(d):
            erros.append("dirs_writable: subconjunto de /etc,/var,/home,"
                         "/root contendo /etc e /var (/usr,/boot nunca)")

    i = m["integridade"]
    if _exatas(i, INTEGRIDADE, "integridade", erros):
        if not _bool(i["fs_verity"]) or not _bool(i["dm_verity"]):
            erros.append("fs_verity/dm_verity bool exato")
        elif not (i["fs_verity"] or i["dm_verity"]):
            erros.append("integridade exige fs-verity e/ou dm-verity")
        if i["hash_algo"] not in ("sha256", "sha512"):
            erros.append("hash_algo sha256/sha512")
        else:
            n = 64 if i["hash_algo"] == "sha256" else 128
            if not (isinstance(i["root_hash"], str)
                    and len(i["root_hash"]) == n
                    and HEX.match(i["root_hash"])):
                erros.append(f"root_hash deve ter {n}hex p/ {i['hash_algo']}")
        if i["assinatura_exigida"] is not True:
            erros.append("assinatura_exigida deve ser true")
        if i["modo_verificacao"] != "enforcing":
            erros.append("modo_verificacao deve ser enforcing (nao logging)")
        if i["em_falha"] not in ("io-error", "restart", "panic"):
            erros.append("em_falha fail-closed: io-error/restart/panic")

    e = m["escrita_ufs"]
    if _exatas(e, ESCRITA, "escrita_ufs", erros):
        if not _int(e["writes"]) or e["writes"] != 0:
            erros.append("escrita_ufs.writes deve ser inteiro 0")
        for k in ("trim", "discard", "journal_em_ufs", "swap_em_ufs",
                  "overlay_em_ufs", "pacman_direto_no_rootfs"):
            if e[k] is not False:
                erros.append(f"escrita_ufs.{k} deve ser false exato")
        if e["atualizacao"] != "nova-imagem-fora-de-escopo":
            erros.append("atualizacao so via nova imagem, fora de escopo")
    return (0 if not erros else 1), erros


def main(argv):
    if len(argv) < 2:
        print("uso: erofs9_checker.py <manifesto.json> [...]")
        return 2
    rc = 0
    for path in argv[1:]:
        try:
            with open(path, encoding="utf-8") as fh:
                m = json.load(fh)
        except Exception as exc:  # ilegivel = fail-closed
            print(f"FAIL(rc2) {path}: {exc}")
            rc = max(rc, 2)
            continue
        r, erros = check(m)
        print(f"{'PASS' if r == 0 else 'FAIL'} {path}"
              + ("" if not erros else ": " + "; ".join(erros)))
        rc = max(rc, r)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
