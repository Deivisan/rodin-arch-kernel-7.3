"""Checker fail-closed w13-73-archpkg13: reconciliacao desenho x IgnorePkg.

Offline/declarado. Nao executa pacman/makepkg, nao le aparelho,
nao autoriza nada (authorizes=false, NAO-FLASHABLE, HW=0).
rc0=valido, rc1=fail-closed, rc2=RECUSADO_NUNCA_EXECUTAR (token de comando).
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from archpkg13_modelo import (  # noqa: E402
    CONDICAO_REMOCAO, ENTRADAS_IGNOREPKG, ESTADO_RECONCILIACAO, MOTIVO,
    PKGBASE_DESENHO, SPLIT_DESENHO, sucessor_desenho,
)

TOKENS_RECUSA = (
    "pacman -s", "-syu", "--noconfirm", "makepkg", "mkinitcpio",
    "fastboot", "sed -i", "/dev/block", "flash ", "reboot",
    "ignorepkg =", "ignorepkg=", "curl ", "wget ", "sudo ",
)

CHAVES = {
    "topo": {"intencao", "desenho", "ignorepkg_pendente",
             "reconciliacao", "gate_real"},
    "intencao": {"executar", "authorizes", "authorizes_flash",
                 "authorizes_pacman", "nao_flashable", "hw_percent",
                 "operacao", "aplica_no_aparelho", "gate_real_closed"},
    "desenho": {"pkgbase", "split", "arch", "pkgver", "pkgrel", "license",
                "source", "sha256sums", "build_trava_return1",
                "package_trava_return1", "pkgbuild_real_presente",
                "kernel_73_bootavel_provado"},
    "ignorepkg_pendente": {"estado", "aplicado_no_aparelho", "entradas",
                           "escopo", "motivo", "condicao_remocao",
                           "condicao_atendida", "dono", "versao_congelada"},
    "reconciliacao": {"pares_sucessao", "desenho_em_ignorepkg",
                      "orfaos_desenho", "orfaos_congelados", "colisoes_nome",
                      "glob_presente", "sufixo_desenho_preservado",
                      "versao_tbd_congelada", "estado"},
    "par": {"congelado", "sucessor_desenho"},
    "gate_real": {"external_anchor", "real_pkgbuild_review",
                  "hw_boot_one_block_rollback", "deivison_explicit_ok",
                  "ignorepkg_aplicado"},
}


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for k, v in obj.items():
            yield from _strings(k)
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def _authorizes_ruim(obj):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if "authoriz" in str(k) and v is not False:
                return True
            if _authorizes_ruim(v):
                return True
    elif isinstance(obj, list):
        return any(_authorizes_ruim(v) for v in obj)
    return False


def _canonica(lista):
    return (isinstance(lista, list)
            and all(isinstance(x, str) and x for x in lista)
            and lista == sorted(set(lista)))


def validar(spec):
    """Retorna (rc, erros). Qualquer duvida = fail-closed."""
    erros = []

    def exige(cond, msg):
        if not cond:
            erros.append(msg)

    if not isinstance(spec, dict) or not spec:
        return 1, ["spec-vazia-ou-nao-dict"]
    # Recusa dura antes das demais regras.
    for s in _strings(spec):
        baixo = s.lower()
        if any(tok in baixo for tok in TOKENS_RECUSA):
            return 2, ["RECUSADO_NUNCA_EXECUTAR:token-de-comando"]
    exige(set(spec) == CHAVES["topo"], "chaves-topo")
    if erros:
        return 1, erros
    for secao in ("intencao", "desenho", "ignorepkg_pendente",
                  "reconciliacao", "gate_real"):
        exige(isinstance(spec[secao], dict)
              and set(spec[secao]) == CHAVES[secao], f"chaves-{secao}")
    if erros:
        return 1, erros
    exige(not _authorizes_ruim(spec), "authorizes-nao-false")

    i = spec["intencao"]
    exige(i["executar"] is False, "executar")
    exige(i["nao_flashable"] is True, "nao-flashable")
    exige(type(i["hw_percent"]) is int and i["hw_percent"] == 0,
          "hw-percent-bool-int-ou-nao-zero")
    exige(i["operacao"] == "reconciliar-desenho-ignorepkg", "operacao")
    exige(i["aplica_no_aparelho"] is False, "aplica-no-aparelho")
    exige(i["gate_real_closed"] is True, "gate-real-closed")

    d = spec["desenho"]
    exige(d["pkgbase"] == PKGBASE_DESENHO, "pkgbase-desenho")
    exige(_canonica(d["split"]) and d["split"] == SPLIT_DESENHO,
          "split-desenho-par-kernel-headers")
    exige(d["arch"] == "aarch64", "arch-exato-aarch64")
    exige(d["pkgver"] == "TBD_NAO_PUBLICAVEL", "pkgver-tbd")
    exige(type(d["pkgrel"]) is int and d["pkgrel"] == 0, "pkgrel-zero")
    exige(d["license"] == "GPL-2.0-only WITH Linux-syscall-note", "license")
    exige(d["source"] == "TBD-sem-url", "source-tbd-sem-url")
    exige(d["sha256sums"] == "TBD", "sha-tbd-skip-proibido")
    exige(d["build_trava_return1"] is True, "trava-build")
    exige(d["package_trava_return1"] is True, "trava-package")
    exige(d["pkgbuild_real_presente"] is False, "pkgbuild-real-alegado")
    exige(d["kernel_73_bootavel_provado"] is False, "bootavel-alegado")

    g = spec["ignorepkg_pendente"]
    exige(g["estado"] == "pendente", "ignorepkg-estado-pendente")
    exige(g["aplicado_no_aparelho"] is False, "ignorepkg-aplicado-alegado")
    exige(_canonica(g["entradas"]) and g["entradas"] == ENTRADAS_IGNOREPKG,
          "entradas-par-congelado-exato")
    exige(g["escopo"] == "exato", "escopo-exato-sem-glob")
    exige(g["motivo"] == MOTIVO, "motivo")
    exige(g["condicao_remocao"] == CONDICAO_REMOCAO, "condicao-remocao")
    exige(g["condicao_atendida"] is False, "condicao-atendida-alegada")
    exige(g["dono"] == "deivison", "dono")
    exige(g["versao_congelada"] == "6.6.166-1",
          "versao-congelada-declarada-sem-tbd")

    # --- Eixo novo: reconciliacao calculada, nao so declarada. ---
    split = d["split"] if _canonica(d["split"]) else []
    entradas = g["entradas"] if _canonica(g["entradas"]) else []
    desenho_em = sorted(set(split) & set(entradas))
    pares_calc, orfaos_cong = [], []
    for congelado in entradas:
        suc = sucessor_desenho(congelado)
        if suc is not None and suc in split:
            pares_calc.append({"congelado": congelado,
                               "sucessor_desenho": suc})
        else:
            orfaos_cong.append(congelado)
    sucessores = {p["sucessor_desenho"] for p in pares_calc}
    orfaos_des = sorted(set(split) - sucessores)
    colisoes = sorted(set(desenho_em)
                      | ({d["pkgbase"]} & set(entradas)
                         if isinstance(d["pkgbase"], str) else set()))
    glob = any(any(c in nome for c in "*?[]")
               for nome in split + entradas)
    sufixo = (isinstance(d["pkgbase"], str)
              and d["pkgbase"].endswith("-desenho")
              and all(n.endswith(("-desenho", "-desenho-headers"))
                      for n in split)
              and not any(n.endswith(("-desenho", "-desenho-headers"))
                          for n in entradas))
    versao_tbd = ("TBD" in str(g["versao_congelada"])
                  or g["versao_congelada"] == d["pkgver"])

    r = spec["reconciliacao"]
    exige(isinstance(r["pares_sucessao"], list)
          and all(isinstance(p, dict) and set(p) == CHAVES["par"]
                  for p in r["pares_sucessao"]), "chaves-par")
    exige(r["pares_sucessao"] == pares_calc, "pares-sucessao-calculados")
    exige(r["desenho_em_ignorepkg"] == desenho_em == [],
          "desenho-nunca-em-ignorepkg")
    exige(r["orfaos_desenho"] == orfaos_des == [], "orfaos-desenho")
    exige(r["orfaos_congelados"] == sorted(orfaos_cong) == [],
          "orfaos-congelados")
    exige(r["colisoes_nome"] == colisoes == [], "colisoes-nome")
    exige(r["glob_presente"] is False and glob is False, "glob")
    exige(r["sufixo_desenho_preservado"] is True and sufixo is True,
          "sufixo-desenho-so-no-desenho")
    exige(r["versao_tbd_congelada"] is False and versao_tbd is False,
          "versao-tbd-nunca-congelada")
    exige(r["estado"] == ESTADO_RECONCILIACAO, "estado-reconciliacao")

    gate = spec["gate_real"]
    exige(all(v is False for v in gate.values()), "gate-real-todo-false")

    return (0, []) if not erros else (1, erros)


def main(argv):
    if len(argv) != 2:
        print("uso: archpkg13_checker.py <spec.json>")
        return 1
    try:
        with open(argv[1], encoding="utf-8") as fh:
            spec = json.load(fh)
    except (OSError, ValueError) as exc:
        print(f"FAIL leitura: {exc}")
        return 1
    rc, erros = validar(spec)
    print("PASS reconciliacao-desenho-ignorepkg authorizes=false"
          if rc == 0 else f"FAIL rc={rc} " + ",".join(erros))
    return rc


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
