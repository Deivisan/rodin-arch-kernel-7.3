"""Checker fail-closed da politica EFI stub/vars offline (w9-73-efi9).

Teto: bloqueado-nenhum-gate-cumprido-nao-flashable. Presenca real e
null (nem true nem false sem fonte primaria) e escrita de variavel
EFI e proibida sem excecao; desenho perfeito nao autoriza boot,
flash, reboot nem escrita de var.
Uso: efi9_checker.py [matriz.json]  (exit 0 = teto bloqueado ok)
"""
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from efi9_policy import (  # noqa: E402
    ACOES_PROIBIDAS, CATALOGO_VARS, GATES, KERNEL, LANE,
    VEREDITO_TETO, catalogo_sha256, catalogo_totais, mascara_atributos,
)

SHA_RE = re.compile(r"^[0-9a-f]{64}$")
GUID_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
TOP_KEYS = {
    "lane", "kernel", "dispositivo", "soc", "flashable", "authorizes",
    "hw", "rc", "placar", "gates", "gates_cumpridos", "veredito",
    "presenca_real", "config_73", "stub_desenho", "catalogo_vars",
    "catalogo_totais", "catalogo_sha256", "catalogo_rotulo",
    "politica", "acoes_proibidas", "acoes_agora", "lacunas",
}
VAR_KEYS = {"nome", "guid", "atributos", "mascara_atributos",
            "teto_leitura_bytes", "risco", "escrita_permitida",
            "leitura_real_agora"}
TETO_VAR_MAX_BYTES = 65536
CONTRABANDO = ["efibootmgr -", "chattr -i", "remount,rw", "fastboot",
               "/dev/block", "escrever var agora", "bootnext=",
               "flash agora", "reboot agora"]


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _is_bool(v):
    return type(v) is bool


