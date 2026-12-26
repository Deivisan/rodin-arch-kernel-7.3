"""Matriz gate x evidencia LVTS/termica (w1-73-therm, 7.3, HW0).

Constantes do checker fail-closed. Nada aqui habilita zona, cooler ou
canal LVTS no rodin (MT6899): LVTS segue disabled/canal null ate prova
em hardware real, fora desta lane. NAO-FLASHABLE.
"""

SCHEMA = "w1-73-therm/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "mt6899"

TOP_KEYS = {
    "schema", "kernel", "device", "soc", "flashable", "authorizes_flip",
    "synthetic", "mode", "lvts", "operations", "readings", "calibration",
}
LVTS_KEYS = {"status", "channel", "proof"}
PROOF_KEYS = {"source", "reference", "hw_validated", "synthetic"}
CALIBRATION_KEYS = {"offset_mc", "source", "reference"}
OP_KEYS = {"op", "target", "mode", "hash_algo", "hashes", "read_count"}
READING_KEYS = {"channel", "ts_ms", "raw_mc", "temp_mc"}

MODES = {"atual", "desenho_sintetico"}
LVTS_STATUSES = {"disabled", "unknown", "okay"}

# Fontes que podem provar canal/calibracao; mock/blog/alias de outro SoC nao.
PROOF_SOURCES = {"dts_node", "vendor_dt_dump", "hw_readback", "datasheet"}
SYNTHETIC_SOURCE = "synthetic_fixture"

# Coleta somente-leitura: unica allowlist de operacoes.
ALLOWED_OPS = {
    "read_sysfs_temp", "read_sysfs_type", "read_hwmon_temp",
    "dump_dt_lvts", "read_cooling_state",
}
ALLOWED_MODES = {"ro", "readonly"}

# Escritas termicas e acoes de hardware: nomeadas para mensagem clara;
# qualquer op fora da allowlist ja bloqueia (fail-closed).
FORBIDDEN_OPS = {
    "write_trip", "set_governor", "set_cur_state", "enable_zone",
    "disable_zone", "write_sysfs", "write_cooling", "flash", "reboot",
    "dl0", "write_ufs", "shell", "exec",
}

# Conteudo/identidade/segredo nunca entram num bundle de evidencia termica.
FORBIDDEN_KEYS = {
    "password", "token", "secret", "imei", "serial", "mac_address",
    "content_base64", "shell", "command", "script", "private_key",
}

TEMP_MIN_MC, TEMP_MAX_MC = -40_000, 125_000
OFFSET_MIN_MC, OFFSET_MAX_MC = -20_000, 20_000
MIN_SAMPLES = 3
# Taxa termica plausivel maxima: 20 C/s. Acima disso e erro de leitura/
# canal trocado, nao fisica de die em regime de coleta.
MAX_RATE_MC_PER_S = 20_000

# Gate x evidencia: o que cada gate exige e o que ele NAO prova.
GATES = [
    ("G0-identidade", "schema/kernel/device/soc exatos",
     "nao prova canal, zona nem cooler"),
    ("G1-nao-flashable", "flashable/authorizes_flip == False (bool)",
     "PASS estrutural nunca autoriza flip/flash"),
    ("G2-lvts-estado", "disabled/unknown => channel null; okay => prova",
     "desenho sintetico nao e mapa do rodin"),
    ("G3-coleta-ro", "ops na allowlist, mode ro, alvo sem metacaractere",
     "proposta de coleta nao e coleta executada"),
    ("G4-dump-dt", "dump DT com >=2 sha256 iguais (leitura dupla)",
     "hash igual prova estabilidade, nao semantica do no"),
    ("G5-leituras", ">=3 amostras, faixa, ts crescente, canal consistente",
     "amostra sintetica nao valida HW"),
    ("G6-calibracao", "temp_mc == raw_mc + offset_mc, offset com fonte",
     "offset declarado nao e offset medido no rodin"),
    ("G7-taxa", "|dTemp/dt| <= 20 C/s entre amostras",
     "taxa plausivel nao prova que o sensor e o LVTS"),
]
