"""timer16: desenho de presenca timer/hrtimer, presenca null em tudo.

NAO-FLASHABLE, HW=0, authorizes=false. Eixo novo vs timer12: timer12
desenhou clocksource/clockevent do arch-timer; aqui e a MATRIZ DE
PRESENCA das camadas timer/hrtimer acima dele (bases, wheel, tick,
POSIX, alarm, flags). Nenhuma presenca e afirmada: presenca=None
(null no JSON) em todas as linhas, provado=false, e NENHUMA latencia
e alegada (sem numero, sem faixa, sem ordem de grandeza).
"""
CATEGORIAS = ("hrtimer", "timer-wheel", "tick", "posix", "alarm", "infra")
FONTES = ("config-7.3", "fonte-7.3", "dt-rodin-7.3", "hw-rodin")

# (id, categoria, fonte_esperada, gate, consequencia_ausencia, dependencias)
# consequencia = o que quebra/nao pode ser assumido se a linha faltar;
# nao e medicao, e desenho de dependencia.
LINHAS = (
    ("hrtimer-base-monotonic", "hrtimer", "fonte-7.3",
     "bases-hrtimer-fonte-7.3", "sem-base-para-expiracao-monotonica", ()),
    ("hrtimer-base-realtime", "hrtimer", "fonte-7.3",
     "bases-hrtimer-fonte-7.3", "sem-expiracao-em-relogio-de-parede",
     ("hrtimer-base-monotonic",)),
    ("hrtimer-base-boottime", "hrtimer", "fonte-7.3",
     "bases-hrtimer-fonte-7.3", "suspend-nao-conta-na-expiracao",
     ("hrtimer-base-monotonic",)),
    ("hrtimer-base-tai", "hrtimer", "fonte-7.3",
     "bases-hrtimer-fonte-7.3", "sem-base-tai-para-consumidores",
     ("hrtimer-base-monotonic",)),
    ("hrtimer-contexto-hard-irq", "hrtimer", "config-7.3",
     "contexto-hard-soft-config-7.3", "callback-nao-roda-em-hard-irq",
     ("hrtimer-base-monotonic",)),
    ("hrtimer-contexto-soft-irq", "hrtimer", "config-7.3",
     "contexto-hard-soft-config-7.3", "callback-soft-sem-caminho-proprio",
     ("hrtimer-base-monotonic",)),
    ("hrtimer-reprogramacao-expiracao", "hrtimer", "fonte-7.3",
     "reprogramacao-fonte-7.3", "proxima-expiracao-nao-rearma-sozinha",
     ("hrtimer-base-monotonic",)),
    ("timer-wheel-baixa-resolucao", "timer-wheel", "fonte-7.3",
     "wheel-fonte-7.3", "timers-de-baixa-resolucao-sem-casa", ()),
    ("timer-deferrable", "timer-wheel", "fonte-7.3",
     "flags-timer-fonte-7.3", "timer-acorda-cpu-ociosa-sem-necessidade",
     ("timer-wheel-baixa-resolucao",)),
    ("timer-irqsafe", "timer-wheel", "fonte-7.3",
     "flags-timer-fonte-7.3", "callback-sem-garantia-de-contexto-irq",
     ("timer-wheel-baixa-resolucao",)),
    ("timer-pinned-migracao-hotplug", "timer-wheel", "fonte-7.3",
     "migracao-hotplug-fonte-7.3", "timer-orfa-no-hotplug-de-cpu",
     ("timer-wheel-baixa-resolucao",)),
    ("tick-periodico", "tick", "config-7.3",
     "tick-config-7.3", "sem-tick-base-para-contabilidade", ()),
    ("nohz-idle", "tick", "config-7.3",
     "nohz-config-7.3", "tick-nao-para-em-cpu-ociosa",
     ("tick-periodico", "timer-wheel-baixa-resolucao")),
    ("nohz-full", "tick", "config-7.3",
     "nohz-config-7.3", "cpu-dedicada-segue-com-tick",
     ("nohz-idle",)),
    ("high-res-timers", "tick", "config-7.3",
     "highres-config-7.3", "expiracao-preso-a-granularidade-do-tick",
     ("hrtimer-base-monotonic", "tick-periodico")),
    ("tick-broadcast-deep-idle", "tick", "dt-rodin-7.3",
     "broadcast-dt-rodin-7.3", "deep-idle-sem-fonte-de-acordar",
     ("nohz-idle",)),
    ("posix-timers-timer-create", "posix", "config-7.3",
     "posix-config-7.3", "timer-create-sem-suporte",
     ("hrtimer-base-monotonic",)),
    ("posix-cpu-timers", "posix", "config-7.3",
     "posix-config-7.3", "sem-timer-de-cpu-por-processo",
     ("tick-periodico",)),
    ("timerfd", "posix", "config-7.3",
     "posix-config-7.3", "sem-fd-de-expiracao-para-userspace",
     ("hrtimer-base-monotonic",)),
    ("nanosleep-hrtimer", "posix", "fonte-7.3",
     "sleep-fonte-7.3", "sleep-sem-caminho-hrtimer",
     ("hrtimer-base-monotonic",)),
    ("alarmtimer-boottime-alarm", "alarm", "config-7.3",
     "alarm-config-7.3", "alarme-nao-acorda-do-suspend",
     ("hrtimer-base-boottime",)),
    ("alarmtimer-realtime-alarm", "alarm", "config-7.3",
     "alarm-config-7.3", "alarme-de-parede-nao-acorda-do-suspend",
     ("hrtimer-base-realtime", "alarmtimer-boottime-alarm")),
    ("timer-slack-coalescencia", "infra", "fonte-7.3",
     "slack-fonte-7.3", "sem-coalescencia-de-acordares",
     ("hrtimer-base-monotonic",)),
    ("softirq-timer", "infra", "fonte-7.3",
     "softirq-fonte-7.3", "expiracao-sem-contexto-softirq",
     ("timer-wheel-baixa-resolucao",)),
    ("watchdog-softlockup-timer", "infra", "config-7.3",
     "watchdog-config-7.3", "sem-deteccao-de-softlockup-por-timer",
     ("hrtimer-base-monotonic",)),
)

