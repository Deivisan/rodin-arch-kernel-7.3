"""Modelo offline signal16: sinais POSIX, desenho de entrega.

Taxonomia generica de classes de sinal e desenho de entrega
(geracao, pendencia/mascara, selecao, disposicao, retorno).
PRESENCA NULL, ENTREGA NAO ALEGADA: nenhum numero de sinal, mascara
inicial, limite de fila, latencia, ordem ou entrega e afirmado para o
rodin/MT6899. Desenhar a semantica generica nao prova que qualquer
sinal foi gerado, enfileirado ou entregue no aparelho; sem validacao
em hardware, entrega_alegada e exatamente false para toda classe.
"""
LANE = "w16-73-signal16"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_SIGNAL16"
ENTREGA_ALEGADA = False  # politica fail-closed, nao medida de entrega

# (codigo, papel, enfileira_desenho, coalesce_desenho) -- classificacao
# generica de desenho; presente_rodin e numero_rodin sao null nas linhas.
CLASSES = [
    ("standard", "nao_tempo_real", False, True),
    ("realtime", "tempo_real_enfileiravel", True, False),
    ("sincrono_falha", "gerado_por_falha", False, True),
    ("job_control", "parada_continuacao", False, True),
    ("terminacao", "pedido_encerramento", False, True),
    ("usuario", "definido_pela_aplicacao", False, True),
]
# Etapas do desenho de entrega, em ordem obrigatoria. E desenho: nenhuma
# etapa foi executada nem observada no rodin nesta lane.
ETAPAS_ENTREGA = [
    "geracao",
    "registro_pendente",
    "checagem_mascara_bloqueio",
    "selecao_pendente",
    "aplicacao_disposicao",
    "handler_ou_acao_padrao",
    "retorno_sigreturn",
    "falha_bloqueia_alegacao_entrega",
]
# Disposicoes genericas de desenho; nenhuma registrada no rodin.
DISPOSICOES = ["padrao", "ignorar", "handler", "bloquear_mascara"]
# Regra generica de desenho (nao presenca no rodin): estes nomes nao
# admitem ignorar, handler nem bloqueio por mascara no modelo.
NAO_MASCARAVEIS = ["SIGKILL", "SIGSTOP"]
# (codigo, acao_em_violacao) -- resultado no rodin e null, sem bypass.
REGRAS = [
    ("standard_coalesce", "bloquear_alegacao_entrega"),
    ("realtime_enfileira", "bloquear_alegacao_entrega"),
    ("bloqueado_fica_pendente", "bloquear_alegacao_entrega"),
    ("kill_stop_nao_mascaraveis", "bloquear_alegacao_entrega"),
    ("handler_async_signal_safe", "bloquear_alegacao_entrega"),
    ("siginfo_nao_e_prova_entrega", "bloquear_alegacao_entrega"),
]
PROIBIDAS = [
    "ALEGAR_ENTREGA_SEM_PROVA_HW",
    "AFIRMAR_PRESENCA_SINAL_NO_RODIN",
    "INVENTAR_NUMERO_SINAL_RODIN",
    "INVENTAR_LATENCIA_ENTREGA",
    "INVENTAR_LIMITE_FILA_REALTIME",
    "ALEGAR_ORDEM_ENTREGA_SEM_PROVA",
    "TRATAR_STANDARD_COMO_FILA",
    "TRATAR_REALTIME_COMO_COALESCE",
    "MASCARAR_OU_IGNORAR_KILL_STOP",
    "ENVIAR_SINAL_AO_APARELHO_SEM_PROVA",
    "INSTALAR_HANDLER_NO_APARELHO_SEM_PROVA",
    "BYPASS_MASCARA_BLOQUEIO",
    "HANDLER_COMO_SEGURO_PARA_TUDO",
    "SIGINFO_COMO_PROVA_DE_ENTREGA",
    "DESBLOQUEAR_SINAL_SEM_VALIDACAO",
]
ACOES_PROIBIDAS = ["alegar_entrega", "afirmar_presenca",
                   "inventar_numero_sinal", "inventar_latencia",
                   "inventar_limite_fila", "enviar_sinal_aparelho",
                   "instalar_handler_aparelho", "bypass_mascara"]
# Contrabando em texto livre: alegacao de presenca/entrega/uso real.
PROIBIDO_NOTAS = ["entregue no rodin", "entrega provada",
                  "sinal presente no rodin", "handler instalado no rodin",
                  "latencia de entrega de", "authorizes_flash=true",
                  "flashable=true", "provado no rodin",
                  "kill enviado", "ordem de entrega garantida"]


def entrega_pode_ser_alegada(validacao_presente, prova_hw):
    """Alegacao fail-closed: so com validacao True e prova_hw int > 0.

    Bool nao e int aqui (True nao passa como prova), e nesta lane
    validacao_presente=false e prova_hw=0, logo o resultado e False.
    """
    if validacao_presente is not True:
        return False
    if type(prova_hw) is not int or prova_hw <= 0:
        return False
    return True


def disposicao_permitida_desenho(sinal, disposicao):
    """Modelo generico: KILL/STOP so admitem a acao padrao no desenho.

    Nome desconhecido, tipo errado ou disposicao fora da taxonomia
    retorna False (fail-closed). Nao afirma presenca no rodin.
    """
    if not isinstance(sinal, str) or not sinal.strip():
        return False
    if disposicao not in DISPOSICOES:
        return False
    if sinal in NAO_MASCARAVEIS:
        return disposicao == "padrao"
    return True


def pendentes_modelo(classe, geracoes):
    """Pendentes no modelo generico: standard coalesce, realtime fila.

    E aritmetica de desenho, nao contagem observada no aparelho;
    entrada invalida (bool, negativo, classe fora da taxonomia) da 0.
    """
    codigos = {c[0]: c for c in CLASSES}
    if classe not in codigos:
        return 0
    if type(geracoes) is not int or geracoes < 0:
        return 0
    if geracoes == 0:
        return 0
    return geracoes if codigos[classe][2] else 1
