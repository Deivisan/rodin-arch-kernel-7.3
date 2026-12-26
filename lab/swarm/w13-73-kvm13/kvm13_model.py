"""Modelo canonico kvm13: desenho KVM/virtualizacao rodin MT6899, kernel 7.3.

Eixo novo (nao duplica pmu9/sched9/cpuidle9/iommu13): presenca de EL2/hyp
desconhecida (null honesto), GIC sem ITS implica sem vGIC-ITS/LPI virtual,
stage-2 apenas desenho. NAO-FLASHABLE, HW=0, authorizes=false. Nada aqui
alega hypervisor presente, dispositivo de virtualizacao, modulo carregado
ou maquina virtual em execucao.
"""
TETO = "desenho-kvm-sem-el2-confirmado-nao-flashable"

# Contexto DT vivo dado na tarefa (unicos numeros admitidos nesta lane).
CONTEXTO = {
    "ram_gib": 12,
    "cntfrq_mhz": 13,
    "psci": "1.1-smc",
    "gic_its": False,
}

# Presenca desconhecida: null explicito obrigatorio. True alegaria presenca
# sem evidencia; False alegaria ausencia sem evidencia. Ambos reprovam.
PRESENCA_NULA = [
    "el2_presente",
    "hyp_mode",
    "kvm_presente",
    "dev_kvm_presente",
    "modulo_carregado",
    "vm_em_execucao",
]

# Numeros de desenho stage-2 / guest: null explicito, nunca chute.
STAGE2_NULOS = [
    "granule_bytes",
    "ipa_bits",
    "vmid_bits",
    "niveis",
    "guest_ram_bytes",
    "vcpu_count",
    "timer_offset",
]

COMPONENTES = [
    {
        "id": "el2-hyp",
        "status": "bloqueado-sem-confirmacao-el2",
        "depende_de": [],
        "lacuna": "presenca de EL2/hyp desconhecida nesta lane",
        "faltam": ["fonte primaria do modo de boot", "registro de EL atual"],
    },
    {
        "id": "stage2",
        "status": "desenho-nao-implementado",
        "depende_de": ["el2-hyp"],
        "lacuna": "tabelas stage-2 apenas desenhadas, nada alocado",
        "faltam": ["granule confirmado", "ipa_bits confirmado",
                   "vmid_bits confirmado"],
    },
    {
        "id": "vgic-sem-its",
        "status": "desenho-nao-implementado",
        "depende_de": ["el2-hyp"],
        "lacuna": "GIC sem ITS: sem vGIC-ITS nem LPI virtual no desenho",
        "faltam": ["modelo vGIC compativel sem ITS", "injecao de IRQ desenhada"],
    },
    {
        "id": "timer-virtual",
        "status": "desenho-nao-implementado",
        "depende_de": ["el2-hyp"],
        "lacuna": "CNTFRQ de contexto nao prova timer virtual de guest",
        "faltam": ["offset virtual confirmado", "trap de timer desenhado"],
    },
    {
        "id": "psci-guest",
        "status": "desenho-nao-implementado",
        "depende_de": ["el2-hyp"],
        "lacuna": "PSCI do host nao prova interface PSCI de guest",
        "faltam": ["contrato PSCI de guest desenhado",
                   "ligar/desligar vCPU desenhado"],
    },
    {
        "id": "memoria-guest",
        "status": "desenho-nao-implementado",
        "depende_de": ["stage2"],
        "lacuna": "RAM do host nao define memoria de guest alguma",
        "faltam": ["guest_ram definida", "mapa IPA desenhado"],
    },
]

PREMISSAS_EL2 = ["desconhecido", "hipotetico-presente", "hipotetico-ausente"]


def concluir(el2):
    """Conclusao de desenho a partir da premissa EL2 (ITS sempre ausente).

    Nunca conclui presenca real: premissa hipotetica so libera desenho.
    """
    if el2 == "desconhecido":
        return "bloqueado-sem-confirmacao-el2"
    if el2 == "hipotetico-ausente":
        return "bloqueado-sem-el2"
    if el2 == "hipotetico-presente":
        return "desenho-stage2-possivel-sem-vgic-its"
    raise ValueError(f"premissa EL2 desconhecida: {el2!r}")


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w13-73-kvm13",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "contexto_dt": dict(CONTEXTO),
        "presenca": {k: None for k in PRESENCA_NULA},
        "vgic": {
            "modelo": "design-only-sem-its",
            "its_presente": False,
            "vgic_its_presente": False,
            "lpi_virtual_presente": False,
            "aplicado": False,
            "medido": False,
        },
        "stage2": {
            "modelo": "design-only-stage2",
            "aplicado": False,
            "medido": False,
            **{k: None for k in STAGE2_NULOS},
        },
        "componentes": [
            {**c, "depende_de": list(c["depende_de"]),
             "faltam": list(c["faltam"])} for c in COMPONENTES
        ],
        "acoes_agora": [],
        "vms": [],
        "cenarios_sinteticos": [
            {
                "id": f"c{i}",
                "rotulo": "sintetico-nao-evidencia",
                "premissa_el2": el2,
                "premissa_its": False,
                "conclusao": concluir(el2),
            }
            for i, el2 in enumerate(PREMISSAS_EL2)
        ],
    }
