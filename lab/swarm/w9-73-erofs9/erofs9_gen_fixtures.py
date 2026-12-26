#!/usr/bin/env python3
"""Gera fixtures sinteticas w9-73-erofs9 (hashes de rotulo, sem HW).
Uso: --check (confere vereditos) ou sem args (regrava fixtures/)."""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from erofs9_checker import GATE_IDS, check  # noqa: E402

H64 = "a" * 64
H128 = "b" * 128


def base(estado="declarado"):
    m = {"schema": "w9-73-erofs9/v1", "kernel": "7.3", "device": "rodin",
         "soc": "MT6899", "nao_flashable": True, "hw_percent": 0,
         "authorizes": False, "executes_hardware": False,
         "estado": estado, "rootfs": None, "overlay": None,
         "integridade": None, "escrita_ufs": None,
         "gates": [{"id": g, "estado": "blocked"} for g in GATE_IDS]}
    if estado == "declarado":
        m["rootfs"] = {"tipo": "erofs", "modo": "ro", "compressao": "lz4hc",
                       "tamanho_bytes": 2 * 1024 ** 3, "sha256": H64,
                       "somente_leitura_nativo": True, "journal": False,
                       "reparo_com_escrita": False}
        m["overlay"] = {"tipo": "overlayfs", "lower": "erofs-ro",
                        "upper": "tmpfs", "work": "tmpfs",
                        "persistente": False,
                        "tamanho_tmpfs_bytes": 1024 ** 3,
                        "dirs_writable": ["/etc", "/var", "/home"]}
        m["integridade"] = {"fs_verity": True, "dm_verity": False,
                            "hash_algo": "sha256", "root_hash": H64,
                            "assinatura_exigida": True,
                            "modo_verificacao": "enforcing",
                            "em_falha": "io-error"}
        m["escrita_ufs"] = {"writes": 0, "trim": False, "discard": False,
                            "journal_em_ufs": False, "swap_em_ufs": False,
                            "overlay_em_ufs": False,
                            "pacman_direto_no_rootfs": False,
                            "atualizacao": "nova-imagem-fora-de-escopo"}
        for g in m["gates"][:4]:
            g["estado"] = "pass-offline"
    return m


def fixtures():
    f = {}
    f["pass_null_honesto"] = base("desconhecido")
    f["pass_fs_verity_sintetico"] = base()
    m = base(); m["integridade"].update(fs_verity=False, dm_verity=True,
                                        em_falha="restart")
    f["pass_dm_verity_sintetico"] = m
    m = base(); m["integridade"].update(dm_verity=True, hash_algo="sha512",
                                        root_hash=H128)
    m["rootfs"]["compressao"] = "zstd"
    f["pass_ambos_sha512_sintetico"] = m

    def mut(nome, fn, estado="declarado"):
        m = base(estado); fn(m); f[nome] = m

    mut("fail_authorizes", lambda m: m.update(authorizes=True))
    mut("fail_authorizes_zero", lambda m: m.update(authorizes=0))
    mut("fail_nao_flashable_false", lambda m: m.update(nao_flashable=False))
    mut("fail_hw_um", lambda m: m.update(hw_percent=1))
    mut("fail_hw_float", lambda m: m.update(hw_percent=0.0))
    mut("fail_rootfs_rw", lambda m: m["rootfs"].update(modo="rw"))
    mut("fail_rootfs_ext4", lambda m: m["rootfs"].update(tipo="ext4"))
    mut("fail_rootfs_journal", lambda m: m["rootfs"].update(journal=True))
    mut("fail_compressao", lambda m: m["rootfs"].update(compressao="brotli"))
    mut("fail_sha_curto", lambda m: m["rootfs"].update(sha256="abc"))
    mut("fail_overlay_upper_f2fs", lambda m: m["overlay"].update(upper="f2fs"))
    mut("fail_overlay_persistente",
        lambda m: m["overlay"].update(persistente=True))
    mut("fail_usr_writable", lambda m: m["overlay"].update(
        dirs_writable=["/etc", "/var", "/usr"]))
    mut("fail_sem_var_writable", lambda m: m["overlay"].update(
        dirs_writable=["/etc", "/home"]))
    mut("fail_tmpfs_gigante", lambda m: m["overlay"].update(
        tamanho_tmpfs_bytes=64 * 1024 ** 3))
    mut("fail_sem_verity", lambda m: m["integridade"].update(fs_verity=False))
    mut("fail_root_hash_algo", lambda m: m["integridade"].update(
        hash_algo="sha512"))  # root_hash segue 64hex
    mut("fail_modo_logging", lambda m: m["integridade"].update(
        modo_verificacao="logging"))
    mut("fail_em_falha_permitir", lambda m: m["integridade"].update(
        em_falha="permitir"))
    mut("fail_sem_assinatura", lambda m: m["integridade"].update(
        assinatura_exigida=False))
    mut("fail_writes_ufs", lambda m: m["escrita_ufs"].update(writes=1))
    mut("fail_trim_ufs", lambda m: m["escrita_ufs"].update(trim=True))
    mut("fail_swap_ufs", lambda m: m["escrita_ufs"].update(swap_em_ufs=True))
    mut("fail_pacman_direto", lambda m: m["escrita_ufs"].update(
        pacman_direto_no_rootfs=True))
    mut("fail_gate_g4_pass", lambda m: m["gates"][4].update(
        estado="pass-offline"))
    mut("fail_gate_ordem", lambda m: m["gates"].reverse())
    mut("fail_null_com_dado", lambda m: m.update(
        rootfs=base()["rootfs"]), estado="desconhecido")
    mut("fail_chave_extra", lambda m: m.update(extra=1))
    mut("fail_token_perigoso", lambda m: m["rootfs"].update(
        compressao="fastboot"))
    return f


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    fx = fixtures()
    if "--check" in sys.argv:
        bad = 0
        for nome, m in sorted(fx.items()):
            rc, erros = check(copy.deepcopy(m))
            esperado = 0 if nome.startswith("pass_") else 1
            ok = (rc == 0) == (esperado == 0)
            bad += not ok
            print(f"{'OK ' if ok else 'BAD'} {nome} rc={rc} {erros}")
        print(f"{len(fx)} fixtures, {bad} divergencias")
        return 1 if bad else 0
    out = os.path.join(here, "fixtures")
    os.makedirs(out, exist_ok=True)
    for nome, m in fx.items():
        with open(os.path.join(out, nome + ".json"), "w",
                  encoding="utf-8") as fh:
            json.dump(m, fh, indent=2, ensure_ascii=False)
            fh.write("\n")
    with open(os.path.join(here, "manifest.json"), "w",
              encoding="utf-8") as fh:
        json.dump(base("desconhecido"), fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"{len(fx)} fixtures gravadas")
    return 0


if __name__ == "__main__":
    sys.exit(main())
