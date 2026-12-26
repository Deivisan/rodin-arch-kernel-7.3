"""w12-73-boot12 — desenho da boot chain rodin/MT6899 (kernel 7.3).

Eixo NOVO: topologia/desenho da cadeia. w1 diz se avanca (G0-G5),
w2 handoff, w3 timing/falha, w4 recuperacao, w5 proveniencia,
w6 memoria. Aqui: o GRAFO desenhado — nos canonicos, arestas sem
atalho (bypass de gate), sem ciclo, sem orfao, desenho recomputado
do grafo. Gates G0-G5 FECHADOS sempre nesta lane: abrir um gate e
erro, nao estado. NAO-FLASHABLE, HW=0, authorizes=false.
"""
SCHEMA = "w12-73-boot12/v1"
LANE = "w12-73-boot12"
TARGET = "rodin-mt6899"
STOP = "STOP_BEFORE_FLASH"
PRIOR_LAYERS = ["w1-73-boot", "w2-73-boot2", "w3-73-boot3",
                "w4-73-boot4", "w5-73-boot5", "w6-73-boot6"]
CHAIN_ORDER = ["G0", "G1", "G2", "G3", "G4", "G5"]
# no -> gate de entrada que o guarda (desenho abstrato, nao mapa HW)
NODES = [
    ("rom_boot", "G0"), ("preloader", "G1"), ("lk", "G2"),
    ("kernel", "G3"), ("initramfs_init", "G4"), ("userspace", "G5"),
]
NODE_IDS = [n for n, _ in NODES]
NODE_GATE = dict(NODES)
# arestas canonicas: so vizinho->vizinho, via gate do destino
EDGES = [(NODE_IDS[i], NODE_IDS[i + 1], NODE_GATE[NODE_IDS[i + 1]])
         for i in range(len(NODE_IDS) - 1)]
# criterios/bloqueios por gate (desenho): gate fechado exige >=1 bloqueio
GATE_CATALOG = {
    "G0": (["C-G0-ROOT-DRAWN"], ["B-G0-NO-HW-ROOT-PROOF"]),
    "G1": (["C-G1-PRELOADER-EDGE"], ["B-G1-NO-HW-LOG"]),
    "G2": (["C-G2-LK-EDGE"], ["B-G2-NO-HW-LOG"]),
    "G3": (["C-G3-KERNEL-EDGE"], ["B-G3-NO-HW-LOG"]),
    "G4": (["C-G4-INIT-EDGE"], ["B-G4-NO-HW-LOG"]),
    "G5": (["C-G5-USERSPACE-EDGE", "C-G5-HUMAN-OK"], ["B-G5-NO-HUMAN-OK"]),
}
WRITE_TOKENS = ("fastboot", "flash", "reboot", "dd if=", "mkfs",
                "slot_a", "slot_b", "/dev/block")
HW_CLAIM_TOKENS = ("measured on device", "hw-verified", "booted on rodin",
                   "real map", "mapa real do aparelho")
