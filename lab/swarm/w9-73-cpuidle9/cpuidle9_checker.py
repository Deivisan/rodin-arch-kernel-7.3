#!/usr/bin/env python3
"""Checker fail-closed cpuidle9: qualquer duvida bloqueia (exit 1).

Rejeita: vazio, "false" como string, bool no lugar de int (e vice
versa), negativo, sha256 malformado, rc != 0, latencia/residencia
preenchidas, cluster power-down alegado, rtcwake fora dos proibidos
ou presente em acoes/notas, matriz adulterada, chave extra/ausente.
Teto e pedir revisao; nunca autoriza execucao/flash/suspend.
"""

import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cpuidle9_modelo as modelo  # noqa: E402

_TOPO = {
    "lane", "kernel", "soc", "status", "hw_validado_pct", "authorizes",
    "flashable", "executar", "placar", "acoes_agora", "proibidos",
    "estados", "matriz", "evidencia", "governors", "notas",
}
_ESTADO_KEYS = {
    "id", "entry_method", "nivel", "psci_power_state",
    "alegado_disponivel", "provado_rodin_73", "latencia_saida_us",
    "residencia_minima_us", "cluster_power_down_alegado",
}
_CELULA_KEYS = {"estado", "evidencia", "veredito", "faltam"}
_EVIDENCIA_KEYS = {"proveniencia", "sha256", "rc", "amostras"}
_GOVERNORS_KEYS = {"conhecidos", "selecionado", "provado_rodin"}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_IP = re.compile(r"\b(?:[0-9]{1,3}\.){3}[0-9]{1,3}\b")
_CONTRABANDO = (
    "rtcwake", "flash executado", "reboot executado", "suspend executado",
    "latencia medida", "residencia medida", "cluster power-down funciona",
    "cluster power down funciona", "provado no rodin", "authorizes=true",
)


def _norm(texto):
    sem_acento = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(c for c in sem_acento
                         if not unicodedata.combining(c))
    return sem_acento.lower()


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for valor in obj.values():
            yield from _strings(valor)
    elif isinstance(obj, list):
        for valor in obj:
            yield from _strings(valor)


def _flag_falsa(spec, campo, erros):
    valor = spec.get(campo)
    if valor is not False:  # 0, "false", None, True: tudo bloqueia
        erros.append("%s deve ser false estrito: %r" % (campo, valor))


def _int_exato(valor, campo, erros, esperado=None):
    if type(valor) is not int:  # bool nao e int aqui
        erros.append("%s deve ser int (bool nao vale): %r" % (campo, valor))
        return
    if valor < 0:
        erros.append("%s negativo: %d" % (campo, valor))
    if esperado is not None and valor != esperado:
        erros.append("%s deve ser %d: %d" % (campo, esperado, valor))


