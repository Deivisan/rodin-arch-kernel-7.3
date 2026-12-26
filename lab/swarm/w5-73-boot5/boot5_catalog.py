"""w5-73-boot5 catalogo: proveniencia/coerencia cruzada de artefatos 7.3.

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Quinta camada:
w1 diz SE pode avancar, w2 O QUE cada estagio entrega, w3 QUANDO cada
transicao falha, w4 O QUE FAZER depois da falha; aqui diz SE OS ARTEFATOS
PERTENCEM AO MESMO BUNDLE: inventario canonico, geracao unica (mistura
stale proibida), bindings entre pares recomputados e fingerprint do
bundle recomputado. Artefato de outra geracao nao e "quase certo": e erro.
"""

LANE = "w5-73-boot5"
SCHEMA = 1
PRIOR_LAYERS = ["w1-73-boot", "w2-73-boot2", "w3-73-boot3", "w4-73-boot4"]

KIND_STRENGTH = {"doc": 1, "paper_audit": 2, "static_check": 3, "qemu": 4,
                 "bench_ro": 5, "hw_log": 6, "human_ok": 7}
# Kind forte so onde prova: human_ok/hw_log so auditoria final (Z5, nunca
# reais aqui), bench_ro so leitura RO do bundle em bancada (Z5), qemu so
# rebuild/drill offline (Z4/Z5: emulacao nao prova binding com o LK).
HUMAN_GATES = {"Z5"}
HW_GATES = {"Z5"}
BENCH_GATES = {"Z5"}
QEMU_GATES = {"Z4", "Z5"}

# gate -> (dependencias, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "Z1": ([], [
        ("C-Z1-ARTIFACT-SET", "static_check", 1),
        ("C-Z1-GENERATION-SCHEME", "paper_audit", 1),
        ("C-Z1-ABSENT-DEFAULT", "paper_audit", 1),
        ("C-Z1-NO-ORPHAN", "static_check", 1),
    ]),
    "Z2": (["Z1"], [
        ("C-Z2-KERNEL-DTB", "static_check", 2),
        ("C-Z2-KERNEL-INITRAMFS", "static_check", 1),
        ("C-Z2-DTB-DTBO", "paper_audit", 1),
        ("C-Z2-CMDLINE-ROOT", "paper_audit", 1),
        ("C-Z2-CONFIG-DTB", "paper_audit", 1),
    ]),
    "Z3": (["Z2"], [
        ("C-Z3-VBMETA-DESCRIPTORS", "static_check", 1),
        ("C-Z3-HASH-DESCRIPTOR", "static_check", 1),
        ("C-Z3-ROLLBACK-INDEX", "paper_audit", 1),
        ("C-Z3-KEY-REFERENCE", "paper_audit", 1),
    ]),
    "Z4": (["Z3"], [
        ("C-Z4-BUILD-RECIPE", "paper_audit", 1),
        ("C-Z4-INPUT-PINS", "static_check", 1),
        ("C-Z4-REPRODUCIBLE", "qemu", 1),
        ("C-Z4-SBOM", "paper_audit", 1),
    ]),
    "Z5": (["Z4"], [
        ("C-Z5-BUNDLE-AUDIT", "bench_ro", 1),
        ("C-Z5-STALE-MIX-DRILL", "qemu", 1),
        ("C-Z5-HANDOFF", "paper_audit", 1),
        ("C-Z5-OK", "human_ok", 1),
    ]),
    "Z0": (["Z1", "Z2", "Z3", "Z4", "Z5"], [
        ("C-Z0-KEY-MATERIAL-DENYLIST", "static_check", 1),
        ("C-Z0-STALE-ARTIFACT-DENYLIST", "static_check", 1),
        ("C-Z0-UNBOUND-BUNDLE-DENYLIST", "paper_audit", 1),
    ]),
}
CHAIN_ORDER = ["Z1", "Z2", "Z3", "Z4", "Z5", "Z0"]
GATE_ORDER = CHAIN_ORDER

BLOCKERS = {
    "Z1": ["B-Z1-ARTIFACT-SET-UNDEFINED", "B-Z1-NO-GENERATION-SCHEME",
           "B-Z1-ABSENT-DEFAULT-UNDEFINED", "B-Z1-ORPHAN-RISK"],
    "Z2": ["B-Z2-KERNEL-DTB-UNBOUND", "B-Z2-KERNEL-INITRAMFS-UNBOUND",
           "B-Z2-DTB-DTBO-UNBOUND", "B-Z2-CMDLINE-ROOT-UNBOUND",
           "B-Z2-CONFIG-DTB-UNBOUND"],
    "Z3": ["B-Z3-VBMETA-DESCRIPTORS-UNKNOWN", "B-Z3-HASH-DESCRIPTOR-UNKNOWN",
           "B-Z3-ROLLBACK-INDEX-UNKNOWN", "B-Z3-KEY-REFERENCE-UNKNOWN"],
    "Z4": ["B-Z4-NO-BUILD-RECIPE", "B-Z4-INPUTS-UNPINNED",
           "B-Z4-NOT-REPRODUCIBLE", "B-Z4-NO-SBOM"],
    "Z5": ["B-Z5-NO-BUNDLE-AUDIT", "B-Z5-NO-STALE-MIX-DRILL",
           "B-Z5-NO-HANDOFF", "B-Z5-NO-OK"],
    "Z0": ["B-Z0-KEY-MATERIAL-DENYLIST-UNAUDITED",
           "B-Z0-STALE-DENYLIST-UNAUDITED",
           "B-Z0-UNBOUND-DENYLIST-UNAUDITED"],
}

# Inventario canonico do bundle (ordem fixa) e bindings entre pares.
# Binding so deriva "bound" com os dois presentes, mesma geracao e sha
# valido; status declarado nunca e confiavel, igual a matriz.
ARTIFACTS = ["kernel_image", "dtb", "dtbo", "initramfs", "vbmeta",
             "cmdline", "kernel_config", "rootfs_id"]
BINDINGS = [("kernel_image", "dtb"), ("kernel_image", "initramfs"),
            ("dtb", "dtbo"), ("kernel_image", "vbmeta"),
            ("initramfs", "vbmeta"), ("cmdline", "rootfs_id"),
            ("kernel_image", "kernel_config"), ("dtb", "cmdline")]
BINDING_STATUSES = {"bound", "unbound"}
ARTIFACT_KEYS = {"id", "present", "generation", "sha256"}
BINDING_KEYS = {"a", "b", "status"}
