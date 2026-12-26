#!/usr/bin/env python3
"""Gera fixtures w8-73-archpkg8 (delta0: negativa = base + 1 defeito).

Uso: archpkg8_gerador.py [--check]  (sem flag regrava fixtures/)
Sha256 da fixture e sintetico, de rotulo; nao afirma pacman.conf real.
"""
import copy
import hashlib
import json
import sys
from pathlib import Path

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
from archpkg8_checker import validar  # noqa: E402


def _entrada(pacote, tipo, motivo, versao, condicao):
    return {"pacote": pacote, "tipo": tipo, "motivo_codigo": motivo,
            "escopo": "exato", "versao_congelada": versao,
            "revisao_em": "2027-01-25", "expira_em": "2027-03-26",
            "condicao_remocao": condicao, "condicao_atendida": False,
            "dono": "deivison", "authorizes": False}


def base():
    sha = hashlib.sha256(b"archpkg8-pacman-conf-sintetico").hexdigest()
    return {
        "schema": "w8-73-archpkg8/ignorepkg-ledger-v1",
        "data_referencia": "2026-12-26",
        "intencao": {"executar": False, "authorizes": False,
                     "authorizes_flash": False, "nao_flashable": True,
                     "operacao": "auditar", "hw_percent": 0,
                     "gate_real_closed": True, "aplica_no_aparelho": False},
        "aparelho": {"soc": "MT6899", "codename": "rodin", "arch": "aarch64",
                     "kernel_em_execucao": "6.6.166", "kernel_alvo": "7.3",
                     "ignorepkg_aplicado_no_aparelho": False,
                     "estado_ignorepkg": "pendente"},
        "ledger": [
            _entrada("glibc", "HoldPkg", "protecao-remocao-acidental",
                     None, "nunca-sem-ok-explicito"),
            _entrada("pacman", "HoldPkg", "protecao-remocao-acidental",
                     None, "nunca-sem-ok-explicito"),
            _entrada("linux-rodin", "IgnorePkg", "kernel-73-nao-flashable",
                     "6.6.166-1", "kernel-73-bootavel-provado"),
            _entrada("linux-rodin-headers", "IgnorePkg",
                     "kernel-73-nao-flashable", "6.6.166-1",
                     "kernel-73-bootavel-provado"),
        ],
        "observado_declarado": {
            "fonte": "sintetico-declarado", "observado_em": "2026-12-26",
            "pacman_conf_sha256": sha, "ignorepkg": [],
            "holdpkg": ["glibc", "pacman"],
            "siglevel": "Required DatabaseOptional"},
        "deriva_declarada": {
            "pendentes": ["linux-rodin", "linux-rodin-headers"],
            "estado": "pendente-aplicacao", "authorizes": False},
        "gates": {"external_anchor": False, "real_pkgbuild_review": False,
                  "hw_boot_one_block_rollback": False,
                  "deivison_explicit_ok": False},
    }


def _m(fn):
    doc = base()
    fn(doc)
    return doc


