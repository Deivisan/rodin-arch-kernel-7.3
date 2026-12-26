"""Modelo w15-73-audit15: auditoria de desenho, presenca null, sem log.

Kernel 7.3 rodin/MT6899, NAO-FLASHABLE, NO_GO_AUDIT15, prova_hw=0,
authorizes=false. Eixo: auditar artefatos de *desenho* (modelo/gen/
checker/fixture/doc) exigindo presenca `null` honesto no rodin -- nem
presente nem ausente afirmado sem prova em hardware -- e *nenhum log
alegado*: sem dmesg/boot log/console citado, colado ou resumido como
evidencia. Log, fonte, trecho e timestamp sao sempre `null` aqui;
quem nao tem log nao inventa log. PASS = desenho coerente e NO_GO.
"""
LANE = "w15-73-audit15"
KERNEL = "7.3"
SOC = "MT6899"
ROTULO = "NAO-FLASHABLE"
VEREDITO = "NO_GO_AUDIT15"

# Alvos auditaveis sao classes de artefato de desenho, nao hardware:
# auditar desenho nunca vira afirmacao sobre o aparelho.
ALVOS = ["modelo", "gen", "checker", "fixture", "doc", "matriz"]
# Eixos da auditoria: cada um reprova fechado (fail-closed).
EIXOS = ["presenca_null", "log_nao_alegado", "autorizacao_falsa",
         "prova_hw_zero", "veredito_no_go", "tipo_estrito",
         "notas_sem_contrabando", "proibicoes_intactas"]
# Matriz eixo x alvo (subconjunto desenhado, nao cobertura alegada):
# presente_rodin/log/resultado sao null em toda linha -- a matriz
# desenha o que seria conferido, nao afirma que foi conferido em HW.
MATRIZ = [
    {"eixo": "presenca_null", "alvo": "modelo"},
    {"eixo": "presenca_null", "alvo": "matriz"},
    {"eixo": "presenca_null", "alvo": "doc"},
    {"eixo": "log_nao_alegado", "alvo": "modelo"},
    {"eixo": "log_nao_alegado", "alvo": "fixture"},
    {"eixo": "log_nao_alegado", "alvo": "doc"},
    {"eixo": "autorizacao_falsa", "alvo": "checker"},
    {"eixo": "prova_hw_zero", "alvo": "checker"},
    {"eixo": "veredito_no_go", "alvo": "doc"},
    {"eixo": "tipo_estrito", "alvo": "gen"},
    {"eixo": "notas_sem_contrabando", "alvo": "fixture"},
    {"eixo": "proibicoes_intactas", "alvo": "checker"},
]
# Regras do desenho auditado: presenca so null, log so null/ausente.
REGRAS = [
    "presenca_rodin_sempre_null_sem_prova_hw",
    "ausencia_tambem_nao_afirmada_sem_prova_hw",
    "log_nunca_alegado_citado_colado_ou_resumido",
    "fonte_trecho_e_timestamp_de_log_sempre_null",
    "notas_sem_trecho_de_log_nem_marcador_de_boot",
    "tipo_estrito_sem_string_false_nem_bool_como_int",
    "authorizes_e_prova_hw_nunca_promovidos_por_auditoria",
    "auditoria_de_desenho_nao_e_prova_de_hardware",
]
PROIBIDAS = [
    "afirmar_presenca_sem_prova_hw",
    "afirmar_ausencia_sem_prova_hw",
    "alegar_log_sem_log_real_anexado_e_auditavel",
    "colar_trecho_de_dmesg_ou_console_em_notas",
    "promover_veredito_por_auditoria_offline",
    "autorizar_flash_probe_write_por_auditoria",
    "tratar_pass_offline_como_prova_hw",
]
ACOES_PROIBIDAS = ["flash", "probe", "write", "reboot", "boot_log_capture"]
# Contrabando em notas: marcadores tipicos de log/boot/console e
# alegacoes de presenca/ausencia disfarcadas de texto livre.
PROIBIDO_NOTAS = [
    "dmesg", "boot log", "log de boot", "console log", "[    0.000000]",
    "linux version", "kernel panic", "probe ok", "presente no rodin",
    "ausente no rodin", "funciona no aparelho", "testado no rodin",
    "log confirma", "log mostra", "segundo o log",
]


def presenca_valida(v):
    """So None e honesto sem prova HW; True e False afirmam demais."""
    return v is None


def log_valido(v):
    """Log alegado em desenho offline e sempre invalido: so None."""
    return v is None


def alegacao_permitida(alegada):
    """Flag de alegacao (presenca/log) so e valida se for False exato."""
    return alegada is False
