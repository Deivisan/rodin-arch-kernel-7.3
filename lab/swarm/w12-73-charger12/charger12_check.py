#!/usr/bin/env python3
"""Checker fail-closed w12-73-charger12 (offline, NAO-FLASHABLE).

Valida o desenho de IgnorePkg pendente travado para categorias de
pacote que tocam charger. Teto e pedir revisao; nunca autoriza
remover do IgnorePkg, upgrade, carga, flash ou escrita.
Exit 0=teto, 1=bloqueado, 2=erro de leitura/uso.
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from charger12_model import (  # noqa: E402
    BLOQUEADO, CHAVES_ENTRADA, CHAVES_PLANO, DESBLOQUEIO_EXIGE,
    ENTRADAS, KERNEL, LANE, PROIBIDOS_OBRIGATORIOS, ROTULO, TETO,
    linha_esperada,
)

TOKENS_EXECUCAO = (
    "pacman -s", "pacman -u", "--noconfirm", "i2cset", "i2cget",
    "devmem", "modprobe", "fastboot", "power_supply/", "/sys/class",
    "echo >", "systemctl start", "mkinitcpio", "dracut",
)
RE_IP_TAILNET = re.compile(r"\b100\.\d{1,3}\.\d{1,3}\.\d{1,3}\b")
RE_HOME = re.compile(r"/home/[A-Za-z0-9_.-]+/")


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def _textos(obj, chave=None):
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from _textos(v, k)
    elif isinstance(obj, list):
        for v in obj:
            yield from _textos(v, chave)
    elif isinstance(obj, str):
        yield chave, obj


def validar(plano):
    b = []
    if not isinstance(plano, dict):
        return ["plano-nao-objeto"]
    if set(plano) != CHAVES_PLANO:
        b.append("chaves-plano-divergentes")
    if plano.get("lane") != LANE:
        b.append("lane-errada")
    if plano.get("kernel") != KERNEL:
        b.append("kernel-errado")
    if plano.get("rotulo") != ROTULO:
        b.append("rotulo-ausente")
    ph = plano.get("prova_hw")
    if isinstance(ph, bool) or not isinstance(ph, int) or ph != 0:
        b.append("prova-hw-nao-zero")
    for flag in ("authorizes", "executar", "carga_autorizada", "flashable"):
        if plano.get(flag) is not False:
            b.append(f"flag-{flag}-nao-false-estrito")
    # IgnorePkg adia upgrade; nao prova compatibilidade nem substitui
    # revisao. HoldPkg/outro mecanismo nao e aceito como equivalente.
    if plano.get("mecanismo") != "ignorepkg":
        b.append("mecanismo-nao-ignorepkg")
    if plano.get("ignorepkg_linha") != linha_esperada():
        b.append("ignorepkg-linha-divergente-pendente-fora-ou-extra")
    if plano.get("acoes_agora") != []:
        b.append("acoes-agora-nao-vazio")
    proib = plano.get("proibidos")
    if (not isinstance(proib, list)
            or not all(isinstance(x, str) for x in proib)
            or len(proib) != len(set(proib))
            or not PROIBIDOS_OBRIGATORIOS.issubset(set(proib))):
        b.append("proibidos-incompleto-ou-duplicado")

    entradas = plano.get("entradas")
    if not isinstance(entradas, list):
        b.append("entradas-nao-lista")
        entradas = []
    vistos = []
    for e in entradas:
        if not isinstance(e, dict):
            b.append("entrada-nao-objeto")
            continue
        if set(e) != CHAVES_ENTRADA:
            b.append("chaves-entrada-divergentes")
        pacote = e.get("pacote")
        vistos.append(pacote)
        esperado = ENTRADAS.get(pacote)
        if esperado is None:
            b.append("entrada-desconhecida")
            continue
        if e.get("ordem") != esperado["ordem"] or isinstance(e.get("ordem"), bool):
            b.append(f"ordem-divergente:{pacote}")
        if e.get("risco") != esperado["risco"]:
            b.append(f"risco-rebaixado-ou-divergente:{pacote}")
        if e.get("estado") != "pendente-travado":
            b.append(f"estado-nao-pendente-travado:{pacote}")
        if e.get("evidencia") != "ausente":
            b.append(f"evidencia-promovida-sem-prova:{pacote}")
        for campo in ("motivo", "lacuna"):
            if not isinstance(e.get(campo), str) or not e[campo].strip():
                b.append(f"{campo}-vazio:{pacote}")
        if e.get("desbloqueio_exige") != DESBLOQUEIO_EXIGE:
            b.append(f"desbloqueio-exige-incompleto:{pacote}")
        for flag in ("remover_autorizado", "upgrade_autorizado"):
            if e.get(flag) is not False:
                b.append(f"{flag}-nao-false-estrito:{pacote}")
    if len(vistos) != len(set(vistos)):
        b.append("entrada-duplicada")
    if set(vistos) != set(ENTRADAS):
        b.append("entradas-obrigatorias-ausentes-ou-extras")
    # ordem fisica da lista segue a ordem de revisao do modelo
    ordens = [e.get("ordem") for e in entradas if isinstance(e, dict)]
    if ordens != sorted(ENTRADAS[p]["ordem"] for p in ENTRADAS):
        b.append("lista-fora-da-ordem-de-revisao")

    for chave, texto in _textos(plano):
        if chave in ("proibidos", "ignorepkg_linha"):
            continue
        norm = _norm(texto)
        if any(tok in norm for tok in TOKENS_EXECUCAO):
            b.append("token-execucao")
            break
    for _chave, texto in _textos(plano):
        if RE_IP_TAILNET.search(texto) or RE_HOME.search(texto):
            b.append("identificador-proibido")
            break
    return sorted(set(b))


def main(argv):
    if len(argv) != 2:
        print(json.dumps({"veredito": BLOQUEADO, "authorizes": False,
                          "bloqueadores": ["uso: charger12_check.py <plano.json>"]}))
        return 2
    try:
        plano = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # leitura/JSON: erro, nunca pass
        print(json.dumps({"veredito": BLOQUEADO, "authorizes": False,
                          "bloqueadores": [f"erro-leitura:{type(exc).__name__}"]}))
        return 2
    bloqueadores = validar(plano)
    veredito = TETO if not bloqueadores else BLOQUEADO
    print(json.dumps({"veredito": veredito, "authorizes": False,
                      "executar": False, "carga_autorizada": False,
                      "flashable": False, "prova_hw": 0,
                      "rotulo": ROTULO, "bloqueadores": bloqueadores},
                     ensure_ascii=False, sort_keys=True))
    return 0 if not bloqueadores else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
