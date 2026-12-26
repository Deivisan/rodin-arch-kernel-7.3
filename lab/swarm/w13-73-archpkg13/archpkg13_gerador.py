"""Gerador de fixtures w13-73-archpkg13: 1 valida + negativas delta-1.

--write grava fixtures/ e archpkg13_spec.json; --check confere que o
disco bate com o gerado (delta zero) e que cada rc esperado confere.
Offline, authorizes=false, NAO-FLASHABLE, HW=0. Nao roda pacman.
"""
import copy
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from archpkg13_checker import validar  # noqa: E402
from archpkg13_modelo import spec_valida  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))


def _mut(fn):
    spec = spec_valida()
    fn(spec)
    return spec


def fixtures():
    """nome -> (spec, rc_esperado); negativa = base valida + 1 defeito."""
    return {
        "01-valido-sintetico": (spec_valida(), 0),
        "02-authorizes-true": (_mut(
            lambda s: s["intencao"].update(authorizes=True)), 1),
        "03-token-pacman": (_mut(
            lambda s: s["ignorepkg_pendente"].update(
                motivo="pacman -Syu")), 2),
        "04-ignorepkg-aplicado": (_mut(
            lambda s: s["ignorepkg_pendente"].update(
                aplicado_no_aparelho=True)), 1),
        "05-estado-aplicado": (_mut(
            lambda s: s["ignorepkg_pendente"].update(estado="aplicado")), 1),
        "06-desenho-em-ignorepkg": (_mut(
            lambda s: s["ignorepkg_pendente"].update(entradas=[
                "linux-rodin-headers", "linux-rodin73-desenho"])), 1),
        "07-split-sem-headers": (_mut(
            lambda s: s["desenho"].update(
                split=["linux-rodin73-desenho"])), 1),
        "08-pkgbase-sem-sufixo": (_mut(
            lambda s: s["desenho"].update(pkgbase="linux-rodin73")), 1),
        "09-arch-x86-64": (_mut(
            lambda s: s["desenho"].update(arch="x86_64")), 1),
        "10-pkgver-inventado": (_mut(
            lambda s: s["desenho"].update(pkgver="7.3.0")), 1),
        "11-sha-skip": (_mut(
            lambda s: s["desenho"].update(sha256sums="SKIP")), 1),
        "12-source-url": (_mut(
            lambda s: s["desenho"].update(
                source="https://example.invalid/kernel.tar")), 1),
        "13-condicao-atendida": (_mut(
            lambda s: s["ignorepkg_pendente"].update(
                condicao_atendida=True)), 1),
        "14-gate-deivison-true": (_mut(
            lambda s: s["gate_real"].update(deivison_explicit_ok=True)), 1),
        "15-hw-nao-zero": (_mut(
            lambda s: s["intencao"].update(hw_percent=1)), 1),
        "16-hw-bool-int": (_mut(
            lambda s: s["intencao"].update(hw_percent=False)), 1),
        "17-orfaos-declarados-divergem": (_mut(
            lambda s: s["reconciliacao"].update(
                orfaos_desenho=["linux-rodin73-desenho"])), 1),
        "18-pares-headers-trocados": (_mut(
            lambda s: s["reconciliacao"].update(pares_sucessao=[
                {"congelado": "linux-rodin",
                 "sucessor_desenho": "linux-rodin73-desenho-headers"},
                {"congelado": "linux-rodin-headers",
                 "sucessor_desenho": "linux-rodin73-desenho"}])), 1),
        "19-glob-entrada": (_mut(
            lambda s: s["ignorepkg_pendente"].update(entradas=[
                "linux-rodin*", "linux-rodin-headers"])), 1),
        "20-versao-tbd-congelada": (_mut(
            lambda s: s["ignorepkg_pendente"].update(
                versao_congelada="TBD_NAO_PUBLICAVEL-0")), 1),
        "21-chave-extra": (_mut(lambda s: s.update(extra=False)), 1),
        "22-chave-faltante": (_mut(lambda s: s.pop("gate_real")), 1),
        "23-nao-flashable-false": (_mut(
            lambda s: s["intencao"].update(nao_flashable=False)), 1),
        "24-sem-trava-build": (_mut(
            lambda s: s["desenho"].update(build_trava_return1=False)), 1),
        "25-dono-outro": (_mut(
            lambda s: s["ignorepkg_pendente"].update(dono="outro")), 1),
        "26-license-errada": (_mut(
            lambda s: s["desenho"].update(license="MIT")), 1),
        "27-congelado-com-sufixo-desenho": (_mut(
            lambda s: s["ignorepkg_pendente"].update(entradas=[
                "linux-rodin-desenho", "linux-rodin-headers"])), 1),
        "28-bootavel-alegado": (_mut(
            lambda s: s["desenho"].update(
                kernel_73_bootavel_provado=True)), 1),
    }


def _dump(spec):
    return json.dumps(spec, indent=2, sort_keys=True,
                      ensure_ascii=False) + "\n"


def escrever():
    os.makedirs(os.path.join(AQUI, "fixtures"), exist_ok=True)
    for nome, (spec, _rc) in fixtures().items():
        caminho = os.path.join(AQUI, "fixtures", nome + ".json")
        with open(caminho, "w", encoding="utf-8") as fh:
            fh.write(_dump(spec))
    with open(os.path.join(AQUI, "archpkg13_spec.json"), "w",
              encoding="utf-8") as fh:
        fh.write(_dump(spec_valida()))
    return 0


def checar():
    erros = []
    for nome, (spec, rc_esperado) in fixtures().items():
        rc, msgs = validar(copy.deepcopy(spec))
        if rc != rc_esperado:
            erros.append(f"{nome}: rc={rc} esperado={rc_esperado} {msgs}")
        caminho = os.path.join(AQUI, "fixtures", nome + ".json")
        try:
            with open(caminho, encoding="utf-8") as fh:
                if fh.read() != _dump(spec):
                    erros.append(f"{nome}: delta-disco")
        except OSError:
            erros.append(f"{nome}: ausente")
    try:
        with open(os.path.join(AQUI, "archpkg13_spec.json"),
                  encoding="utf-8") as fh:
            if fh.read() != _dump(spec_valida()):
                erros.append("archpkg13_spec.json: delta-disco")
    except OSError:
        erros.append("archpkg13_spec.json: ausente")
    if erros:
        print("FAIL " + "; ".join(erros))
        return 1
    total = len(fixtures())
    print(f"PASS fixtures={total} validas=1 negativas={total - 1} "
          "delta0 authorizes=false")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] == ["--write"]:
        raise SystemExit(escrever())
    if sys.argv[1:] == ["--check"]:
        raise SystemExit(checar())
    print("uso: archpkg13_gerador.py --write|--check")
    raise SystemExit(1)
