"""Modelo da lane w14-73-bpf14 (kernel 7.3, rodin/MT6899, HW=0).

Eixo: desenho eBPF a partir de um fato so, herdado da lane
w13-73-defconfig13: ``BPF_SYSCALL`` esta ``null`` no ledger dela
(motivo custo-tamanho-boot-nao-medido, dono observabilidade, gate
medir-custo-offline, nao bloqueia promocao do fragmento). ``null``
nao e ``n``, nao e ausencia e nao e ``y``: e indecisao explicita.

Consequencia desenhada aqui: sem resolver esse null, presenca de
verifier, JIT arm64, BTF, bpffs, maps/ringbuf, attach points e
loader userspace tambem e ``null`` -- nao conferida, nao presumida
por analogia com Arch generico nem com a base 6.6. Nenhum programa
foi desenhado como carregado: os desenhos abaixo sao perguntas que
eBPF poderia responder SE os gates futuros resolverem os nulls,
com ``carregado=false``, ``attach=null`` e ``resultado=null``.
Observabilidade nao e alegada em nenhum ponto; alega-la com null
aberto e exatamente o erro que esta matriz bloqueia.

Nada aqui executa syscall bpf, carrega programa, faz attach, roda
ferramenta de loader ou prova simbolo no Kconfig 7.3 real.
NAO-FLASHABLE; authorizes=false e invariante, nao opcao.
"""
import hashlib
import json

LANE = "w14-73-bpf14"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
TETO = "EBPF_DESENHO_NULL_PROPOSTO_PEDIR_REVISAO_EXECUCAO_PROIBIDA"
BLOQUEADO = "BLOQUEADO_BPF14_7_3"
PROIBIDOS = ["fastboot", "flash", "force-push", "merge-main",
             "reboot", "ufs-write"]

# Ancora herdada de w13-73-defconfig13, campo a campo. Mudar qualquer
# campo aqui sem revisar aquela lane (e vice-versa) bloqueia: as duas
# matrizes tem de contar a mesma historia sobre BPF_SYSCALL.
# bloqueia_promocao=false e o valor de la (fragmento pode pedir
# revisao); bloqueia_alegacao_observabilidade=true e o acrescimo
# desta lane: desenho pode existir, alegacao de observabilidade nao.
ANCORA = {
    "simbolo": "BPF_SYSCALL",
    "valor": None,
    "fonte_lane": "w13-73-defconfig13",
    "motivo": "custo-tamanho-boot-nao-medido",
    "dono": "observabilidade",
    "gate": "medir-custo-offline",
    "bloqueia_promocao": False,
    "bloqueia_alegacao_observabilidade": True,
}

GATES = ("conferir-kconfig-7.3", "conferir-userspace-arch",
         "decisao-deivison", "medir-custo-offline", "prova-lane-dona")

# nome -> (papel no desenho, gate de resolucao). Presenca de todos e
# null: nenhum foi conferido em Kconfig/userspace 7.3, nenhum e
# presumido presente (nem ausente) por analogia.
COMPONENTES = {
    "bpffs": ("filesystem-pin-desenho", "conferir-kconfig-7.3"),
    "bpf-lsm": ("hook-lsm-desenho", "decisao-deivison"),
    "btf-debug-info": ("tipos-co-re-desenho", "medir-custo-offline"),
    "jit-arm64": ("compilacao-jit-desenho", "prova-lane-dona"),
    "kprobe-tracepoint": ("attach-tracing-desenho", "prova-lane-dona"),
    "libbpf-userspace": ("loader-userspace-desenho",
                         "conferir-userspace-arch"),
    "maps-ringbuf": ("mapas-e-ringbuf-desenho", "prova-lane-dona"),
    "unprivileged-sysctl": ("politica-sem-privilegio-desenho",
                            "decisao-deivison"),
    "verifier": ("verificador-desenho", "prova-lane-dona"),
    "xdp-tc": ("attach-rede-desenho", "prova-lane-dona"),
}

# nome -> (pergunta que o desenho faria, dependencias). Pergunta nao
# e resposta: resultado segue null e observabilidade nao e alegada.
DESENHOS = {
    "contagem-eventos-sched-desenho": (
        "contagem de eventos de escalonamento responderia a que?",
        ("bpf-syscall", "jit-arm64", "kprobe-tracepoint",
         "maps-ringbuf", "verifier")),
    "latencia-irq-desenho": (
        "latencia de irq por linha responderia a que?",
        ("bpf-syscall", "jit-arm64", "kprobe-tracepoint",
         "maps-ringbuf", "verifier")),
    "pacotes-rede-desenho": (
        "contagem de pacotes por interface responderia a que?",
        ("bpf-syscall", "jit-arm64", "maps-ringbuf", "verifier",
         "xdp-tc")),
    "syscalls-por-processo-desenho": (
        "syscalls por processo responderiam a que?",
        ("bpf-syscall", "btf-debug-info", "jit-arm64",
         "kprobe-tracepoint", "libbpf-userspace", "maps-ringbuf",
         "verifier")),
}

# Riscos do desenho, declarados antes de qualquer resolucao de null:
# ligar eBPF nao e so custo de tamanho, e superficie nova.
RISCOS = ["attach-instavel-entre-kernels",
          "btf-custo-tamanho-nao-medido",
          "jit-superficie-de-ataque",
          "unprivileged-amplia-superficie",
          "verifier-bypass-historico"]

# Ordem logica dos gates futuros (fora desta lane); lista exata.
GATES_FUTUROS = ["medir-custo-offline", "conferir-kconfig-7.3",
                 "decisao-deivison-politica", "prova-lane-dona-offline",
                 "revisao-matriz"]


def matriz_sha256(ancora, componentes, desenhos):
    """Hash canonico da parte substantiva da matriz (ancora+listas)."""
    canonico = json.dumps(
        {"ancora": ancora, "componentes": componentes,
         "desenhos": desenhos},
        ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonico.encode()).hexdigest()


def plano_pass():
    """Matriz de referencia (fixture pass) construida das tabelas."""
    ancora = dict(ANCORA)
    componentes = [{
        "nome": nome, "presenca": None, "papel": papel, "gate": gate,
        "bloqueia_alegacao_observabilidade": True,
        "evidencia_faltante": "presenca nao conferida; verificar-7.3",
    } for nome, (papel, gate) in sorted(COMPONENTES.items())]
    desenhos = [{
        "nome": nome, "pergunta": pergunta,
        "depende_de": sorted(depende),
        "estado": "desenho-nao-carregado", "carregado": False,
        "attach": None, "resultado": None,
        "observabilidade_alegada": False,
    } for nome, (pergunta, depende) in sorted(DESENHOS.items())]
    return {
        "lane": LANE, "kernel": KERNEL, "device": DEVICE, "soc": SOC,
        "hw": 0, "executar": False, "authorizes": False,
        "flashable": False, "nao_flashable": True,
        "programa_carregado": False, "programas_carregados": 0,
        "attach_realizado": False, "syscall_bpf_executada": False,
        "observabilidade_alegada": False,
        "acoes_agora": [], "proibidos": list(PROIBIDOS),
        "ancora_bpf_syscall": ancora,
        "componentes": componentes, "desenhos": desenhos,
        "riscos": list(RISCOS), "gates_futuros": list(GATES_FUTUROS),
        "matriz_sha256": matriz_sha256(ancora, componentes, desenhos),
    }
