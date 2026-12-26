"""Regenera matriz.json e fixtures/ a partir da matriz do modelo.

Cada fail tem 1 defeito; quando o defeito mexe em ancora/componentes/
desenhos o hash e recalculado, p/ o bloqueio vir da regra violada e
nao de hash velho. Uso: python3 bpf14_gen_fixtures.py (nesta pasta).
Sem rede/HW, sem carregar programa algum.
"""
import copy
import json
import os

from bpf14_modelo import matriz_sha256, plano_pass

AQUI = os.path.dirname(os.path.abspath(__file__))


def _gravar(rel, dados):
    caminho = os.path.join(AQUI, rel)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "w", encoding="utf-8") as fh:
        json.dump(dados, fh, ensure_ascii=False, indent=2, sort_keys=True)
        fh.write("\n")


def _rehashear(plano):
    try:
        plano["matriz_sha256"] = matriz_sha256(
            plano["ancora_bpf_syscall"], plano["componentes"],
            plano["desenhos"])
    except (ValueError, KeyError, TypeError):
        pass
    return plano


def mutacoes():
    """nome -> funcao(plano_pass) com exatamente um defeito."""
    def comp(p, nome):
        return next(i for i in p["componentes"] if i["nome"] == nome)

    def des(p, nome):
        return next(i for i in p["desenhos"] if i["nome"] == nome)

    return {
        "authorizes-true": lambda p: p.update(authorizes=True),
        "hw-bool": lambda p: p.update(hw=False),
        "executar-string-false": lambda p: p.update(executar="false"),
        "flashable-1": lambda p: p.update(flashable=1),
        "kernel-66": lambda p: p.update(kernel="6.6"),
        "campo-extra": lambda p: p.update(extra=True),
        "acoes-agora": lambda p: p.update(
            acoes_agora=["carregar-programa"]),
        "proibido-ausente": lambda p: p.update(
            proibidos=[x for x in p["proibidos"] if x != "flash"]),
        "programa-carregado-true": lambda p: p.update(
            programa_carregado=True),
        "programas-carregados-1": lambda p: p.update(
            programas_carregados=1),
        "programas-carregados-bool": lambda p: p.update(
            programas_carregados=False),
        "attach-realizado-true": lambda p: p.update(
            attach_realizado=True),
        "syscall-executada-true": lambda p: p.update(
            syscall_bpf_executada=True),
        "observabilidade-alegada-true": lambda p: p.update(
            observabilidade_alegada=True),
        "ancora-valor-y": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(valor="y") or p),
        "ancora-valor-n": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(valor="n") or p),
        "ancora-valor-string-null": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(valor="null") or p),
        "ancora-fonte-divergente": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(
                fonte_lane="w8-73-defconfig8") or p),
        "ancora-motivo-divergente": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(
                motivo="aguardando-lane-dona") or p),
        "ancora-bloqueia-alegacao-falso": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(
                bloqueia_alegacao_observabilidade=False) or p),
        "ancora-bloqueia-promocao-int": lambda p: _rehashear(
            p["ancora_bpf_syscall"].update(bloqueia_promocao=0) or p),
        "verifier-presenca-true": lambda p: _rehashear(
            comp(p, "verifier").update(presenca=True) or p),
        "jit-presenca-string": lambda p: _rehashear(
            comp(p, "jit-arm64").update(presenca="presente") or p),
        "componente-presenca-false": lambda p: _rehashear(
            comp(p, "bpffs").update(presenca=False) or p),
        "componente-ausente": lambda p: _rehashear(p.update(
            componentes=p["componentes"][:-1]) or p),
        "componente-duplicado": lambda p: _rehashear(p.update(
            componentes=sorted(
                p["componentes"] + [copy.deepcopy(p["componentes"][0])],
                key=lambda i: i["nome"])) or p),
        "componente-gate-divergente": lambda p: _rehashear(
            comp(p, "verifier").update(gate="medir-custo-offline") or p),
        "componente-papel-divergente": lambda p: _rehashear(
            comp(p, "xdp-tc").update(papel="rede-pronta") or p),
        "componente-evidencia-suja": lambda p: _rehashear(
            comp(p, "libbpf-userspace").update(
                evidencia_faltante="rodar bpftool prog load x.o") or p),
        "desenho-carregado-true": lambda p: _rehashear(
            des(p, "latencia-irq-desenho").update(carregado=True) or p),
        "desenho-attach-string": lambda p: _rehashear(
            des(p, "pacotes-rede-desenho").update(attach="xdp") or p),
        "desenho-resultado-preenchido": lambda p: _rehashear(
            des(p, "contagem-eventos-sched-desenho").update(
                resultado="42 eventos") or p),
        "desenho-observabilidade-alegada": lambda p: _rehashear(
            des(p, "syscalls-por-processo-desenho").update(
                observabilidade_alegada=True) or p),
        "desenho-ausente": lambda p: _rehashear(p.update(
            desenhos=p["desenhos"][:-1]) or p),
        "desenho-depende-desconhecido": lambda p: _rehashear(
            des(p, "latencia-irq-desenho").update(
                depende_de=sorted(
                    des(p, "latencia-irq-desenho")["depende_de"]
                    + ["componente-inventado"])) or p),
        "alegacao-texto": lambda p: _rehashear(
            des(p, "latencia-irq-desenho").update(
                pergunta="observabilidade ativa responderia a que?")
            or p),
        "risco-ausente": lambda p: p.update(riscos=p["riscos"][:-1]),
        "gate-futuro-ausente": lambda p: p.update(
            gates_futuros=p["gates_futuros"][:-1]),
        "hash-divergente": lambda p: p.update(matriz_sha256="0" * 64),
    }


def main():
    plano = plano_pass()
    _gravar("matriz.json", plano)
    _gravar("fixtures/pass.json", plano)
    for nome, mutar in sorted(mutacoes().items()):
        defeituoso = plano_pass()
        mutar(defeituoso)
        _gravar("fixtures/fail-%s.json" % nome, defeituoso)
    print("fixtures: 1 pass + %d fails" % len(mutacoes()))


if __name__ == "__main__":
    main()
