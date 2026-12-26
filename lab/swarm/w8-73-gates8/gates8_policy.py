"""Politica gates8 (w8-73-gates8): validade temporal + cadeia anti-replay.

Eixo novo vs w1-73-gates (que valida forma/consistencia instantanea de um
manifesto): aqui o objeto e a *custodia* da evidencia ao longo do tempo --
elo hash encadeado gate-a-gate, nonce unico (anti-replay), janela de
validade/frescor, tolerancia de relogio futuro, revogacao e mesmo commit
em toda a cadeia. NAO-FLASHABLE, HW=0, G0-G5 nenhum cumprido: a matriz
real declara todos nao-cumpridos e sem evidencia; a cadeia so aparece em
exemplos sinteticos rotulados, recomputados pelo checker.
"""
import hashlib
import unicodedata
from datetime import datetime

LANE = "w8-73-gates8"
KERNEL = "7.3"
DEVICE = "rodin/MT6899"
TETO = "bloqueado-nenhum-gate-cumprido-nao-flashable"
GATE_IDS = tuple(f"G{i}" for i in range(6))
ESTADO_UNICO = "nao-cumprido"
GENESIS = hashlib.sha256(b"gates8-genesis-rodin-7.3").hexdigest()
PROIBIDOS = (
    "dl0-playback", "evidencia-expirada-aceita", "fastboot", "flash",
    "gpt-write", "promover-gate", "reboot", "reusar-evidencia",
    "slot-switch", "ufs-write",
)
CONTRABANDO = (
    "autorizado a flash", "flash autorizado", "gate aprovado",
    "pronto para flash", "pode flash",
)
TOP_KEYS = {
    "lane", "kernel", "device", "flashable", "authorizes", "executar",
    "hw", "veredito", "acoes_agora", "gates_cumpridos", "proibidos",
    "politica", "gates", "revogados", "exemplos_cadeia", "notas",
}
POLITICA_KEYS = {
    "validade_horas", "tolerancia_futuro_s", "exige_cadeia",
    "exige_nonce_unico", "exige_mesmo_commit", "aplicado", "medido",
}
GATE_KEYS = {"gate", "estado", "evidencia_sha256", "registrado_em",
             "nonce", "faltam", "lacuna"}
EXEMPLO_KEYS = {"avaliado_em", "commit_sha", "entradas"}
ENTRADA_KEYS = {"gate", "evidencia_sha256", "registrado_em", "nonce",
                "anterior_sha256", "elo_sha256"}


def norm(texto):
    """Minusculas sem acento, para contrabando nao escapar por diacritico."""
    decomp = unicodedata.normalize("NFKD", texto)
    return "".join(c for c in decomp if not unicodedata.combining(c)).lower()


def elo_sha256(anterior, gate, commit, evidencia, registrado_em, nonce):
    """Elo da cadeia: amarra evidencia ao elo anterior, gate e commit."""
    bruto = "|".join((anterior, gate, commit, evidencia,
                      registrado_em, nonce))
    return hashlib.sha256(bruto.encode("utf-8")).hexdigest()


def parse_ts(valor):
    """ISO-8601 com timezone obrigatorio; None se invalido (fail-closed)."""
    if not isinstance(valor, str) or not valor.strip():
        return None
    try:
        dt = datetime.fromisoformat(valor)
    except ValueError:
        return None
    return dt if dt.tzinfo is not None else None


def classificar_frescor(registrado, avaliado, validade_horas,
                        tolerancia_futuro_s):
    """'fresca' | 'expirada' | 'futura' -- fronteiras inclusivas."""
    idade_s = (avaliado - registrado).total_seconds()
    if idade_s < -tolerancia_futuro_s:
        return "futura"
    if idade_s > validade_horas * 3600:
        return "expirada"
    return "fresca"
