"""w7-73-suspend7: politica userspace de suspend (desenho offline).

Eixo novo vs lanes anteriores: w1 inventariou estados/fontes/gates,
w6/w37/w38 cruzaram PSCI/estado x wakeup x RTC, w3 sequenciou
fases/abort. Aqui e a camada de DECISAO userspace: gatilho (tampa,
tecla, idle, bateria, termica, carregador, modem) x inibidor
(logind block/delay, wakelock kernel) x estado pedido, mais limiares
de bateria com histerese e parsers somente-leitura de logind.conf e
lista de inibidores. Nada executa suspend: authorizes=false sempre.
"""
from __future__ import annotations

GATILHOS = [
    "tampa-fechada", "tecla-power", "idle-timeout", "bateria-baixa",
    "bateria-critica", "termica-alta", "carregador-removido",
    "chamada-modem",
]
INIBIDORES = ["nenhum", "block-logind", "delay-logind", "wakelock-kernel"]
ESTADOS = ["s2idle-desenho", "deep-hipotetico", "disk-hipotetico"]

# Precedencia de bloqueio (primeiro que casa vence):
# inibidor-block > inibidor-delay > termica > bateria-critica >
# sem-deep/disk-sem-resume > desenho-s2idle-sem-autorizacao.
def veredito(gatilho, inibidor, estado):
    if gatilho not in GATILHOS or inibidor not in INIBIDORES or estado not in ESTADOS:
        raise ValueError("eixo desconhecido")
    if inibidor in ("block-logind", "wakelock-kernel"):
        return "bloqueado-inibidor-block", ["inibidor-liberado", "ok-explicito"]
    if inibidor == "delay-logind":
        return "adiado-inibidor-delay", ["janela-delay-expirada", "ok-explicito"]
    if gatilho == "termica-alta":
        # Suspend nao dissipa calor nem para fonte termica; reter calor
        # em s2idle/deep piora. Politica certa e throttle/desligar (desenho).
        return "bloqueado-termica-nao-suspende", ["politica-termica-desenho", "ok-explicito"]
    if gatilho == "bateria-critica":
        # Suspender com bateria critica drena ate morte e perde estado;
        # desenho exige desligar/hibernar, nao suspend.
        return "bloqueado-critica-exige-desligar-desenho", ["politica-critica-desenho", "ok-explicito"]
    if estado == "deep-hipotetico":
        return "bloqueado-sem-deep", ["spm-dram-self-refresh", "fonte-wake-provada", "ok-explicito"]
    if estado == "disk-hipotetico":
        return "bloqueado-disk-sem-resume", ["resume-device", "imagem-hibernacao", "ok-explicito"]
    return "desenho-s2idle-sem-autorizacao", ["inventario-ro-rodin", "ok-explicito"]


def matriz():
    celulas = []
    for g in GATILHOS:
        for i in INIBIDORES:
            for e in ESTADOS:
                v, faltam = veredito(g, i, e)
                celulas.append({"gatilho": g, "inibidor": i, "estado": e,
                                "veredito": v, "faltam": faltam})
    return celulas


# --- Limiares de bateria (desenho, nao medido, nao aplicado) ---
def validar_limiares(lim):
    """Retorna lista de erros; vazio = ok. Fail-closed p/ bool/str/float."""
    erros = []
    if not isinstance(lim, dict) or set(lim) != {
            "critica_pct", "baixa_pct", "histerese_pct", "aplicado", "medido"}:
        return ["limiares-chaves"]
    for k in ("critica_pct", "baixa_pct", "histerese_pct"):
        v = lim[k]
        if isinstance(v, bool) or not isinstance(v, int) or not 0 <= v <= 100:
            erros.append(f"limiar-{k}")
    if erros:
        return erros
    if not lim["critica_pct"] < lim["baixa_pct"]:
        erros.append("limiar-ordem-critica-baixa")
    if lim["histerese_pct"] < 1:
        erros.append("limiar-histerese-minima")
    if lim["baixa_pct"] + lim["histerese_pct"] > 100:
        erros.append("limiar-histerese-estoura")
    if lim["aplicado"] is not False or lim["medido"] is not False:
        erros.append("limiar-aplicado-ou-medido")
    return erros


def classificar_bateria(pct, lim):
    if isinstance(pct, bool) or not isinstance(pct, int) or not 0 <= pct <= 100:
        raise ValueError("pct invalido")
    if validar_limiares(lim):
        raise ValueError("limiares invalidos")
    if pct <= lim["critica_pct"]:
        return "critica"
    if pct <= lim["baixa_pct"]:
        return "baixa"
    return "normal"


def proxima_classe_bateria(anterior, pct, lim):
    """Histerese: sair de baixa/critica exige pct > limiar + histerese,
    senao oscila suspend/resume a cada leitura do gauge."""
    atual = classificar_bateria(pct, lim)
    if anterior not in ("normal", "baixa", "critica"):
        raise ValueError("classe anterior desconhecida")
    ordem = {"normal": 0, "baixa": 1, "critica": 2}
    if ordem[atual] >= ordem[anterior]:
        return atual  # piorou ou igual: imediato
    limiar = lim["critica_pct"] if anterior == "critica" else lim["baixa_pct"]
    if pct > limiar + lim["histerese_pct"]:
        return atual
    return anterior  # dentro da banda: mantem


# --- Parsers somente-leitura (texto sintetico rotulado) ---
_LOGIND = {
    "HandleLidSwitch": {"ignore", "suspend", "hibernate", "poweroff", "lock"},
    "HandlePowerKey": {"ignore", "suspend", "hibernate", "poweroff", "lock"},
    "IdleAction": {"ignore", "suspend", "hibernate", "poweroff", "lock"},
    "SuspendMode": {"suspend", "hibernate", "hybrid-sleep"},
}


def parse_logind_conf(texto):
    """Vazio = tudo None (desconhecido, nunca default inventado).
    Duplicata/chave ou valor desconhecido/linha sem '=' = erro."""
    if not isinstance(texto, str):
        raise ValueError("texto nao-str")
    out = {k: None for k in _LOGIND}
    for linha in texto.splitlines():
        s = linha.strip()
        if not s or s.startswith("#") or s.startswith(";") or s.startswith("["):
            continue
        if "=" not in s:
            raise ValueError("linha sem =")
        chave, valor = (p.strip() for p in s.split("=", 1))
        if chave not in _LOGIND:
            raise ValueError(f"chave desconhecida {chave}")
        if out[chave] is not None:
            raise ValueError(f"duplicata {chave}")
        if valor not in _LOGIND[chave]:
            raise ValueError(f"valor invalido {chave}")
        out[chave] = valor
    return out


def parse_inibidores(texto):
    """Linhas 'quem:oque:modo', modo block|delay. Vazio = [].
    Duplicata exata, modo invalido ou campo vazio = erro."""
    if not isinstance(texto, str):
        raise ValueError("texto nao-str")
    out, vistos = [], set()
    for linha in texto.splitlines():
        s = linha.strip()
        if not s:
            continue
        partes = s.split(":")
        if len(partes) != 3 or any(not p.strip() for p in partes):
            raise ValueError("inibidor malformado")
        quem, oque, modo = (p.strip() for p in partes)
        if modo not in ("block", "delay"):
            raise ValueError("modo invalido")
        if s in vistos:
            raise ValueError("inibidor duplicado")
        vistos.add(s)
        out.append({"quem": quem, "oque": oque, "modo": modo})
    return out
