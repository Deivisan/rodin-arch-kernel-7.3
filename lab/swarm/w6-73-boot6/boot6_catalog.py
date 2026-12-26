"""w6-73-boot6 catalogo: mapa de memoria/orcamento de regioes 7.3.

NAO-FLASHABLE, HW0, authorizes=false, STOP_BEFORE_FLASH. Sexta camada:
w1 diz SE pode avancar, w2 O QUE cada estagio entrega, w3 QUANDO cada
transicao falha, w4 O QUE FAZER depois da falha, w5 SE OS ARTEFATOS
PERTENCEM AO MESMO BUNDLE; aqui diz ONDE CADA COISA CABERIA: regioes
canonicas com dono, intervalos sem overlap, alinhamento, guard gap,
tetos de tamanho e totais recomputados. Offsets sao proposta abstrata
em KiB a partir de base zero -- NAO sao o mapa real do MT6899, que
segue desconhecido; reivindicar isso e E_HW_CLAIM no checker.
"""

LANE = "w6-73-boot6"
SCHEMA = 1
PRIOR_LAYERS = ["w1-73-boot", "w2-73-boot2", "w3-73-boot3",
                "w4-73-boot4", "w5-73-boot5"]

KIND_STRENGTH = {"doc": 1, "paper_audit": 2, "static_check": 3, "qemu": 4,
                 "bench_ro": 5, "hw_log": 6, "human_ok": 7}
# Kind forte so onde prova: human_ok/hw_log so auditoria final (R5, nunca
# reais aqui), bench_ro so leitura RO do mapa em bancada (R5), qemu so
# modelo de margem/drill offline (R3/R5: emulacao nao prova o mapa real).
HUMAN_GATES = {"R5"}
HW_GATES = {"R5"}
BENCH_GATES = {"R5"}
QEMU_GATES = {"R3", "R5"}

# gate -> (dependencias, [(criterio, kind_minimo, qtd_minima)])
GATES = {
    "R1": ([], [
        ("C-R1-REGION-SET", "static_check", 1),
        ("C-R1-OWNER-MAP", "paper_audit", 1),
        ("C-R1-UNMAPPED-DEFAULT", "paper_audit", 1),
        ("C-R1-NO-ORPHAN-REGION", "static_check", 1),
    ]),
    "R2": (["R1"], [
        ("C-R2-NO-OVERLAP", "static_check", 2),
        ("C-R2-ALIGNMENT", "static_check", 1),
        ("C-R2-GUARD-GAP", "paper_audit", 1),
        ("C-R2-LAYOUT-ORDER", "paper_audit", 1),
    ]),
    "R3": (["R2"], [
        ("C-R3-SIZE-CAPS", "static_check", 1),
        ("C-R3-TOTAL-BUDGET", "static_check", 1),
        ("C-R3-HEADROOM", "paper_audit", 1),
        ("C-R3-GROWTH-MARGIN", "qemu", 1),
    ]),
    "R4": (["R3"], [
        ("C-R4-RESERVED-RO", "static_check", 1),
        ("C-R4-SECURE-CARVEOUT", "paper_audit", 1),
        ("C-R4-RAMOOPS-ISOLATION", "paper_audit", 1),
        ("C-R4-WRITE-SURFACE", "static_check", 1),
    ]),
    "R5": (["R4"], [
        ("C-R5-MAP-AUDIT", "bench_ro", 1),
        ("C-R5-OVERLAP-DRILL", "qemu", 1),
        ("C-R5-HANDOFF", "paper_audit", 1),
        ("C-R5-OK", "human_ok", 1),
    ]),
    "R0": (["R1", "R2", "R3", "R4", "R5"], [
        ("C-R0-OVERLAP-DENYLIST", "static_check", 1),
        ("C-R0-WRITABLE-RESERVED-DENYLIST", "static_check", 1),
        ("C-R0-UNMAPPED-CLAIM-DENYLIST", "paper_audit", 1),
    ]),
}
CHAIN_ORDER = ["R1", "R2", "R3", "R4", "R5", "R0"]
GATE_ORDER = CHAIN_ORDER

BLOCKERS = {
    "R1": ["B-R1-REGION-SET-UNDEFINED", "B-R1-OWNER-MAP-UNKNOWN",
           "B-R1-UNMAPPED-DEFAULT-UNDEFINED", "B-R1-ORPHAN-REGION-RISK"],
    "R2": ["B-R2-OVERLAP-UNPROVEN", "B-R2-ALIGNMENT-UNKNOWN",
           "B-R2-GUARD-GAP-UNDEFINED", "B-R2-LAYOUT-ORDER-UNKNOWN"],
    "R3": ["B-R3-SIZE-CAPS-UNDEFINED", "B-R3-TOTAL-BUDGET-UNDEFINED",
           "B-R3-HEADROOM-UNKNOWN", "B-R3-GROWTH-MARGIN-UNMODELED"],
    "R4": ["B-R4-RESERVED-RO-UNPROVEN", "B-R4-SECURE-CARVEOUT-UNKNOWN",
           "B-R4-RAMOOPS-ISOLATION-UNKNOWN", "B-R4-WRITE-SURFACE-UNAUDITED"],
    "R5": ["B-R5-NO-MAP-AUDIT", "B-R5-NO-OVERLAP-DRILL",
           "B-R5-NO-HANDOFF", "B-R5-NO-OK"],
    "R0": ["B-R0-OVERLAP-DENYLIST-UNAUDITED",
           "B-R0-WRITABLE-RESERVED-DENYLIST-UNAUDITED",
           "B-R0-UNMAPPED-CLAIM-DENYLIST-UNAUDITED"],
}

# Regioes canonicas em ordem de layout proposto: id -> (dono, teto KiB,
# escrita permitida antes do kernel). Reservadas/secure/ramoops e janelas
# de carga (lk/dtb) nunca sao writable_pre_kernel; so kernel/initramfs/
# framebuffer podem declarar escrita. Dono e teto sao recomputados.
REGIONS = [
    ("preloader_reserved", "preloader", 2048, False),
    ("lk_window", "lk", 16384, False),
    ("dtb_window", "lk", 4096, False),
    ("kernel_window", "kernel", 131072, True),
    ("initramfs_window", "kernel", 262144, True),
    ("framebuffer_carveout", "display", 65536, True),
    ("ramoops_reserved", "kernel", 8192, False),
    ("secure_carveout", "secure_world", 32768, False),
]
REGION_IDS = [r[0] for r in REGIONS]
REGION_OWNER = {r[0]: r[1] for r in REGIONS}
REGION_CAP_KIB = {r[0]: r[2] for r in REGIONS}
REGION_WRITABLE_ALLOWED = {r[0]: r[3] for r in REGIONS}
REGION_KEYS = {"id", "mapped", "offset_kib", "size_kib", "align_kib",
               "owner", "writable_pre_kernel"}
TOTALS_KEYS = {"mapped_count", "total_kib", "span_kib"}
ALIGN_ALLOWED_KIB = {4, 64, 1024, 4096}
GUARD_MIN_KIB = 64
TOTAL_CAP_KIB = 524288  # teto abstrato do modelo (512 MiB), nao medicao
