"""therm12: desenho/topologia das thermal zones (7.3 rodin, NAO-FLASHABLE).

Eixo novo: a FORMA do conjunto de zonas. Desenho travado = exatamente
duas folhas independentes (cpu-thermal canal placeholder 0,
gpu-thermal canal placeholder 1), sem zona agregada/sintetica/
fantasma, sem hierarquia pai-filho, sem sensor ou canal
compartilhado, trips=[] e cooling-maps=0. Nenhum trip inventado.
HW=0: nada aqui e medicao nem autoriza flip.
"""

SCHEMA = "rodin-therm12-zonas-desenho/v1"
KERNEL = "7.3"
DEVICE = "rodin"
SOC = "MT6899"
LANE = "w12-73-therm12"
MODELO = "folhas-independentes-sem-hierarquia"
POLITICA = "desenho-duas-folhas-independentes-fail-closed"
# type -> canal placeholder esperado (desenho, nao afirmacao de HW)
ZONAS_ESPERADAS = {"cpu-thermal": 0, "gpu-thermal": 1}
TOPOLOGIA_FALSA = (
    "zona_agregada", "zona_sintetica", "zona_fantasma",
    "hierarquia_pai_filho", "compartilhar_sensor",
    "compartilhar_canal", "sensor_sem_zona", "zona_sem_sensor",
)
FLIP_BLOCKER0 = "hw0_lane_never_authorizes_flip"


def _int_estrito(v):
    return isinstance(v, int) and not isinstance(v, bool)


def avaliar_topologia(zonas):
    """Funcao pura: lista de codigos de violacao da topologia.

    Nao decide temperatura nem acao termica; so a forma do desenho.
    Lixo nao explode: tipo errado vira codigo, nao excecao.
    """
    erros = []
    if not isinstance(zonas, list):
        return ["ZONAS_TIPO_INVALIDO"]
    if len(zonas) != len(ZONAS_ESPERADAS):
        erros.append("CARDINALIDADE_INVALIDA")
    tipos, canais, sensores = [], [], []
    for z in zonas:
        if not isinstance(z, dict):
            erros.append("ZONA_TIPO_INVALIDO")
            continue
        t = z.get("type")
        if t not in ZONAS_ESPERADAS:
            erros.append("ZONA_FANTASMA")  # type fora do desenho
        else:
            tipos.append(t)
            if z.get("canal_placeholder") != ZONAS_ESPERADAS[t] \
                    or not _int_estrito(z.get("canal_placeholder")):
                erros.append("CANAL_DIVERGENTE")
        if z.get("status") != "disabled":
            erros.append("ZONA_OKAY_SEM_PROVA")
        if z.get("papel") != "folha":
            erros.append("PAPEL_NAO_FOLHA")
        if z.get("agrega") != []:
            erros.append("ZONA_AGREGADA")
        if z.get("pai") is not None:
            erros.append("HIERARQUIA_PAI_FILHO")
        if z.get("trips") != []:
            erros.append("TRIP_INVENTADO")
        ref = z.get("sensor_ref")
        if not isinstance(ref, str) or not ref:
            erros.append("ZONA_SEM_SENSOR")
        else:
            sensores.append(ref)
        if _int_estrito(z.get("canal_placeholder")):
            canais.append(z["canal_placeholder"])
    if len(tipos) != len(set(tipos)):
        erros.append("TYPE_DUPLICADO")
    if set(tipos) != set(ZONAS_ESPERADAS):
        erros.append("ZONA_AUSENTE")
    if len(canais) != len(set(canais)):
        erros.append("CANAL_COMPARTILHADO")
    if len(sensores) != len(set(sensores)):
        erros.append("SENSOR_COMPARTILHADO")
    return sorted(set(erros))
