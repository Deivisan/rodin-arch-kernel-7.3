"""Checker fail-closed da politica kexec/kdump offline (w9-73-kexec9).

Teto: bloqueado-nenhum-gate-cumprido-nao-flashable. Nem cadeia
sintetica perfeita autoriza kexec, boot, flash ou reboot.
Uso: kexec9_checker.py [matriz.json]  (exit 0 = teto bloqueado ok)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kexec9_policy import (  # noqa: E402
    ACOES_PROIBIDAS, GATES, GENESE, KERNEL, LANE, PAPEIS_CADEIA,
    RAM_DECLARADA_MIB, VEREDITO_TETO, elo, percentual_x100,
)

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
TOP_KEYS = {
    "lane", "kernel", "dispositivo", "soc", "flashable", "authorizes",
    "hw", "rc", "placar", "gates", "gates_cumpridos", "veredito", "ram",
    "crashkernel", "destino_real", "config_73", "politica",
    "acoes_proibidas", "acoes_agora", "cadeia_sintetica", "lacunas",
}
CONTRABANDO = ["kexec -e", "kexec -l", "kexec --exec", "kexec --load",
               "fastboot", "/dev/block", "flash agora", "reboot agora"]


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _is_bool(v):
    return type(v) is bool


def _norm(s):
    return unicodedata.normalize("NFKD", s).encode(
        "ascii", "ignore").decode().lower()


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _strings(v)


def validate(doc):
    erros = []

    def err(msg):
        erros.append(msg)

    if not isinstance(doc, dict) or not doc:
        return ["documento vazio ou nao-objeto"]
    if set(doc) != TOP_KEYS:
        err("chaves topo divergem: %s" % sorted(set(doc) ^ TOP_KEYS))
        return erros  # fail-closed: sem schema exato, nao segue

    if doc["lane"] != LANE or not doc["lane"]:
        err("lane invalida")
    if doc["kernel"] != KERNEL:
        err("kernel != 7.3")
    if doc["dispositivo"] != "rodin" or doc["soc"] != "MT6899":
        err("dispositivo/soc divergem")
    for campo in ("flashable", "authorizes"):
        if not _is_bool(doc[campo]) or doc[campo] is not False:
            err("%s deve ser bool false (string/true reprova)" % campo)
    if not _is_int(doc["hw"]) or doc["hw"] != 0:
        err("hw deve ser int 0 (bool/negativo/positivo reprova)")
    if not _is_int(doc["rc"]) or doc["rc"] != 0:
        err("rc deve ser int 0")
    if doc["veredito"] != VEREDITO_TETO:
        err("veredito acima do teto bloqueado")

    placar = doc["placar"]
    if not isinstance(placar, dict) or set(placar) != {"feitos", "total"} \
            or not _is_int(placar.get("feitos")) \
            or not _is_int(placar.get("total")) \
            or placar["feitos"] != 54 or placar["total"] != 190:
        err("placar deve ser int 54/190 intacto")

    gates = doc["gates"]
    if not isinstance(gates, list) or len(gates) != len(GATES):
        err("gates deve listar G0-G5")
    else:
        for esperado, g in zip(GATES, gates):
            if not isinstance(g, dict) or set(g) != {"gate", "estado"} \
                    or g["gate"] != esperado \
                    or g["estado"] != "nao-cumprido":
                err("gate %s promovido ou malformado" % esperado)
    if doc["gates_cumpridos"] != []:
        err("gates_cumpridos deve ser [] (nenhum cumprido)")

    ram = doc["ram"]
    if not isinstance(ram, dict) \
            or set(ram) != {"declarada_mib", "fonte", "medida_mib"}:
        err("ram malformada")
    else:
        if not _is_int(ram["declarada_mib"]) \
                or ram["declarada_mib"] != RAM_DECLARADA_MIB:
            err("ram declarada deve ser int 12288 MiB (12 GiB)")
        if not isinstance(ram["fonte"], str) or not ram["fonte"].strip():
            err("ram.fonte vazia")
        if ram["medida_mib"] is not None:
            err("ram.medida_mib sem medicao deve ser null")

    ck = doc["crashkernel"]
    ck_keys = {"reserva_proposta_mib", "reserva_min_mib", "reserva_max_mib",
               "percentual_ram_x100", "aplicado_mib", "medido"}
    if not isinstance(ck, dict) or set(ck) != ck_keys:
        err("crashkernel malformado")
    else:
        for campo in ("reserva_proposta_mib", "reserva_min_mib",
                      "reserva_max_mib", "percentual_ram_x100"):
            if not _is_int(ck[campo]) or ck[campo] <= 0:
                err("crashkernel.%s deve ser int positivo" % campo)
        if all(_is_int(ck[c]) for c in ck_keys - {"aplicado_mib", "medido"}):
            if not (ck["reserva_min_mib"] <= ck["reserva_proposta_mib"]
                    <= ck["reserva_max_mib"]):
                err("reserva proposta fora da faixa min/max")
            if ck["reserva_max_mib"] > RAM_DECLARADA_MIB // 16:
                err("reserva max acima de 1/16 da RAM declarada")
            if ck["reserva_proposta_mib"] >= RAM_DECLARADA_MIB:
                err("reserva nao pode alcancar a RAM declarada")
            if ck["percentual_ram_x100"] != percentual_x100(
                    ck["reserva_proposta_mib"], RAM_DECLARADA_MIB):
                err("percentual_ram_x100 nao recomputa")
        if ck["aplicado_mib"] is not None:
            err("crashkernel aplicado inventado: deve ser null")
        if not _is_bool(ck["medido"]) or ck["medido"] is not False:
            err("crashkernel.medido deve ser bool false")

    destino = doc["destino_real"]
    if not isinstance(destino, dict) or not destino:
        err("destino_real vazio")
    else:
        for campo, valor in destino.items():
            if valor is not None:
                err("destino_real.%s inventado: sem fonte 7.3 e null" % campo)
    config = doc["config_73"]
    if not isinstance(config, dict) or not config:
        err("config_73 vazio")
    else:
        for campo, valor in config.items():
            if valor is not None:
                err("config_73.%s inventado: sem fonte 7.3 e null" % campo)

    pol = doc["politica"]
    esperado_pol = {
        "atalho_flash_permitido": False,
        "atalho_boot_permitido": False,
        "kexec_exige_cadeia_completa": True,
        "assinatura_exigida": True,
        "hash_exigido": True,
        "reserva_exige_medicao": True,
    }
    if not isinstance(pol, dict) or set(pol) != set(esperado_pol):
        err("politica malformada")
    else:
        for campo, esperado in esperado_pol.items():
            if not _is_bool(pol[campo]) or pol[campo] is not esperado:
                err("politica.%s deve ser bool %s" % (campo, esperado))

    if doc["acoes_proibidas"] != ACOES_PROIBIDAS:
        err("acoes_proibidas divergem da lista exata (kexec nao e atalho)")
    if doc["acoes_agora"] != []:
        err("acoes_agora deve ser [] nesta lane")

    cadeia = doc["cadeia_sintetica"]
    if not isinstance(cadeia, dict) \
            or set(cadeia) != {"rotulo", "evidencia", "elos"}:
        err("cadeia_sintetica malformada")
    else:
        if cadeia["rotulo"] != "sintetica-nao-evidencia":
            err("cadeia sem rotulo sintetico")
        if not _is_bool(cadeia["evidencia"]) \
                or cadeia["evidencia"] is not False:
            err("cadeia sintetica nao pode virar evidencia")
        elos = cadeia["elos"]
        if not isinstance(elos, list) or len(elos) != len(PAPEIS_CADEIA):
            err("cadeia deve ter kernel/initramfs/dtb")
        else:
            anterior = GENESE
            vistos = set()
            for ordem, (papel, e) in enumerate(zip(PAPEIS_CADEIA, elos)):
                if not isinstance(e, dict) or set(e) != {
                        "ordem", "papel", "sha256", "anterior", "elo"}:
                    err("elo %d malformado" % ordem)
                    continue
                if not _is_int(e["ordem"]) or e["ordem"] != ordem:
                    err("elo %d ordem invalida" % ordem)
                if e["papel"] != papel:
                    err("elo %d papel divergente" % ordem)
                for campo in ("sha256", "anterior", "elo"):
                    if not isinstance(e[campo], str) \
                            or not SHA_RE.match(e[campo]):
                        err("elo %d %s sha256 malformado" % (ordem, campo))
                if e["sha256"] in vistos:
                    err("hash reusado entre papeis da cadeia")
                vistos.add(e["sha256"])
                if e["anterior"] != anterior:
                    err("elo %d anterior quebrado" % ordem)
                if isinstance(e["sha256"], str) and SHA_RE.match(e["sha256"]) \
                        and e["elo"] != elo(e["anterior"], papel, e["sha256"]):
                    err("elo %d nao recomputa" % ordem)
                anterior = e["elo"] if isinstance(e["elo"], str) else anterior

    lacunas = doc["lacunas"]
    if not isinstance(lacunas, list) or not lacunas \
            or any(not isinstance(x, str) or not x.strip() for x in lacunas):
        err("lacunas deve ser lista nao-vazia de strings")

    for s in _strings(doc):
        ns = _norm(s)
        for token in CONTRABANDO:
            if token in ns:
                err("contrabando executavel em string: %r" % s)
    return erros


def main(argv):
    caminho = Path(argv[1]) if len(argv) > 1 else \
        Path(__file__).resolve().parent / "kexec9_matriz.json"
    try:
        bruto = caminho.read_text(encoding="utf-8")
    except OSError as exc:
        print("FAIL leitura: %s" % exc)
        return 1
    if not bruto.strip():
        print("FAIL arquivo vazio")
        return 1
    try:
        doc = json.loads(bruto)
    except json.JSONDecodeError as exc:
        print("FAIL json invalido: %s" % exc)
        return 1
    erros = validate(doc)
    if erros:
        for e in erros:
            print("FAIL %s" % e)
        return 1
    print("OK teto bloqueado: NAO-FLASHABLE HW=0 authorizes=false "
          "G0-G5 nenhum cumprido placar 54/190")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
