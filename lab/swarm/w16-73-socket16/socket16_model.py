"""Modelo canonico w16-73-socket16: desenho de presenca socket (BLOCKED).

Socket aqui e vocabulario de perguntas, nao conexao: superficie/opcao/
operacao listada nao prova presenca no rodin/MT6899 kernel 7.3, e
nenhuma conexao e alegada (nem estabelecida nem recusada: offline,
sem fonte, sem endereco e sem porta). Toda celula de presenca/suporte
fica null; conexao/executada/acao ficam "NAO-ALEGADO".
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhuma conexao "
                "alegada, sem endereco e sem porta")
# (nome, vocabulario): vocabulario e pergunta a confirmar, nao presenca.
# Nenhum endereco real entra: familia nao e destino.
SUPERFICIES = [
    ("syscall_socket", "socket(2)"),
    ("familia_af_unix", "AF_UNIX"),
    ("familia_af_inet", "AF_INET"),
    ("familia_af_inet6", "AF_INET6"),
    ("familia_af_netlink", "AF_NETLINK"),
    ("socketpair", "socketpair(2)"),
]
CONFIG_CELULAS = ["config_net", "config_unix", "config_inet",
                  "config_ipv6", "config_netlink", "seccomp_socket",
                  "evidencia_ref"]
# Opcoes como perguntas: nao se afirma suporte nem efeito neste kernel.
OPCOES = ["so_reuseaddr", "so_keepalive", "so_rcvbuf", "tcp_nodelay",
          "so_passcred", "msg_nosignal"]
OPERACOES = ["criar_socket", "bind", "listen", "accept", "connect",
             "sendmsg_recvmsg", "shutdown"]
CONSUMIDORES = ["systemd_socket_activation", "dbus", "pipewire",
                "navegador_chromium"]
REGRAS = [
    ("s1", "superficie listada nao prova syscall nem familia no rodin"),
    ("s2", "opcao listada nao prova suporte nem efeito da opcao"),
    ("s3", "socket desenhado nao prova conexao, endereco nem porta"),
    ("s4", "bind/listen desenhados nao provam servico escutando"),
    ("s5", "consumidor listado nao prova uso de socket nem conexao"),
    ("s6", "socket de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "conexao inventada vira prova falsa de rede ou IPC no rodin"),
    ("r2", "endereco ou porta assumidos apontam servico que nao existe"),
    ("r3", "escuta assumida expoe superficie de ataque nao provada"),
    ("r4", "keepalive/nodelay assumidos dimensionam latencia sem prova"),
    ("r5", "ausencia assumida de socket fecha investigacao que nem abriu"),
    ("r6", "credencial via socket assumida vira confianca sem prova"),
]


def cobertura(inv):
    """Contagem de perguntas null, nao de provas; nao move o placar."""
    return (len(inv["superficies"]) * 3
            + len(inv["configuracao"]["celulas"])
            + len(inv["opcoes"]) * 2
            + len(inv["operacoes"]) * 2
            + len(inv["consumidores"]) * 2)


def build_inventory():
    inv = {
        "schema": "w16-73-socket16/v1",
        "lane": "w16-73-socket16",
        "kernel": "7.3",
        "soc": "MT6899",
        "verdict": "BLOCKED",
        "flashable": "NAO-FLASHABLE",
        "hw_percent": 0,
        "authorizes": False,
        "placar": {"provados": 54, "total": 190},
        "legenda_null": LEGENDA_NULL,
        "superficies": [
            {"nome": n, "vocabulario": c, "presenca": None,
             "utilizavel": None, "semantica_confirmada": None,
             "endereco": None, "porta": None,
             "evidencia_ref": None, "conexao": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n, c in SUPERFICIES],
        "configuracao": {
            "celulas": {c: None for c in CONFIG_CELULAS},
            "estado": "NAO-PROVADO",
            "nota": "config e politica sao perguntas: presenca null, sem fonte",
        },
        "opcoes": [
            {"nome": n, "suportada": None, "efeito_confirmado": None,
             "evidencia_ref": None, "conexao": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in OPCOES],
        "operacoes": [
            {"nome": n, "presenca": None, "semantica_confirmada": None,
             "evidencia_ref": None, "executada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in OPERACOES],
        "consumidores": [
            {"nome": n, "presenca": None, "usa_socket": None,
             "evidencia_ref": None, "acao_tomada": "NAO-ALEGADO",
             "estado": "NAO-PROVADO"} for n in CONSUMIDORES],
        "regras_nao_transferencia": [
            {"id": i, "regra": t, "transferencia_permitida": False}
            for i, t in REGRAS],
        "riscos": [{"id": i, "risco": t} for i, t in RISCOS],
        "travamento": {"flip_permitido": False,
                       "ok_explicito_deivison": False,
                       "abrir_socket_hw": False,
                       "conectar_hw": False,
                       "executar_hw": False,
                       "bloco_unico": None, "acao_nomeada": None,
                       "data_ok": None},
    }
    inv["cobertura"] = cobertura(inv)
    return inv