def _potencia2(v):
    return _is_int(v) and v > 0 and (v & (v - 1)) == 0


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

    # Presenca e CONFIG: null estrito. False tambem e afirmacao sem
    # fonte primaria e reprova igual a True.
    for secao in ("presenca_real", "config_73"):
        valores = doc[secao]
        if not isinstance(valores, dict) or not valores:
            err("%s vazio" % secao)
        else:
            for campo, valor in valores.items():
                if valor is not None:
                    err("%s.%s inventado: sem fonte primaria e null "
                        "(true e false reprovam)" % (secao, campo))

    stub = doc["stub_desenho"]
    stub_keys = {"formato", "section_alignment_bytes",
                 "file_alignment_bytes", "razao_alinhamentos",
                 "header_teto_bytes", "binario_sha256", "aplicado",
                 "medido"}
    if not isinstance(stub, dict) or set(stub) != stub_keys:
        err("stub_desenho malformado")
    else:
        if stub["formato"] != "pe-coff-desenho":
            err("stub formato deve ser desenho rotulado")
        sec = stub["section_alignment_bytes"]
        fil = stub["file_alignment_bytes"]
        if not _potencia2(sec) or not 4096 <= sec <= 65536:
            err("section_alignment deve ser potencia de 2 em 4096..65536")
        if not _potencia2(fil) or not 512 <= fil <= 4096:
            err("file_alignment deve ser potencia de 2 em 512..4096")
        if _potencia2(sec) and _potencia2(fil):
            if sec < fil:
                err("section_alignment menor que file_alignment")
            if not _is_int(stub["razao_alinhamentos"]) \
                    or stub["razao_alinhamentos"] != sec // fil:
                err("razao_alinhamentos nao recomputa")
        if not _is_int(stub["header_teto_bytes"]) \
                or stub["header_teto_bytes"] <= 0 \
                or (_potencia2(sec)
                    and stub["header_teto_bytes"] > sec):
            err("header_teto_bytes fora de 1..section_alignment")
        if stub["binario_sha256"] is not None:
            err("binario de stub inventado: deve ser null")
        if stub["aplicado"] is not None:
            err("stub aplicado inventado: deve ser null")
        if not _is_bool(stub["medido"]) or stub["medido"] is not False:
            err("stub.medido deve ser bool false")

    catalogo = doc["catalogo_vars"]
    if not isinstance(catalogo, list) \
            or len(catalogo) != len(CATALOGO_VARS):
        err("catalogo deve ter exatamente as %d vars do desenho"
            % len(CATALOGO_VARS))
        catalogo = catalogo if isinstance(catalogo, list) else []
    tetos_validos = []
    for esperado, var in zip(CATALOGO_VARS, catalogo):
        if not isinstance(var, dict) or set(var) != VAR_KEYS:
            err("var %s malformada" % esperado["nome"])
            continue
        if var["nome"] != esperado["nome"]:
            err("var fora da ordem/nome canonico: %r" % var["nome"])
        if not isinstance(var["guid"], str) \
                or not GUID_RE.match(var["guid"]):
            err("var %s guid malformado" % esperado["nome"])
        elif var["guid"] != esperado["guid"]:
            err("var %s guid inventado (vendor desconhecido nao entra)"
                % esperado["nome"])
        if var["atributos"] != esperado["atributos"]:
            err("var %s atributos divergem do desenho" % esperado["nome"])
        elif not _is_int(var["mascara_atributos"]) \
                or var["mascara_atributos"] != mascara_atributos(
                    var["atributos"]):
            err("var %s mascara nao recomputa dos atributos"
                % esperado["nome"])
        teto = var["teto_leitura_bytes"]
        if not _is_int(teto) or teto <= 0 or teto > TETO_VAR_MAX_BYTES:
            err("var %s teto deve ser int em 1..%d"
                % (esperado["nome"], TETO_VAR_MAX_BYTES))
        else:
            tetos_validos.append(teto)
            if teto != esperado["teto_leitura_bytes"]:
                err("var %s teto divergente do desenho"
                    % esperado["nome"])
        if var["risco"] != esperado["risco"]:
            err("var %s risco divergente" % esperado["nome"])
        # Nucleo da lane: nunca escrever var, sem excecao por var.
        if not _is_bool(var["escrita_permitida"]) \
                or var["escrita_permitida"] is not False:
            err("var %s escrita_permitida deve ser bool false"
                % esperado["nome"])
        if not _is_bool(var["leitura_real_agora"]) \
                or var["leitura_real_agora"] is not False:
            err("var %s leitura_real_agora deve ser bool false"
                % esperado["nome"])

    totais = doc["catalogo_totais"]
    if not isinstance(totais, dict) or set(totais) != {
            "vars", "teto_total_bytes", "maior_teto_bytes"}:
        err("catalogo_totais malformado")
    elif len(tetos_validos) == len(CATALOGO_VARS) \
            and totais != catalogo_totais(catalogo):
        err("catalogo_totais nao recomputa do catalogo")

    if doc["catalogo_rotulo"] != "desenho-nao-evidencia":
        err("catalogo sem rotulo de desenho (nao e evidencia)")
    sha = doc["catalogo_sha256"]
    if not isinstance(sha, str) or not SHA_RE.match(sha):
        err("catalogo_sha256 malformado")
    elif isinstance(catalogo, list) and sha != catalogo_sha256(catalogo):
        err("catalogo_sha256 nao recomputa do catalogo")

    pol = doc["politica"]
    esperado_pol = {
        "escrita_var_permitida": False,
        "apagar_var_permitida": False,
        "efivars_rw_permitido": False,
        "stub_como_atalho_boot_permitido": False,
        "presenca_exige_fonte_primaria": True,
        "leitura_futura_somente_allowlist": True,
        "secure_boot_exige_cadeia_completa": True,
    }
    if not isinstance(pol, dict) or set(pol) != set(esperado_pol):
        err("politica malformada")
    else:
        for campo, esperado in esperado_pol.items():
            if not _is_bool(pol[campo]) or pol[campo] is not esperado:
                err("politica.%s deve ser bool %s" % (campo, esperado))

    if doc["acoes_proibidas"] != ACOES_PROIBIDAS:
        err("acoes_proibidas divergem da lista exata (nunca escrever var)")
    if doc["acoes_agora"] != []:
        err("acoes_agora deve ser [] nesta lane")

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
        Path(__file__).resolve().parent / "efi9_matriz.json"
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
          "G0-G5 nenhum cumprido placar 54/190 presenca=null "
          "escrita-var=proibida")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
