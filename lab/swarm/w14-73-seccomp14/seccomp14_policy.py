"""Politica seccomp (desenho) p/ Arch ARM rodin 7.3. NAO-FLASHABLE, HW=0.

Nada aqui foi medido no aparelho nem no kernel 7.3: presenca de
CONFIG_SECCOMP/CONFIG_SECCOMP_FILTER, modo e filtro sao null honestos
na matriz. Nenhum filtro e alegado aplicado/carregado. Este modulo so
define as regras fail-closed que o checker recomputa sobre exemplos
sinteticos rotulados.
"""
LANE = "w14-73-seccomp14"
KERNEL = "7.3"
DEVICE = "rodin/MT6899"
VEREDITO_TETO = "bloqueado-seccomp-nao-medido-nao-flashable"
PLACAR = {"cumpridos": 54, "total": 190}

# Itens de presenca (desenho): (nome, classe). Na matriz real todos os
# campos de estado sao null -- sem config/log/proc do 7.3 nesta lane.
ITENS = (
    ("config-seccomp", "config"),
    ("config-seccomp-filter", "config"),
    ("syscall-seccomp", "interface"),
    ("prctl-pr-set-seccomp", "interface"),
    ("pr-set-no-new-privs", "interface"),
    ("flag-tsync", "interface"),
    ("ret-kill-process", "acao"),
    ("ret-kill-thread", "acao"),
    ("ret-errno", "acao"),
    ("ret-trap", "acao"),
    ("ret-log", "acao"),
    ("ret-user-notif", "acao"),
    ("proc-self-status-seccomp", "observabilidade"),
)

# Allowlist proposta p/ um daemon generico (desenho, nao perfil medido
# de servico real): sem ioctl/openat/socket -- quem precisar declara e
# justifica fora desta lane. Arch alvo aarch64 exige arch-check no
# programa BPF (AUDIT_ARCH_AARCH64) antes de qualquer nr de syscall.
ARCH_ALVO = "aarch64"
ALLOWLIST_PROPOSTA = [
    "read", "write", "close", "fstat", "mmap", "mprotect", "munmap",
    "brk", "rt_sigaction", "rt_sigprocmask", "futex", "clock_gettime",
    "getpid", "gettid", "sched_yield", "nanosleep", "restart_syscall",
    "exit", "exit_group", "epoll_wait", "epoll_ctl", "epoll_create1",
]
CONHECIDAS_SEGURAS = frozenset(ALLOWLIST_PROPOSTA + [
    "getuid", "geteuid", "getgid", "getegid", "ppoll", "eventfd2",
    "timerfd_create", "timerfd_settime", "signalfd4", "getrandom",
    "prlimit64", "set_robust_list", "rseq", "membarrier",
])
# Nunca numa allowlist deste desenho: escalada/montagem/modulo/kernel.
PERIGOSAS = frozenset([
    "mount", "umount2", "pivot_root", "chroot", "move_mount",
    "open_tree", "fsopen", "fsmount", "init_module", "finit_module",
    "delete_module", "kexec_load", "kexec_file_load", "reboot", "bpf",
    "ptrace", "process_vm_readv", "process_vm_writev",
    "open_by_handle_at", "name_to_handle_at", "setns", "unshare",
    "keyctl", "add_key", "request_key", "io_uring_setup",
    "perf_event_open", "userfaultfd", "swapon", "swapoff",
])

# Acao padrao: "allow" como default e fail-open -- rejeitado sempre.
# "log" e o modo auditoria do desenho (SECCOMP_RET_LOG); as demais sao
# enforcing e exigem programa provado (sha256 + carga rc==0).
ACOES_PADRAO = ("errno", "kill-process", "kill-thread", "trap", "log")
ACOES_ENFORCING = ("errno", "kill-process", "kill-thread", "trap")
ACAO_PADRAO_PROPOSTA = "errno"

# Gate log -> enforcing (desenho): so com programa provado e auditoria.
GATE_ENFORCING = {
    "dias_log_min": 7,
    "exige_programa_sha256": True,
    "exige_carga_rc_zero": True,
    "exige_log_sem_negacao_critica": True,
    "exige_arch_check": True,
    "exige_no_new_privs": True,
    "transicao_autorizada": False,
    "aplicado": False,
    "medido": False,
}
PROIBIDOS = sorted([
    "alegar-filtro-sem-prova", "default-allow", "dl0-playback",
    "enforcing-sem-gate", "fastboot", "flash", "gpt-write",
    "log-como-enforcing", "promover-gate", "reboot", "slot-switch",
    "syscall-perigosa-na-allowlist", "ufs-write",
])
# Afirmacoes que nunca podem aparecer fora de "proibidos" (pos-NFKD).
CONTRABANDO = ("filtro-aplicado", "filtro-carregado", "seccomp-ativo",
               "seccomp-medido", "modo-strict-ativo", "flash-autorizado")


def avaliar_filtro(allowlist, acao_padrao, arch_check, no_new_privs,
                   programa_sha256, carga_rc):
    """Recomputa o veredito de desenho de um exemplo sintetico.

    Retorna "aceito-desenho" ou "rejeitado-desenho:<motivo>".
    Fail-closed: default allow, syscall perigosa/desconhecida, falta de
    arch-check ou de no_new_privs e enforcing sem programa sha256 +
    rc==0 sao rejeitados. "log" sem programa e aceito so como desenho
    de auditoria, nunca como prova de filtro carregado.
    """
    import re
    if not isinstance(allowlist, list) or not allowlist:
        return "rejeitado-desenho:allowlist-vazia"
    if len(set(allowlist)) != len(allowlist):
        return "rejeitado-desenho:duplicada"
    if any(not isinstance(x, str) for x in allowlist):
        return "rejeitado-desenho:desconhecida"
    if any(x in PERIGOSAS for x in allowlist):
        return "rejeitado-desenho:syscall-perigosa"
    if any(x not in CONHECIDAS_SEGURAS for x in allowlist):
        return "rejeitado-desenho:desconhecida"
    if acao_padrao == "allow":
        return "rejeitado-desenho:default-allow"
    if acao_padrao not in ACOES_PADRAO:
        return "rejeitado-desenho:acao-padrao"
    if arch_check is not True:
        return "rejeitado-desenho:sem-arch-check"
    if no_new_privs is not True:
        return "rejeitado-desenho:sem-no-new-privs"
    if acao_padrao in ACOES_ENFORCING:
        if not (isinstance(programa_sha256, str)
                and re.fullmatch(r"[0-9a-f]{64}", programa_sha256)):
            return "rejeitado-desenho:enforcing-sem-programa"
        if type(carga_rc) is not int or carga_rc != 0:
            return "rejeitado-desenho:enforcing-carga-rc"
    return "aceito-desenho"
