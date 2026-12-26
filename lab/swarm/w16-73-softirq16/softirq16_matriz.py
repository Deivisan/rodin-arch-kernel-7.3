"""Matriz canonica w16-73-softirq16: desenho de presenca softirq/tasklet.

Softirq/tasklet aqui e vocabulario de perguntas, nao medicao: superficie,
vetor ou tasklet listado nao prova presenca no rodin/MT6899, e nenhuma
contagem, backlog ou latencia (entrada, execucao, agendamento) e alegada.
Toda celula de presenca/valor fica null; medido/executado ficam
"NAO-ALEGADO" (nem true nem false: offline, nenhum dos dois tem fonte).

Eixo ortogonal a irq12 (affinity/wake/GIC), sched9 e timer12: esta lane
julga a presenca do bottom-half softirq/tasklet em si (superficies,
config candidata, vetores, tasklets, metricas e operacoes) antes de
qualquer relacao com IRQ, escalonador ou timer.
"""
LEGENDA_NULL = ("NAO-PROVADO: sem evidencia; presenca e comportamento nao "
                "afirmados (nem existe nem nao existe); nenhuma contagem "
                "nem latencia medida alegada")
# (nome, vocabulario): caminho/campo e pergunta a confirmar, nao presenca.
SUPERFICIES = [
    ("proc_softirqs", "/proc/softirqs contadores por vetor e CPU"),
    ("proc_stat_softirq", "/proc/stat linha softirq"),
    ("trace_softirq", "trace events irq/softirq_entry e softirq_exit"),
    ("threads_ksoftirqd", "threads ksoftirqd por CPU na lista de processos"),
    ("dmesg_softirq", "linhas softirq/ksoftirqd no log do kernel"),
    ("proc_cmdline", "/proc/cmdline parametro threadirqs candidato"),
]
# Nomes de config sao candidatos de vocabulario: nao se afirma que
# existam na arvore 7.3 do rodin, nem valor =y/=n/numero.
CONFIG_CELULAS = ["config_preempt_rt", "config_preempt_dynamic",
                  "config_threadirqs", "config_irq_time_accounting",
                  "config_trace_irqflags", "config_debug_atomic_sleep",
                  "config_rcu_nocb_cpu", "evidencia_ref"]
# Classes de softirq como perguntas de presenca apenas: nome generico
# conhecido nao prova vetor ativo nem contagem neste kernel.
VETORES = ["hi", "timer", "net_tx", "net_rx", "block", "irq_poll",
           "tasklet", "sched", "hrtimer", "rcu"]
# Tasklets como perguntas de presenca apenas: sem pendencia, sem
# agendamento e sem relacao com driver algum alegados.
TASKLETS = ["tasklet_classico", "tasklet_hi", "tasklet_por_cpu",
            "tasklet_threaded_candidato"]
# Metricas: desenho de campos a confirmar. Valor sempre null; nenhuma
# contagem nem latencia (de entrada, execucao ou agendamento) alegada.
METRICAS = ["contagem_por_vetor", "contagem_por_cpu", "latencia_entrada",
            "latencia_execucao", "latencia_agendamento_tasklet",
            "tempo_ksoftirqd", "backlog_tasklet"]
OPERACAO_CELULAS = ["raise_softirq", "schedule_tasklet",
                    "hi_schedule_tasklet", "kill_tasklet",
                    "disable_enable_tasklet", "fallback_ksoftirqd",
                    "restart_por_backlog", "evidencia_ref"]
REGRAS = [
    ("s1", "superficie listada nao prova presenca nem contador legivel"),
    ("s2", "vetor nomeado nao prova vetor ativo nem contagem no rodin"),
    ("s3", "tasklet desenhado nao prova tasklet registrado nem pendente"),
    ("s4", "operacao desenhada nao prova raise nem schedule executado"),
    ("s5", "config candidata nao prova valor compilado nem cmdline real"),
    ("s6", "softirq de outro SoC, distro ou Android nao transfere ao rodin"),
]
RISCOS = [
    ("r1", "latencia inventada vira promessa falsa de tempo real"),
    ("r2", "contagem chutada mascara vetor quente e CPU saturada"),
    ("r3", "tasklet assumido promete bottom-half que talvez nao exista"),
    ("r4", "ksoftirqd assumido esconde backlog e restart sem fonte"),
    ("r5", "ausencia assumida de softirq fecha investigacao que nem abriu"),
    ("r6", "threadirqs de outro aparelho tratado como cmdline do rodin"),
]