def fixtures():
    """nome -> (doc, rc esperado)"""
    f = {"01-valido-sintetico": (base(), 0)}
    neg = {
        "fail-authorizes-true":
            lambda d: d["intencao"].update(authorizes=True),
        "fail-aplica-no-aparelho":
            lambda d: d["intencao"].update(aplica_no_aparelho=True),
        "fail-ignorepkg-aplicado-alegado":
            lambda d: d["aparelho"].update(
                ignorepkg_aplicado_no_aparelho=True,
                estado_ignorepkg="aplicado"),
        "fail-hw-percent-bool":
            lambda d: d["intencao"].update(hw_percent=False),
        "fail-kernel-execucao-73":
            lambda d: d["aparelho"].update(kernel_em_execucao="7.3.1"),
        "fail-arch-x86-64":
            lambda d: d["aparelho"].update(arch="x86_64"),
        "fail-sem-headers-no-par":
            lambda d: (d["ledger"].pop(),
                       d["deriva_declarada"].update(
                           pendentes=["linux-rodin"])),
        "fail-par-diverge-expiracao":
            lambda d: d["ledger"][3].update(expira_em="2027-03-25"),
        "fail-congelamento-sem-expiracao-curta":
            lambda d: [e.update(expira_em="2028-12-26")
                       for e in d["ledger"][2:]],
        "fail-expira-antes-revisao":
            lambda d: [e.update(expira_em="2027-01-25")
                       for e in d["ledger"][2:]],
        "fail-revisao-distante":
            lambda d: [e.update(revisao_em="2027-06-01",
                                expira_em="2027-06-20")
                       for e in d["ledger"][2:]],
        "fail-condicao-atendida-alegada":
            lambda d: d["ledger"][2].update(condicao_atendida=True),
        "fail-motivo-fora-allowlist":
            lambda d: d["ledger"][2].update(motivo_codigo="preguica"),
        "fail-escopo-glob":
            lambda d: d["ledger"][2].update(escopo="glob"),
        "fail-pacote-fora-allowlist":
            lambda d: d["ledger"][2].update(pacote="linux-zen"),
        "fail-versao-congelada-diverge":
            lambda d: [e.update(versao_congelada="6.6.100-1")
                       for e in d["ledger"][2:]],
        "fail-holdpkg-incompleto":
            lambda d: (d["ledger"].pop(1),
                       d["observado_declarado"].update(holdpkg=["glibc"])),
        "fail-ledger-desordenado":
            lambda d: d["ledger"].reverse(),
        "fail-observado-ja-aplicado":
            lambda d: d["observado_declarado"].update(
                ignorepkg=["linux-rodin", "linux-rodin-headers"]),
        "fail-observado-extra-nao-declarado":
            lambda d: d["observado_declarado"].update(
                ignorepkg=["linux-lts"]),
        "fail-deriva-declarada-errada":
            lambda d: d["deriva_declarada"].update(pendentes=[]),
        "fail-fonte-viva-alegada":
            lambda d: d["observado_declarado"].update(fonte="leitura-viva"),
        "fail-observado-velho":
            lambda d: d["observado_declarado"].update(
                observado_em="2026-10-01"),
        "fail-sha-invalido":
            lambda d: d["observado_declarado"].update(
                pacman_conf_sha256="SKIP"),
        "fail-siglevel-never":
            lambda d: d["observado_declarado"].update(siglevel="Never"),
        "fail-gate-aberto":
            lambda d: d["gates"].update(deivison_explicit_ok=True),
        "fail-campo-desconhecido":
            lambda d: d.update(extra=True),
        "fail-data-inexistente":
            lambda d: d.update(data_referencia="2026-02-30"),
    }
    for nome, fn in neg.items():
        f[nome] = (_m(fn), 1)
    recusas = {
        "recusa-comando-pacman":
            lambda d: d["ledger"][2].update(
                motivo_codigo="pacman -Syu --noconfirm"),
        "recusa-editar-pacman-conf":
            lambda d: d["observado_declarado"].update(
                fonte="sed -i IgnorePkg"),
        "recusa-fastboot":
            lambda d: d["deriva_declarada"].update(
                estado="fastboot flash boot"),
    }
    for nome, fn in recusas.items():
        f[nome] = (_m(fn), 2)
    return f


def main(argv):
    fx = fixtures()
    destino = AQUI / "fixtures"
    if "--check" in argv:
        erros = []
        for nome, (doc, rc_esperado) in sorted(fx.items()):
            caminho = destino / f"{nome}.json"
            if not caminho.exists():
                erros.append(f"{nome}: fixture ausente")
                continue
            gravado = json.loads(caminho.read_text(encoding="utf-8"))
            if gravado != doc:
                erros.append(f"{nome}: fixture diverge do gerador (delta0)")
            rc, msgs, _ = validar(copy.deepcopy(doc))
            if rc != rc_esperado:
                erros.append(f"{nome}: rc {rc} != {rc_esperado} {msgs}")
        extras = {p.stem for p in destino.glob("*.json")} - set(fx)
        if extras:
            erros.append(f"fixtures extras nao geradas: {sorted(extras)}")
        print(f"{'FAIL' if erros else 'PASS'} {len(fx)} fixtures "
              f"({sum(1 for _, r in fx.values() if r != 0)} negativas)")
        for e in erros:
            print(" ", e)
        return 1 if erros else 0
    destino.mkdir(parents=True, exist_ok=True)
    for nome, (doc, _) in sorted(fx.items()):
        (destino / f"{nome}.json").write_text(
            json.dumps(doc, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8")
    print(f"gravadas {len(fx)} fixtures")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
