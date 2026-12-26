"""Desenho offline de namespaces (w15-73-namespaces15, kernel 7.3 rodin).

Eixo: desenho de presenca null, sem container alegado. Namespace isola
uma vista de recurso; nao e container, nao e fronteira de seguranca
sozinho e nao substitui cgroup (w9-73-cgroup9) nem LSM (w9-73-lsm9),
lanes referenciadas e nao duplicadas. Presenca no 7.3/rodin nao
conferida: null honesto. Nenhum namespace/container criado aqui.
"""
import copy

LANE = "w15-73-namespaces15"
KERNEL = "7.3"
DISPOSITIVO = "rodin"
SOC = "MT6899"
VEREDITO_TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
LANE_CGROUP_REFERENCIA = "w9-73-cgroup9"
LANE_LSM_REFERENCIA = "w9-73-lsm9"
GATES = ["G0", "G1", "G2", "G3", "G4", "G5"]
ACOES_PROIBIDAS = [
    "criar-namespace-agora",
    "entrar-namespace-existente",
    "criar-container-agora",
    "user-ns-nao-privilegiado-sem-avaliacao",
    "mapeamento-uid-sem-revisao",
    "mount-ns-com-propagacao-sem-revisao",
    "net-ns-com-rede-sem-revisao",
    "namespace-como-fronteira-unica",
    "namespace-como-atalho-flash",
    "bypass-vbmeta",
    "escrita-ufs",
    "troca-slot",
]
# Oito tipos classicos; isola_desenho e conceitual generico, presenca
# de cada um no 7.3/rodin segue null (nao conferida nesta lane).
TIPOS = [
    {"tipo": "mount", "isola_desenho": "pontos-de-montagem"},
    {"tipo": "uts", "isola_desenho": "hostname-e-dominio"},
    {"tipo": "ipc", "isola_desenho": "sysv-ipc-e-posix-mq"},
    {"tipo": "pid", "isola_desenho": "numeracao-de-pids"},
    {"tipo": "net", "isola_desenho": "pilha-de-rede"},
    {"tipo": "user", "isola_desenho": "uid-gid-e-capacidades"},
    {"tipo": "cgroup", "isola_desenho": "vista-da-hierarquia-cgroup"},
    {"tipo": "time", "isola_desenho": "relogios-monotonico-e-boottime"},
]
# Tabela de decisao de desenho: nenhuma linha cria nada agora.
DECISAO = [
    {"cenario": "vista-de-montagem-separada",
     "caminho_desenho": "mount-ns-candidato-teorico",
     "cria_container_no_desenho": False},
    {"cenario": "hostname-separado",
     "caminho_desenho": "uts-ns-candidato-teorico",
     "cria_container_no_desenho": False},
    {"cenario": "rede-separada",
     "caminho_desenho": "net-ns-candidato-teorico",
     "cria_container_no_desenho": False},
    {"cenario": "mapeamento-uid-sem-privilegio",
     "caminho_desenho": "user-ns-exige-avaliacao-reforcada",
     "cria_container_no_desenho": False},
    {"cenario": "container-completo",
     "caminho_desenho": "exige-conjunto-namespace-cgroup-lsm-com-gates",
     "cria_container_no_desenho": True},
    {"cenario": "isolamento-urgente-sem-gates",
     "caminho_desenho": "nenhum-atalho-bloqueado",
     "cria_container_no_desenho": False},
]


