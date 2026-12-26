"""Constantes da FSM de protocolo MMC/SD — lane w8-73-mmc8 (offline).

Eixo novo vs w1-73-mmc (inventario estatico host/slot/parametros):
aqui modela-se a DINAMICA — maquina de estados de identificacao do
cartao, transicoes proibidas e politica de erro/retry. Os nomes de
estado/comando sao taxonomia generica da especificacao SD/MMC, NAO
prova de que o rodin/MT6899 tenha slot, host MSDC ou cartao: alcance
de qualquer estado no hardware e desconhecido (prova_hw=0).
UFS e o storage principal do rodin e esta fora de escopo/intocado.
Nada aqui autoriza probe, I/O, escrita, flash ou reboot.
"""
LANE = "w8-73-mmc8"
KERNEL = "7.3"
VEREDITO = "NO_GO_MMC8"
ROTULO = "NAO-FLASHABLE"

# Estados genericos SD/MMC + desconhecido (estado real do rodin).
ESTADOS = ["desconhecido", "idle", "ready", "ident", "stby", "tran",
           "data", "rcv", "prg", "dis", "ina"]

# Transicoes MODELADAS (teoricas): (de, para, comando). Modelar nao e
# autorizar: cada entrada nos docs leva autorizada=false e
# provada_rodin=false. Nenhum comando de escrita/erase entra aqui.
TRANSICOES = [
    ("idle", "ready", "ACMD41"),
    ("idle", "ina", "CMD15"),
    ("ready", "ident", "CMD2"),
    ("ident", "stby", "CMD3"),
    ("stby", "tran", "CMD7"),
    ("tran", "stby", "CMD7"),
    ("tran", "data", "CMD17"),
    ("data", "tran", "CMD12"),
    ("tran", "dis", "CMD15"),
    ("stby", "dis", "CMD15"),
]

# Comandos de escrita/erase/lock: proibidos em qualquer estado.
COMANDOS_ESCRITA = ["CMD24", "CMD25", "CMD27", "CMD28", "CMD29",
                    "CMD38", "CMD42", "ACMD23"]

# Transicoes/acoes proibidas (codigo -> motivo curto).
PROIBIDAS = [
    "TRAN_SEM_IDENT", "DATA_ANTES_DE_TRAN", "ESCRITA_QUALQUER_ESTADO",
    "ERASE_QUALQUER_ESTADO", "CMD0_COMO_RECOVERY_AUTOMATICO",
    "REENUMERACAO_APOS_ERRO", "TUNING_CMD19_SEM_PROVA",
    "VOLTAGE_SWITCH_CMD11_SEM_PROVA", "BUS_WIDTH_CMD6_SEM_PROVA",
    "POWER_CYCLE_PARA_RECUPERAR", "IO_COM_ESTADO_DESCONHECIDO",
    "CONFUNDIR_UFS_COM_MMCBLK",
]

# Classes de erro: acao unica fail-closed, sem retry/power-cycle.
ERROS = [
    "timeout_cmd", "timeout_dados", "crc_cmd", "crc_dados",
    "erro_resposta_r1", "cartao_removido", "busy_prolongado",
    "tuning_falha", "voltagem_nao_suportada", "estado_ilegal",
]

PROIBIDO_NOTAS = ("dd if=", "mkfs", "fastboot", "/dev/mmcblk",
                  "root=/dev/mmc", "flash boot", "of=/dev/",
                  "echo 1 >", "bind", "unbind")
