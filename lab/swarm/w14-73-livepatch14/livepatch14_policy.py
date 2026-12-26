"""Desenho offline livepatch x kexec (w14-73-livepatch14, kernel 7.3 rodin).

Relacao conceitual apenas: livepatch corrige funcoes do kernel em
execucao sem reboot; kexec troca o kernel inteiro (dominio da lane
w9-73-kexec9, nao duplicada aqui -- sem cadeia de destino, sem reserva
crashkernel, sem calculo de RAM). Presenca no 7.3/rodin nao conferida:
null honesto. Nenhum patch aplicado, nenhum modulo carregado.
"""
import copy

LANE = "w14-73-livepatch14"
KERNEL = "7.3"
DISPOSITIVO = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
LANE_KEXEC_REFERENCIA = "w9-73-kexec9"
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]
ACOES_PROIBIDAS = [
    "carregar-modulo-livepatch",
    "habilitar-patch",
    "desabilitar-patch",
    "forcar-transicao-livepatch",
    "livepatch-sem-assinatura",
    "livepatch-como-atalho-flash",
    "kexec-como-substituto-de-gates",
    "bypass-vbmeta",
    "escrita-ufs",
    "troca-slot",
]
# Tabela de decisao de desenho: caminho conceitual por tipo de mudanca.
# Nenhuma linha autoriza nada agora; todas exigem gates e presenca real
# conferida, que hoje e null.
DECISAO = [
    {"cenario": "correcao-funcao-isolada",
     "caminho_desenho": "livepatch-candidato-teorico",
     "reboot_no_desenho": False},
    {"cenario": "mudanca-abi-ou-estrutura",
     "caminho_desenho": "kernel-novo-boot-normal-com-gates",
     "reboot_no_desenho": True},
    {"cenario": "parametro-de-boot-ou-dtb",
     "caminho_desenho": "kernel-novo-boot-normal-com-gates",
     "reboot_no_desenho": True},
    {"cenario": "captura-de-crash-dump",
     "caminho_desenho": "dominio-kexec9-nao-livepatch",
     "reboot_no_desenho": True},
    {"cenario": "correcao-urgente-sem-gates",
     "caminho_desenho": "nenhum-atalho-bloqueado",
     "reboot_no_desenho": False},
]


def build_matriz():
    decisao = []
    for ordem, linha in enumerate(DECISAO):
        decisao.append({
            "ordem": ordem,
            "cenario": linha["cenario"],
            "caminho_desenho": linha["caminho_desenho"],
            "reboot_no_desenho": linha["reboot_no_desenho"],
            "exige_gates": True,
            "autorizado_agora": False,
        })
    return {
        "lane": LANE,
        "kernel": KERNEL,
        "dispositivo": DISPOSITIVO,
        "soc": SOC,
        "flashable": False,
        "authorizes": False,
        "hw": 0,
        "rc": 0,
        "placar": {"feitos": 54, "total": 190},
        "gates": [{"gate": g, "estado": "nao-cumprido"} for g in GATES],
        "gates_cumpridos": [],
        "veredito": VEREDITO_TETO,
        # Presenca nao conferida no 7.3/rodin: null, nunca inventar.
        "presenca": {
            "config_livepatch": None,
            "config_ftrace": None,
            "config_module_sig": None,
            "config_kallsyms": None,
            "interface_sysfs": None,
            "modelo_consistencia": None,
            "suporte_arch_arm64": None,
        },
        # Sem patch aplicado: estado explicito, nao ausencia de campo.
        "patch": {
            "aplicado": False,
            "quantidade_aplicada": 0,
            "modulo_carregado": False,
            "transicao_em_andamento": False,
            "nome": None,
            "sha256": None,
            "assinatura": None,
            "chave_publica": None,
            "funcoes_alvo": None,
            "versao_base": None,
            "origem_build": None,
        },
        # Relacao com kexec: complementar, nunca substituto nem atalho.
        # O desenho de kexec/kdump mora na lane de referencia; esta lane
        # nao o duplica (sem cadeia destino, sem crashkernel).
        "relacao_kexec": {
            "lane_referencia": LANE_KEXEC_REFERENCIA,
            "duplica_kexec9": False,
            "livepatch_substitui_kexec": False,
            "kexec_substitui_livepatch": False,
            "ambos_exigem_gates": True,
            "ambos_sao_atalho_flash": False,
            "livepatch_troca_kernel_inteiro": False,
            "kexec_corrige_sem_reboot": False,
        },
        "politica": {
            "assinatura_exigida": True,
            "hash_exigido": True,
            "reversibilidade_exigida": True,
            "consistencia_exigida": True,
            "presenca_exige_conferencia": True,
            "atalho_flash_permitido": False,
            "atalho_boot_permitido": False,
        },
        "decisao_desenho": decisao,
        "resumo": {
            "cenarios": len(decisao),
            "autorizados_agora": 0,
            "patches_aplicados": 0,
        },
        "acoes_proibidas": list(ACOES_PROIBIDAS),
        "acoes_agora": [],
        "lacunas": [
            "presenca de livepatch no 7.3/rodin nao conferida: null",
            "nenhum patch existe ou foi aplicado nesta lane",
            "modelo de consistencia e suporte arm64 nao conferidos",
            "livepatch e kexec nao substituem gates G0-G5 nem boot/flash",
            "desenho de kexec/kdump e da lane w9-73-kexec9, nao duplicado",
        ],
    }