def build_matriz():
    tipos = []
    for ordem, linha in enumerate(TIPOS):
        tipos.append({
            "ordem": ordem,
            "tipo": linha["tipo"],
            "isola_desenho": linha["isola_desenho"],
            "presenca": None,
            "criado_agora": False,
            "exige_gates": True,
        })
    decisao = []
    for ordem, linha in enumerate(DECISAO):
        decisao.append({
            "ordem": ordem,
            "cenario": linha["cenario"],
            "caminho_desenho": linha["caminho_desenho"],
            "cria_container_no_desenho":
                linha["cria_container_no_desenho"],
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
            "config_namespaces": None,
            "config_uts_ns": None,
            "config_ipc_ns": None,
            "config_user_ns": None,
            "config_pid_ns": None,
            "config_net_ns": None,
            "config_time_ns": None,
            "suporte_criacao_namespace": None,
            "suporte_entrada_namespace": None,
            "proc_self_ns": None,
            "sysctl_max_user_namespaces": None,
            "user_ns_nao_privilegiado": None,
        },
        "tipos": tipos,
        # Sem container alegado: estado explicito, nao ausencia.
        "container": {
            "criado": False,
            "quantidade_criada": 0,
            "processo_em_namespace_novo": False,
            "runtime": None,
            "imagem": None,
            "nome": None,
            "id": None,
            "rootfs": None,
            "rede": None,
            "pid_init": None,
        },
        # Namespace != container != cgroup != LSM.
        "relacao": {
            "lane_cgroup_referencia": LANE_CGROUP_REFERENCIA,
            "lane_lsm_referencia": LANE_LSM_REFERENCIA,
            "duplica_cgroup9": False,
            "duplica_lsm9": False,
            "namespace_eh_container": False,
            "namespace_sozinho_eh_fronteira_seguranca": False,
            "container_exige_mais_que_namespace": True,
            "namespace_substitui_cgroup": False,
            "namespace_substitui_lsm": False,
        },
        "politica": {
            "presenca_exige_conferencia": True,
            "user_ns_exige_avaliacao_privilegio": True,
            "mapeamento_uid_exige_revisao": True,
            "rede_ns_exige_revisao": True,
            "propagacao_mount_exige_revisao": True,
            "container_agora_permitido": False,
            "atalho_flash_permitido": False,
            "atalho_boot_permitido": False,
        },
        "decisao_desenho": decisao,
        "resumo": {
            "tipos": len(tipos),
            "cenarios": len(decisao),
            "autorizados_agora": 0,
            "namespaces_criados": 0,
            "containers_criados": 0,
        },
        "acoes_proibidas": list(ACOES_PROIBIDAS),
        "acoes_agora": [],
        "lacunas": [
            "presenca de namespaces no 7.3/rodin nao conferida: null",
            "nenhum namespace ou container criado nesta lane",
            "user ns nao privilegiado e sysctl nao conferidos",
            "namespace sozinho nao e fronteira de seguranca",
            "cgroup e LSM sao das lanes de referencia, nao duplicados",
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
        base, lambda d: d["presenca"].update(config_user_ns=True))
    f["fail-presenca-string"] = _mut(
        base, lambda d: d["presenca"].update(proc_self_ns="presente"))
    f["fail-sysctl-inventado"] = _mut(
        base, lambda d: d["presenca"].update(
            sysctl_max_user_namespaces=15000))
    f["fail-tipo-presenca-inventada"] = _mut(
        base, lambda d: d["tipos"][5].update(presenca=True))
    f["fail-tipo-criado-agora"] = _mut(
        base, lambda d: d["tipos"][0].update(criado_agora=True))
    f["fail-tipo-sem-gates"] = _mut(
        base, lambda d: d["tipos"][0].update(exige_gates=False))
    f["fail-tipo-ordem-bool"] = _mut(
        base, lambda d: d["tipos"][0].update(ordem=False))
    f["fail-tipo-removido"] = _mut(
        base, lambda d: d.update(tipos=d["tipos"][:-1]))
    f["fail-tipo-trocado"] = _mut(
        base, lambda d: d["tipos"][4].update(tipo="user"))
    f["fail-container-criado"] = _mut(
        base, lambda d: d["container"].update(criado=True))
    f["fail-container-string-false"] = _mut(
        base, lambda d: d["container"].update(criado="false"))
    f["fail-container-quantidade-um"] = _mut(
        base, lambda d: d["container"].update(quantidade_criada=1))
    f["fail-container-quantidade-bool"] = _mut(
        base, lambda d: d["container"].update(quantidade_criada=False))
    f["fail-container-quantidade-negativa"] = _mut(
        base, lambda d: d["container"].update(quantidade_criada=-1))
    f["fail-processo-namespace-novo"] = _mut(
        base, lambda d: d["container"].update(
            processo_em_namespace_novo=True))
    f["fail-runtime-inventado"] = _mut(
        base, lambda d: d["container"].update(runtime="runtime-x"))
    f["fail-imagem-inventada"] = _mut(
        base, lambda d: d["container"].update(imagem="imagem-x"))
    f["fail-namespace-eh-container"] = _mut(
        base, lambda d: d["relacao"].update(namespace_eh_container=True))
    f["fail-fronteira-unica"] = _mut(
        base, lambda d: d["relacao"].update(
            namespace_sozinho_eh_fronteira_seguranca=True))
    f["fail-duplica-cgroup9"] = _mut(
        base, lambda d: d["relacao"].update(duplica_cgroup9=True))
    f["fail-substitui-lsm"] = _mut(
        base, lambda d: d["relacao"].update(namespace_substitui_lsm=True))
    f["fail-lane-referencia-errada"] = _mut(
        base, lambda d: d["relacao"].update(lane_cgroup_referencia="outra"))
    f["fail-decisao-autorizada"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(
            autorizado_agora=True))
    f["fail-decisao-sem-gates"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(exige_gates=False))
    f["fail-decisao-caminho-trocado"] = _mut(
        base, lambda d: d["decisao_desenho"][3].update(
            caminho_desenho="mount-ns-candidato-teorico"))
    f["fail-decisao-container-trocado"] = _mut(
        base, lambda d: d["decisao_desenho"][0].update(
            cria_container_no_desenho=True))
    f["fail-resumo-tipos-errado"] = _mut(
        base, lambda d: d["resumo"].update(tipos=99))
    f["fail-resumo-autorizados"] = _mut(
        base, lambda d: d["resumo"].update(autorizados_agora=1))
    f["fail-resumo-containers"] = _mut(
        base, lambda d: d["resumo"].update(containers_criados=1))
    f["fail-container-agora-permitido"] = _mut(
        base, lambda d: d["politica"].update(container_agora_permitido=True))
    f["fail-user-ns-sem-avaliacao"] = _mut(
        base, lambda d: d["politica"].update(
            user_ns_exige_avaliacao_privilegio=False))
    f["fail-acoes-agora"] = _mut(
        base, lambda d: d.update(acoes_agora=["criar-container-agora"]))
    f["fail-proibicao-removida"] = _mut(
        base, lambda d: d.update(
            acoes_proibidas=[a for a in d["acoes_proibidas"]
                             if a != "criar-container-agora"]))
    f["fail-campo-extra"] = _mut(base, lambda d: d.update(extra=1))
    f["fail-veredito-promovido"] = _mut(
        base, lambda d: d.update(veredito="pronto-para-container"))
    f["fail-lacunas-vazias"] = _mut(base, lambda d: d.update(lacunas=[]))
    f["fail-contrabando"] = _mut(
        base, lambda d: d["lacunas"].append("executar unshare agora"))
    return f
