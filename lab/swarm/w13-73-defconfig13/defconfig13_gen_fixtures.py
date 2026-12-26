"""Regenera plano.json, fragmento-arch.fragment e fixtures/ da matriz.

Cada fail tem 1 defeito; quando o defeito mexe nos resolvidos o hash e
recalculado, p/ o bloqueio vir da regra violada e nao de hash velho.
Uso: python3 defconfig13_gen_fixtures.py (nesta pasta). Sem rede/HW.
"""
import copy
import json
import os

from defconfig13_modelo import fragmento_sha256, plano_pass, render_fragmento

AQUI = os.path.dirname(os.path.abspath(__file__))


def _gravar(rel, dados):
    caminho = os.path.join(AQUI, rel)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        if isinstance(dados, str):
            fh.write(dados)
        else:
            json.dump(dados, fh, ensure_ascii=False, indent=2,
                      sort_keys=True)
            fh.write("\n")


def _rehashear(plano):
    try:
        plano["fragmento_sha256"] = fragmento_sha256(plano["resolvidos"])
    except (ValueError, KeyError, TypeError):
        pass
    return plano


def mutacoes():
    """nome -> funcao(plano_pass) com exatamente um defeito."""
    def res(p, simbolo):
        return next(i for i in p["resolvidos"] if i["simbolo"] == simbolo)

    def nulo(p, simbolo):
        return next(i for i in p["nulos"] if i["simbolo"] == simbolo)

    return {
        "authorizes-true": lambda p: p.update(authorizes=True),
        "hw-bool": lambda p: p.update(hw=False),
        "executar-string-false": lambda p: p.update(executar="false"),
        "flashable-1": lambda p: p.update(flashable=1),
        "kernel-66": lambda p: p.update(kernel="6.6"),
        "campo-extra": lambda p: p.update(extra=True),
        "acoes-agora": lambda p: p.update(acoes_agora=["compilar"]),
        "proibido-ausente": lambda p: p.update(
            proibidos=[x for x in p["proibidos"] if x != "flash"]),
        "resolvido-ausente": lambda p: _rehashear(p.update(
            resolvidos=p["resolvidos"][:-1]) or p),
        "resolvido-valor-m": lambda p: _rehashear(
            res(p, "DEVTMPFS").update(valor="m") or p),
        "resolvido-valor-null": lambda p: res(p, "TMPFS").update(valor=None),
        "resolvido-categoria": lambda p: res(p, "SECCOMP").update(
            categoria="arch"),
        "resolvido-justificativa-vazia": lambda p: res(p, "ARM64").update(
            justificativa="  "),
        "resolvido-evidencia-suja": lambda p: res(p, "ARM64").update(
            evidencia_faltante="rodar insmod modulo.ko"),
        "selo-sem-nao-flashable": lambda p: _rehashear(
            res(p, "LOCALVERSION").update(valor='"-rodin-7.3"') or p),
        "nulo-valor-string-null": lambda p: nulo(p, "KEXEC").update(
            valor="null"),
        "nulo-valor-n": lambda p: nulo(p, "EFI_STUB").update(valor="n"),
        "nulo-valor-false": lambda p: nulo(p, "ACPI").update(valor=False),
        "nulo-valor-vazio": lambda p: nulo(p, "FTRACE").update(valor=""),
        "nulo-motivo-divergente": lambda p: nulo(p, "KEXEC").update(
            motivo="aguardando-kconfig-7.3"),
        "nulo-dono-divergente": lambda p: nulo(p, "MODULE_SIG").update(
            dono="boot"),
        "nulo-gate-divergente": lambda p: nulo(p, "LOCK_DOWN_KERNEL").update(
            gate="medir-custo-offline"),
        "nulo-bloqueia-promocao-falso": lambda p: nulo(p, "KEXEC").update(
            bloqueia_promocao=False),
        "nulo-bloqueia-promocao-int": lambda p: nulo(p, "BPF_SYSCALL").update(
            bloqueia_promocao=0),
        "nulo-ausente": lambda p: p.update(nulos=p["nulos"][:-1]),
        "nulo-duplicado": lambda p: p.update(
            nulos=sorted(p["nulos"] + [copy.deepcopy(p["nulos"][0])],
                         key=lambda i: i["simbolo"])),
        "nulo-tambem-resolvido": lambda p: _rehashear(p.update(
            resolvidos=sorted(p["resolvidos"] + [{
                "simbolo": "KEXEC", "valor": "y", "categoria": "arch",
                "justificativa": "atalho", "evidencia_faltante": "nenhuma",
            }], key=lambda i: i["simbolo"])) or p),
        "hash-divergente": lambda p: p.update(fragmento_sha256="0" * 64),
    }


def main():
    plano = plano_pass()
    _gravar("plano.json", plano)
    _gravar("fragmento-arch.fragment", render_fragmento(plano["resolvidos"]))
    _gravar("fixtures/pass.json", plano)
    for nome, mutar in sorted(mutacoes().items()):
        defeituoso = plano_pass()
        mutar(defeituoso)
        _gravar("fixtures/fail-%s.json" % nome, defeituoso)
    print("fixtures: 1 pass + %d fails" % len(mutacoes()))


if __name__ == "__main__":
    main()