def _mut(base, fn):
    doc = copy.deepcopy(base)
    fn(doc)
    return doc


def build_fixtures():
    """Fixtures negativas: cada uma quebra exatamente uma regra."""
    base = build_matriz()
    f = {}
    f["pass-desenho"] = copy.deepcopy(base)
    f["fail-vazio"] = {}
    f["fail-lane-vazia"] = _mut(base, lambda d: d.update(lane=""))
    f["fail-authorizes-string-false"] = _mut(
        base, lambda d: d.update(authorizes="false"))
    f["fail-authorizes-true"] = _mut(base, lambda d: d.update(authorizes=True))
    f["fail-flashable-true"] = _mut(base, lambda d: d.update(flashable=True))
    f["fail-hw-bool"] = _mut(base, lambda d: d.update(hw=True))
    f["fail-hw-um"] = _mut(base, lambda d: d.update(hw=1))
    f["fail-hw-negativo"] = _mut(base, lambda d: d.update(hw=-1))
    f["fail-rc-nao-zero"] = _mut(base, lambda d: d.update(rc=1))
    f["fail-rc-bool"] = _mut(base, lambda d: d.update(rc=False))
    f["fail-placar-inflado"] = _mut(
        base, lambda d: d["placar"].update(feitos=55))
    f["fail-gate-promovido"] = _mut(
        base, lambda d: d["gates"][0].update(estado="cumprido"))
    f["fail-gates-cumpridos-nao-vazio"] = _mut(
        base, lambda d: d.update(gates_cumpridos=["G0"]))
    f["fail-presenca-inventada"] = _mut(
        base, lambda d: d["presenca"].update(config_livepatch=True))
    f["fail-presenca-string"] = _mut(
        base, lambda d: d["presenca"].update(interface_sysfs="presente"))
    f["fail-patch-aplicado"] = _mut(
        base, lambda d: d["patch"].update(aplicado=True))
    f["fail-patch-aplicado-string-false"] = _mut(
        base, lambda d: d["patch"].update(aplicado="false"))
    f["fail-quantidade-um"] = _mut(
        base, lambda d: d["patch"].update(quantidade_aplicada=1))
    f["fail-quantidade-bool"] = _mut(
        base, lambda d: d["patch"].update(quantidade_aplicada=False))
    f["fail-quantidade-negativa"] = _mut(
        base, lambda d: d["patch"].update(quantidade_aplicada=-1))
    f["fail-modulo-carregado"] = _mut(
        base, lambda d: d["patch"].update(modulo_carregado=True))
    f["fail-transicao"] = _mut(
        base, lambda d: d["patch"].update(transicao_em_andamento=True))
    f["fail-sha-inventado"] = _mut(
        base, lambda d: d["patch"].update(sha256="a" * 64))
    f["fail-assinatura-inventada"] = _mut(
        base, lambda d: d["patch"].update(assinatura="assinado"))
    f["fail-duplica-kexec9"] = _mut(
        base, lambda d: d["relacao_kexec"].update(duplica_kexec9=True))
    f["fail-livepatch-substitui-kexec"] = _mut(
        base,
        lambda d: d["relacao_kexec"].update(livepatch_substitui_kexec=True))
    f["fail-kexec-substitui-livepatch"] = _mut(
        base,
        lambda d: d["relacao_kexec"].update(kexec_substitui_livepatch=True))
    f["fail-ambos-atalho"] = _mut(
        base, lambda d: d["relacao_kexec"].update(ambos_sao_atalho_flash=True))
    f["fail-lane-referencia-errada"] = _mut(
        base, lambda d: d["relacao_kexec"].update(lane_referencia="outra"))
    f["fail-decisao-autorizada"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(autorizado_agora=True))
    f["fail-decisao-sem-gates"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(exige_gates=False))
    f["fail-decisao-caminho-trocado"] = _mut(
        base,
        lambda d: d["decisao_desenho"][3].update(
            caminho_desenho="livepatch-candidato-teorico"))
    f["fail-decisao-reboot-trocado"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(reboot_no_desenho=True))
    f["fail-decisao-ordem-bool"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(ordem=False))
    f["fail-resumo-cenarios-errado"] = _mut(
        base, lambda d: d["resumo"].update(cenarios=99))
    f["fail-resumo-autorizados"] = _mut(
        base, lambda d: d["resumo"].update(autorizados_agora=1))
    f["fail-atalho-flash-true"] = _mut(
        base, lambda d: d["politica"].update(atalho_flash_permitido=True))
    f["fail-assinatura-nao-exigida"] = _mut(
        base, lambda d: d["politica"].update(assinatura_exigida=False))
    f["fail-acoes-agora"] = _mut(
        base, lambda d: d.update(acoes_agora=["habilitar-patch"]))
    f["fail-proibicao-removida"] = _mut(
        base, lambda d: d.update(
            acoes_proibidas=[a for a in d["acoes_proibidas"]
                             if a != "habilitar-patch"]))
    f["fail-campo-extra"] = _mut(base, lambda d: d.update(extra=1))
    f["fail-veredito-promovido"] = _mut(
        base, lambda d: d.update(veredito="pronto-para-livepatch"))
    f["fail-lacunas-vazias"] = _mut(base, lambda d: d.update(lacunas=[]))
    f["fail-contrabando"] = _mut(
        base, lambda d: d["lacunas"].append("executar insmod patch agora"))
    return f
