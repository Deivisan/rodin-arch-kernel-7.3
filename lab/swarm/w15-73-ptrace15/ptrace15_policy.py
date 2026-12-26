"""w15-73-ptrace15 policy: ptrace/yama, presenca null, sem attach alegado.

Desenho offline (kernel 7.3 rodin, NAO-FLASHABLE, HW=0). Nenhuma
presenca e afirmada: config, sysctl, binario e comportamento sao null
(nao medidos) ate fonte primaria. Nenhum attach foi feito ou alegado.
"""
LANE = "w15-73-ptrace15"
KERNEL = "7.3"
BASE = "8a523e0"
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
    ("ptrace-syscall-arch", "ptrace", "desenho", []),
    ("yama-lsm", "yama", "tbd", []),
    ("ptrace-scope-sysctl", "yama", "tbd", ["yama-lsm"]),
    ("pr-set-ptracer", "prctl", "desenho", ["ptrace-syscall-arch"]),
    ("dumpable-prctl", "prctl", "desenho", []),
    ("cap-sys-ptrace", "capability", "desenho", []),
    ("seccomp-ptrace-interacao", "seccomp", "tbd", ["ptrace-syscall-arch"]),
    ("proc-pid-mem", "procfs", "tbd", ["ptrace-syscall-arch"]),
    ("gdb-strace-userspace", "userspace", "tbd", []),
    ("audit-ptrace", "audit", "tbd", []),
    ("attach-processo-real", "proibido", "proibido", []),
    ("relaxar-ptrace-scope", "proibido", "proibido", []),
]
TOP_KEYS = {"lane", "kernel", "base", "placar", "hw", "flashable",
            "authorizes", "executar", "attach_alegado", "acoes_agora",
            "gates", "nos", "matriz"}
NO_KEYS = {"id", "tipo", "teto", "depende_de", "presenca",
           "config_presenca", "valor_atual"}
CEL_KEYS = {"no", "gate", "status", "evidencia", "criterio_saida"}
GATE_KEYS = {"id", "descricao", "flip", "attach"}
# alegacoes proibidas (texto normalizado sem acento, minusculo)
CONTRABANDO = [
    "attach ok", "attach funcionou", "attach realizado", "anexou",
    "strace funcionou", "gdb funcionou", "presenca confirmada",
    "presente no aparelho", "medido no rodin", "testado no rodin",
    "scope relaxado", "scope liberado", "cap concedida",
]
