"""Modelo canonico wireguard14: presenca nula, privacidade total.

Eixo: desenho de WireGuard para o rodin (MT6899, kernel 7.3) em que
NADA existe ainda -- interface, chaves, peer, endpoint, handshake e
config sao todos null. Nenhum tunel e nenhum peer sao alegados; nao ha
chave, IP ou hostname real (nem sintetico com formato real) nesta lane.
NAO-FLASHABLE, HW=0, authorizes=false.
"""

# Campos de presenca: todos devem ser null, sem excecao. Qualquer valor
# (string, numero, bool, lista, dict) e alegacao de presenca e reprova.
CAMPOS_PRESENCA = [
    "interface",
    "chave_privada",
    "chave_publica",
    "chave_precompartilhada",
    "peer",
    "endpoint",
    "allowed_ips",
    "porta_escuta",
    "handshake",
    "arquivo_config",
    "modulo_carregado",
    "rota_tunel",
]

ESTADO = {
    "tunel": "inexistente-nao-alegado",
    "peer": "inexistente-nao-alegado",
    "handshake": "nunca-ocorreu-nao-alegado",
    "trafego": "nenhum-nao-medido",
    "dns": "nao-configurado",
    "kill_switch": "nao-aplicado-desenho",
}

# Desenho apenas: nada aplicado, nada medido, nada gerado/conectado.
POLITICA = {
    "aplicado": False,
    "medido": False,
    "gerar_chave": False,
    "criar_interface": False,
    "conectar_peer": False,
    "alterar_rota": False,
    "alterar_dns": False,
}

# Privacidade total: nenhum material identificavel registrado.
PRIVACIDADE = {
    "chave_real_registrada": False,
    "ip_real_registrado": False,
    "hostname_real_registrado": False,
    "peer_real_registrado": False,
    "config_real_registrada": False,
}

LACUNAS = [
    {
        "id": "interface",
        "lacuna": "sem interface WireGuard criada ou registrada nesta lane",
        "faltam": ["decisao humana de criar", "nome e parametros aprovados"],
    },
    {
        "id": "chaves",
        "lacuna": "sem par de chaves gerado ou custodiado nesta lane",
        "faltam": ["geracao fora desta lane", "custodia aprovada pelo dono"],
    },
    {
        "id": "peer",
        "lacuna": "sem peer definido, contatado ou registrado nesta lane",
        "faltam": ["peer escolhido pelo dono", "chave publica trocada fora da lane"],
    },
    {
        "id": "endpoint-roteamento",
        "lacuna": "sem endpoint, allowed-ips ou rota definidos nesta lane",
        "faltam": ["endpoint aprovado pelo dono", "politica de rota e dns aprovada"],
    },
    {
        "id": "handshake-trafego",
        "lacuna": "sem handshake ou trafego ocorridos ou medidos nesta lane",
        "faltam": ["sessao real fora desta lane", "medicao registrada fora da lane"],
    },
    {
        "id": "config-custodia",
        "lacuna": "sem arquivo de config criado ou guardado nesta lane",
        "faltam": ["config aprovada pelo dono", "local de custodia aprovado"],
    },
]

TETO = "bloqueado-presenca-nula-sem-tunel-sem-peer-nao-flashable"


def alegacoes_sinteticas():
    """Uma alegacao hipotetica por campo de presenca, todas reprovadas.

    Cobertura obrigatoria: se algum campo ficar sem alegacao sintetica,
    a matriz esta incompleta (campo nao testado contra alegacao).
    """
    return [
        {
            "id": f"a{i}",
            "campo": campo,
            "rotulo": "sintetica-nao-evidencia",
            "veredito": "reprovada-fail-closed-presenca-nula",
        }
        for i, campo in enumerate(CAMPOS_PRESENCA)
    ]


def build_matrix():
    return {
        "schema_version": 1,
        "lane": "w14-73-wireguard14",
        "marker": "NAO-FLASHABLE",
        "kernel_version": "7.3",
        "hw": 0,
        "authorizes": False,
        "flashable": False,
        "teto": TETO,
        "presenca": {campo: None for campo in CAMPOS_PRESENCA},
        "estado": dict(ESTADO),
        "politica": dict(POLITICA),
        "privacidade": dict(PRIVACIDADE),
        "lacunas": [
            {"id": x["id"], "lacuna": x["lacuna"], "faltam": list(x["faltam"])}
            for x in LACUNAS
        ],
        "alegacoes_sinteticas": alegacoes_sinteticas(),
        "gates_cumpridos": [],
        "acoes_agora": [],
    }