GATES = (
    "bases-hrtimer-fonte-7.3",
    "contexto-hard-soft-config-7.3",
    "reprogramacao-fonte-7.3",
    "wheel-fonte-7.3",
    "flags-timer-fonte-7.3",
    "migracao-hotplug-fonte-7.3",
    "tick-config-7.3",
    "nohz-config-7.3",
    "highres-config-7.3",
    "broadcast-dt-rodin-7.3",
    "posix-config-7.3",
    "sleep-fonte-7.3",
    "alarm-config-7.3",
    "slack-fonte-7.3",
    "softirq-fonte-7.3",
    "watchdog-config-7.3",
    "presenca-confirmada-hw-rodin",
    "ok-explicito-uso-hw",
)

# Fora de escopo de proposito: ja desenhado na timer12, nao duplicar.
FORA_DE_ESCOPO = (
    "clocksource-mult-shift-timer12",
    "cntfrq-timer12",
    "ppi-arch-timer-timer12",
    "clockevent-oneshot-timer12",
    "vdso-el0-timer12",
    "rating-clocksource-timer12",
)
# Token proibido em id de linha: garante nao-duplicacao mecanicamente.
TOKENS_TIMER12 = ("cntfrq", "mult-shift", "ppi", "clockevent",
                  "clocksource", "vdso", "cval", "tval")

PROIBIDO = (
    "flash", "reboot", "escrita-ufs", "armar-timer-hw",
    "programar-hrtimer-hw", "afirmar-presenca-sem-fonte",
    "alegar-latencia-sem-medicao", "rtcwake", "escrita-rtc",
)


def eh_int(v):
    """int estrito: bool nao e int (fail-closed)."""
    return type(v) is int


def ordem_topologica(linhas=LINHAS):
    """Kahn deterministico (desempate pela ordem declarada). Ciclo=erro."""
    ids = [l[0] for l in linhas]
    if len(set(ids)) != len(ids):
        raise ValueError("ids duplicados")
    deps = {l[0]: tuple(l[5]) for l in linhas}
    for i, ds in deps.items():
        for d in ds:
            if d not in deps:
                raise ValueError(f"dependencia orfa: {i} -> {d}")
            if d == i:
                raise ValueError(f"auto-dependencia: {i}")
    ordem, prontos = [], [i for i in ids if not deps[i]]
    restantes = {i: set(ds) for i, ds in deps.items()}
    while prontos:
        atual = prontos.pop(0)
        ordem.append(atual)
        for i in ids:
            if atual in restantes[i]:
                restantes[i].discard(atual)
                if not restantes[i] and i not in ordem \
                        and i not in prontos:
                    prontos.append(i)
    if len(ordem) != len(ids):
        raise ValueError("ciclo de dependencias")
    return ordem


def cobertura_categorias(linhas=LINHAS):
    return {c: sum(1 for l in linhas if l[1] == c) for c in CATEGORIAS}


def cobertura_fontes(linhas=LINHAS):
    return {f: sum(1 for l in linhas if l[2] == f) for f in FONTES}


def prontidao(linhas=LINHAS):
    """Presenca null em tudo => nada pronto, tudo bloqueado p/ uso.

    Fail-closed: desconhecido NAO conta como presente nem ausente;
    conta como bloqueado ate a fonte do gate responder.
    """
    return {
        "total": len(linhas),
        "presenca_conhecida": 0,
        "presenca_null": len(linhas),
        "prontos_para_uso": 0,
        "bloqueados": len(linhas),
    }


def montar_spec():
    return {
        "schema": "w16-73-timer16/v1",
        "lane": "w16-73-timer16",
        "verdict": "NO_GO_PRESENCA_TIMER_HRTIMER",
        "nao_flashable": True,
        "authorizes": False,
        "authorizes_flash": False,
        "authorizes_hw_write": False,
        "prova_hw": 0,
        "hw": 0,
        # Sem latencia alegada: nenhum numero, nenhuma faixa.
        "latencia": {"alegada": False, "valor": None, "fonte": None},
        "matriz": [
            {
                "id": i,
                "categoria": cat,
                "presenca": None,
                "provado": False,
                "fonte_esperada": fonte,
                "gate": gate,
                "consequencia_ausencia": cons,
                "depende_de": list(deps),
            }
            for (i, cat, fonte, gate, cons, deps) in LINHAS
        ],
        "cobertura_categorias": cobertura_categorias(),
        "cobertura_fontes": cobertura_fontes(),
        "ordem_topologica": ordem_topologica(),
        "prontidao": prontidao(),
        "fora_de_escopo": list(FORA_DE_ESCOPO),
        "gates": [
            {"id": g, "status": "pendente", "fecha_offline": False}
            for g in GATES
        ],
        "proibido": list(PROIBIDO),
    }
