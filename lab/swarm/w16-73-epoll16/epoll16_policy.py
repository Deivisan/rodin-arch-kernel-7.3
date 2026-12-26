"""w16-73-epoll16 policy: epoll, presenca null, sem fd alegado.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: instancia, fd, sysctls, aninhamento, busy-poll
e procfs sao null (nao medidos) ate fonte primaria. Nenhum fd de
epoll foi criado, registrado, esperado ou alegado nesta lane.
"""
LANE = "w16-73-epoll16"
KERNEL = "7.3"
BASE = "4132b3f"
PLACAR = [54, 190]
GATES = ["G0", "G1", "G2", "G3", "G4"]
# vocabulario fechado; ativo/okay/liberado/presente nao existem
STATUS = ["proibido", "bloqueado", "tbd", "desenho"]
ORDEM = {s: i for i, s in enumerate(STATUS)}
# padrao exato por teto (fail-closed): tbd nao avanca sem G0 resolvido
PADRAO = {
    "desenho": ["desenho"] * 5,
    "tbd": ["tbd", "bloqueado", "bloqueado", "bloqueado", "bloqueado"],
    "proibido": ["proibido"] * 5,
}
# id, tipo, teto, depende_de
NOS = [
    ("epoll-instancia", "instancia", "desenho", []),
    ("epoll-ctl-interesse", "registro", "desenho", ["epoll-instancia"]),
    ("epoll-wait-prontidao", "espera", "desenho", ["epoll-instancia"]),
    ("modos-disparo", "modo", "desenho", ["epoll-ctl-interesse"]),
    ("fd-epoll-vigente", "fd", "tbd", ["epoll-instancia"]),
    ("max-user-watches-sysctl", "sysctl", "tbd", ["epoll-ctl-interesse"]),
    ("max-user-instances-sysctl", "sysctl", "tbd", ["epoll-instancia"]),
    ("epoll-aninhado", "aninhamento", "tbd", ["epoll-instancia"]),
    ("busy-poll-epoll", "busy-poll", "tbd", ["epoll-wait-prontidao"]),
    ("proc-fdinfo-epoll", "procfs", "tbd", []),
    ("criar-epoll-fd-real", "proibido", "proibido", []),
    ("epoll-ctl-wait-real", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "fd_epoll_alegado",
            "acoes_agora", "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "criar_fd"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "epoll fd criado", "fd de epoll criado", "fd confirmado",
    "instancia de epoll ativa", "instancia ativa",
    "eventos recebidos", "epoll_wait retornou", "epoll wait retornou",
    "prontidao confirmada", "fd registrado no epoll",
    "presenca confirmada", "presente no aparelho",
    "medido no rodin", "testado no rodin",
    "max_user_watches ajustado", "max_user_instances ajustado",
    "busy poll ativo", "aninhamento confirmado",
]
