"""Matriz canonica w16-73-net16: desenho de presenca do net core.

Net core aqui e vocabulario de perguntas, nao medicao: superficie,
subsistema ou fila listado nao prova presenca no rodin/MT6899, e nenhum
trafego (throughput, pacotes, drops, latencia de fila) e alegado.
Toda celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo ortogonal as lanes net anteriores, sem duplicar nenhuma:
w1-73-net foi snapshot de interfaces/contadores num instante;
w3-73-net3 foi plano de controle (routing/nft/DNS/VPN/tethering);
w8-73-net8 foi a serie temporal (monotonicidade/epoch/carrier/delta).
Esta lane julga a presenca do nucleo de rede em si (superficies,
config candidata, subsistemas core, filas, metricas e operacoes)
antes de qualquer interface, contador ou serie. Sem endereco,
sem identidade, sem pacote: agregado de desenho viaja, trafego nao.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhum trafego "
                "nem metrica medida alegada")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("sys_class_net", "/sys/class/net listagem de dispositivos de rede"),
    ("proc_net_dev", "/proc/net/dev campos por dispositivo como vocabulario"),
    ("proc_net_softnet_stat", "/proc/net/softnet_stat campos do backlog core"),
    ("trace_net_core", "trace events net: net_dev_queue e napi_poll"),
    ("proc_sys_net_core", "/proc/sys/net/core sysctls do nucleo de rede"),
    ("sysfs_net_queues", "sysfs queues rx/tx por dispositivo como vocabulario"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_net", "config_net_ns", "config_net_sched",
                  "config_net_rx_busy_poll", "config_netpoll",
                  "config_rps_candidato", "config_gro_candidato",
                  "evidencia_ref"]
# Subsistemas do net core como perguntas de presenca apenas: nome
# generico conhecido nao prova subsistema ativo nem instancia neste
# kernel, e nao nomeia interface, driver ou endereco algum.
SUBSISTEMAS = ["net_device", "net_namespace", "sk_buff", "napi",
               "qdisc_core", "gro", "gso", "rps_rfs", "xps", "busy_poll"]
# Filas do core como perguntas de presenca apenas: sem pendencia, sem
# profundidade e sem relacao com dispositivo algum alegados. Serie
# temporal de contador/carrier e w8-73-net8 e nao entra aqui.
FILAS = ["fila_rx_core", "fila_tx_core", "backlog_core", "fila_qdisc"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhum
# trafego (throughput, pacotes por segundo, drops, latencia) alegado.
METRICAS = ["throughput_rx", "throughput_tx", "pacotes_por_segundo",
            "drops_core", "latencia_fila", "uso_cpu_rx",
            "profundidade_backlog"]
OPERACAO_CELULAS = ["register_netdev", "unregister_netdev",
                    "napi_schedule", "napi_complete", "dev_queue_xmit",
                    "netif_rx", "gro_receive", "evidencia_ref"]
REGRAS = [
    ("n1", "superficie listada nao prova presenca nem campo legivel"),
    ("n2", "subsistema nomeado nao prova subsistema ativo no rodin"),
    ("n3", "fila desenhada nao prova fila criada nem pendente"),
    ("n4", "operacao desenhada nao prova transmissao nem recepcao"),
    ("n5", "config candidata nao prova valor compilado nem sysctl real"),
    ("n6", "net core de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "throughput inventado vira promessa falsa de desempenho"),
    ("r2", "drop chutado mascara fila cheia e CPU de recepcao saturada"),
    ("r3", "napi assumido promete poll que talvez nao exista"),
    ("r4", "gro/gso assumidos escondem offload sem fonte no driver"),
    ("r5", "ausencia assumida do core fecha investigacao que nem abriu"),
    ("r6", "sysctl de outro aparelho tratado como ajuste do rodin"),
]