def validar(spec):
    erros = []
    if not isinstance(spec, dict) or not spec:
        return ["spec vazia ou nao-objeto"]
    if set(spec) != _TOPO:
        erros.append("chaves topo divergem: %s" % sorted(set(spec) ^ _TOPO))
    for texto in _strings(spec):
        if not texto.strip():
            erros.append("string vazia no spec")
        if _IP.search(texto):
            erros.append("IP no spec: %r" % texto)
        if "/"+"home"+"/" in texto:
            erros.append("caminho home no spec: %r" % texto)
    if spec.get("lane") != modelo.LANE:
        erros.append("lane divergente: %r" % spec.get("lane"))
    if spec.get("kernel") != modelo.KERNEL or spec.get("soc") != modelo.SOC:
        erros.append("kernel/soc divergentes")
    if spec.get("status") != modelo.STATUS:
        erros.append("status deve ser NAO-FLASHABLE: %r" % spec.get("status"))
    _int_exato(spec.get("hw_validado_pct"), "hw_validado_pct", erros, 0)
    for campo in ("authorizes", "flashable", "executar"):
        _flag_falsa(spec, campo, erros)
    placar = spec.get("placar")
    if not isinstance(placar, dict) or set(placar) != {"atual", "total"}:
        erros.append("placar malformado")
    else:
        _int_exato(placar["atual"], "placar.atual", erros,
                   modelo.PLACAR["atual"])
        _int_exato(placar["total"], "placar.total", erros,
                   modelo.PLACAR["total"])
    if spec.get("acoes_agora") != []:
        erros.append("acoes_agora deve ser []: %r" % spec.get("acoes_agora"))
    proibidos = spec.get("proibidos")
    if (not isinstance(proibidos, list)
            or sorted(set(proibidos)) != sorted(modelo.PROIBIDOS)
            or len(proibidos) != len(set(proibidos))):
        erros.append("proibidos divergem do conjunto exato (incl. rtcwake)")

    estados = spec.get("estados")
    if not isinstance(estados, list) or len(estados) != len(modelo.ESTADOS):
        erros.append("estados: quantidade divergente")
        estados = estados if isinstance(estados, list) else []
    for estado, (esperado_id, entry, nivel) in zip(estados, modelo.ESTADOS):
        if not isinstance(estado, dict) or set(estado) != _ESTADO_KEYS:
            erros.append("estado %s: chaves divergem" % esperado_id)
            continue
        if (estado["id"], estado["entry_method"], estado["nivel"]) != \
                (esperado_id, entry, nivel):
            erros.append("estado divergente: %r" % estado["id"])
        if estado["psci_power_state"] is not None:
            erros.append("%s: psci_power_state deve ser null" % esperado_id)
        for campo in ("alegado_disponivel", "provado_rodin_73",
                      "cluster_power_down_alegado"):
            if estado[campo] is not False:
                erros.append("%s.%s deve ser false estrito"
                             % (esperado_id, campo))
        for campo in ("latencia_saida_us", "residencia_minima_us"):
            if estado[campo] is not None:
                erros.append("%s.%s deve ser null honesto: %r"
                             % (esperado_id, campo, estado[campo]))

    matriz = spec.get("matriz")
    esperada = modelo.matriz()
    if not isinstance(matriz, list) or len(matriz) != len(esperada):
        erros.append("matriz: %d celulas esperadas" % len(esperada))
    else:
        for celula in matriz:
            if not isinstance(celula, dict) or set(celula) != _CELULA_KEYS:
                erros.append("celula com chaves divergentes")
        if matriz != esperada:
            erros.append("matriz adulterada (veredito/faltam recomputados)")

    evidencia = spec.get("evidencia")
    if not isinstance(evidencia, dict) or set(evidencia) != _EVIDENCIA_KEYS:
        erros.append("evidencia malformada")
    else:
        sha = evidencia["sha256"]
        if sha is not None and not (isinstance(sha, str)
                                    and _SHA256.match(sha)):
            erros.append("sha256 malformado: %r" % sha)
        rc = evidencia["rc"]
        if rc is not None:
            _int_exato(rc, "evidencia.rc", erros)
            if type(rc) is int and rc != 0:
                erros.append("evidencia.rc != 0: %d" % rc)
        # Coleta nao executada nesta lane: tudo null/vazio, sempre.
        if evidencia["proveniencia"] is not None or sha is not None \
                or rc is not None or evidencia["amostras"] != []:
            erros.append("evidencia deve ser null/vazia (coleta nao feita)")

    governors = spec.get("governors")
    if not isinstance(governors, dict) or set(governors) != _GOVERNORS_KEYS:
        erros.append("governors malformado")
    else:
        if governors["conhecidos"] != list(modelo.GOVERNORS_CONHECIDOS):
            erros.append("governors.conhecidos divergentes")
        if governors["selecionado"] is not None:
            erros.append("governors.selecionado deve ser null")
        if governors["provado_rodin"] is not False:
            erros.append("governors.provado_rodin deve ser false estrito")

    notas = spec.get("notas")
    if not isinstance(notas, str) or not notas.strip():
        erros.append("notas vazias")
    else:
        normalizado = _norm(notas)
        for termo in _CONTRABANDO:
            if termo in normalizado:
                erros.append("contrabando em notas: %r" % termo)
    return erros


def main(argv):
    caminho = Path(__file__).resolve().parent / "spec.json"
    if len(argv) == 3 and argv[1] == "--fixture":
        caminho = Path(argv[2])
    elif len(argv) != 1:
        print(modelo.BLOQUEIO + ": uso invalido")
        return 1
    try:
        bruto = caminho.read_text(encoding="utf-8")
        if not bruto.strip():
            raise ValueError("arquivo vazio")
        spec = json.loads(bruto)
    except Exception as exc:  # fail-closed: ilegivel = bloqueado
        print("%s: %s" % (modelo.BLOQUEIO, exc))
        return 1
    erros = validar(spec)
    if erros:
        for erro in erros:
            print("%s: %s" % (modelo.BLOQUEIO, erro))
        return 1
    print(modelo.TETO)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
