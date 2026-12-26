#!/usr/bin/env python3
"""Checker DT overlay (dtbo) fail-closed — lane w1-73-overlay (7.3, rodin).

Offline, stdlib apenas. Valida FORMA e aritmetica exata de uma
descricao de overlay (cabecalho FDT, fragments, __fixups__,
__local_fixups__, compatible, base DTB, proveniencia); nao afirma
nenhum dtbo real do rodin. A matriz canonica e NAO_EXTRAIDO (tudo
null): nenhum overlay foi extraido nesta lane. Qualquer duvida = FAIL.

Travas do topo (inviolaveis, mesmo com dado completo e consistente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Dado completo NAO autoriza flash,
merge, escrita em particao dtbo nem escrita no rodin.

Uso: check_overlay.py <arquivo.json> [...]  -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w1-73-overlay/dtbo/v1"
LANE = "w1-73-overlay"
KERNEL = "7.3"
MAGIC_FDT = "d00dfeed"          # magic do FDT/dtbo (devicetree spec)
VERSAO_FDT, ULTIMA_COMP = 17, 16
CABECALHO_FDT = 40              # bytes do fdt_header
TETO_TOTALSIZE = 16 * 1024 * 1024  # sanidade do checker, nao dado real
PHANDLE_MAX = 0xFFFFFF00        # acima disso e faixa reservada/invalida
FONTES = {  # fonte de proveniencia -> pode apresentar dado hoje?
    "vendor": True,    # dtbo/overlay extraido do vendor
    "serie": True,     # serie de patches
    "hw66": True,      # observado no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,  # binding e schema, nunca conteudo de overlay
    "datasheet": False,  # datasheet ausente
    "hw73": False,     # medicao HW 7.3 ausente (HW=0)
}
METODOS = ("extracao_overlay", "extracao_serie", "medicao_hw66")
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "overlay", "proveniencia"}
OVERLAY = {"estado", "arquivo_dtbo", "base_dtb", "compatible", "fdt",
           "fragments", "fixups", "local_fixups"}
BASE = {"arquivo", "sha256"}
FDT = {"magic", "totalsize", "off_dt_struct", "off_dt_strings",
       "size_dt_struct", "size_dt_strings", "version", "last_comp_version"}
FRAGMENT = {"id", "target_path", "target_label", "phandle",
            "tamanho_bytes", "nos"}
FIXUP = {"simbolo", "fragment", "offset"}
LOCAL_FIXUP = {"fragment", "offset"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
DTBO_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.dtbo$")
DTB_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\.dtb$")
COMPAT_RE = re.compile(r"^[a-z0-9]+,[a-z0-9][a-z0-9._-]*$")
LABEL_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
NO_RE = re.compile(r"^[a-z0-9][a-z0-9,._+@-]*$")


class Falha(Exception):
    pass


def _int(v, nome, minimo=None, maximo=None):
    if isinstance(v, bool) or not isinstance(v, int):
        raise Falha(f"{nome}: inteiro obrigatorio (bool/float proibidos), veio {v!r}")
    if minimo is not None and v < minimo:
        raise Falha(f"{nome}: {v} < minimo {minimo}")
    if maximo is not None and v > maximo:
        raise Falha(f"{nome}: {v} > maximo {maximo}")
    return v


def _chaves(obj, esperado, nome):
    if not isinstance(obj, dict):
        raise Falha(f"{nome}: objeto obrigatorio, veio {type(obj).__name__}")
    if set(obj) != esperado:
        raise Falha(f"{nome}: chaves {sorted(obj)} != {sorted(esperado)}")


def _sem_float(obj, caminho="$"):
    if isinstance(obj, float):
        raise Falha(f"float proibido em {caminho}: {obj!r}")
    if isinstance(obj, dict):
        for k, v in obj.items():
            _sem_float(v, f"{caminho}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _sem_float(v, f"{caminho}[{i}]")


def _lista(v, nome, minimo, maximo):
    if not isinstance(v, list):
        raise Falha(f"{nome}: lista obrigatoria, veio {type(v).__name__}")
    if not minimo <= len(v) <= maximo:
        raise Falha(f"{nome}: {len(v)} itens fora de {minimo}..{maximo}")
    return v


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w1-73-overlay/7.3")
    # Travas do topo: fail-closed, sem excecao por dado completo.
    if doc["verdict"] != "BLOCKED":
        raise Falha(f"verdict {doc['verdict']!r} != BLOCKED (fail-closed)")
    if doc["authorizes"] is not False:
        raise Falha("authorizes tem de ser false (fail-closed)")
    if doc["flashable"] is not False:
        raise Falha("flashable tem de ser false: NAO-FLASHABLE")
    if doc["hw_executado"] != 0 or isinstance(doc["hw_executado"], bool):
        raise Falha("hw_executado tem de ser 0 (HW0 nesta lane)")
    _chaves(doc["gates"], set(GATES), "gates")
    for g in GATES:
        if doc["gates"][g] != "NAO-RODADO":
            raise Falha(f"gate {g}={doc['gates'][g]!r}: so NAO-RODADO nesta lane")

    ov = doc["overlay"]
    _chaves(ov, OVERLAY, "overlay")
    estado = ov["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"overlay.estado {estado!r} invalido")
    campos = ["arquivo_dtbo", "base_dtb", "compatible", "fdt",
              "fragments", "fixups", "local_fixups"]
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if ov[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas overlay.{c}={ov[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane).
    for c in campos:
        if ov[c] is None:
            raise Falha(f"EXTRAIDO mas overlay.{c} e null (parcial = FAIL)")

    if not isinstance(ov["arquivo_dtbo"], str) or not DTBO_RE.match(ov["arquivo_dtbo"]):
        raise Falha(f"arquivo_dtbo {ov['arquivo_dtbo']!r} tem de ser nome .dtbo simples")
    base = ov["base_dtb"]
    _chaves(base, BASE, "base_dtb")
    if not isinstance(base["arquivo"], str) or not DTB_RE.match(base["arquivo"]):
        raise Falha(f"base_dtb.arquivo {base['arquivo']!r} tem de ser nome .dtb simples")
    if base["arquivo"][:-4] == ov["arquivo_dtbo"][:-5]:
        raise Falha("base_dtb e arquivo_dtbo com mesmo nome-base (confusao dtb/dtbo)")
    if not isinstance(base["sha256"], str) or not SHA_RE.match(base["sha256"]):
        raise Falha("base_dtb.sha256 tem de ser 64 hex minusculo")

    compat = _lista(ov["compatible"], "compatible", 1, 16)
    for c in compat:
        if not isinstance(c, str) or not COMPAT_RE.match(c):
            raise Falha(f"compatible {c!r} fora do formato vendor,modelo minusculo")
    if len(set(compat)) != len(compat):
        raise Falha("compatible com duplicado")

    fdt = ov["fdt"]
    _chaves(fdt, FDT, "fdt")
    if fdt["magic"] != MAGIC_FDT:
        raise Falha(f"fdt.magic {fdt['magic']!r} != {MAGIC_FDT!r}")
    if fdt["version"] != VERSAO_FDT or fdt["last_comp_version"] != ULTIMA_COMP:
        raise Falha(f"fdt version/last_comp tem de ser {VERSAO_FDT}/{ULTIMA_COMP}")
    total = _int(fdt["totalsize"], "fdt.totalsize", CABECALHO_FDT, TETO_TOTALSIZE)
    regioes = {}
    for nome in ("struct", "strings"):
        off = _int(fdt[f"off_dt_{nome}"], f"fdt.off_dt_{nome}", CABECALHO_FDT)
        tam = _int(fdt[f"size_dt_{nome}"], f"fdt.size_dt_{nome}", 1)
        if off % 4 or tam % 4:
            raise Falha(f"regiao {nome} desalinhada (off/tamanho multiplos de 4)")
        if off + tam > total:
            raise Falha(f"regiao {nome} estoura totalsize ({off}+{tam} > {total})")
        regioes[nome] = (off, off + tam)
    (a0, a1), (b0, b1) = regioes["struct"], regioes["strings"]
    if a0 < b1 and b0 < a1:
        raise Falha("regioes struct e strings se sobrepoem")

    frags = _lista(ov["fragments"], "fragments", 1, 64)
    phandles, labels, soma = set(), {}, 0
    for i, fr in enumerate(frags):
        _chaves(fr, FRAGMENT, f"fragments[{i}]")
        if fr["id"] != f"fragment@{i}":
            raise Falha(f"fragments[{i}].id {fr['id']!r} != 'fragment@{i}' (sequencia)")
        path, label = fr["target_path"], fr["target_label"]
        if (path is None) == (label is None):
            raise Falha(f"fragment@{i}: exatamente um de target_path/target_label")
        if path is not None:
            if (not isinstance(path, str) or not path.startswith("/")
                    or "//" in path or ".." in path.split("/")
                    or (len(path) > 1 and path.endswith("/"))):
                raise Falha(f"fragment@{i}.target_path {path!r} nao e caminho absoluto limpo")
        else:
            if not isinstance(label, str) or not LABEL_RE.match(label):
                raise Falha(f"fragment@{i}.target_label {label!r} invalido")
            if label in labels:
                raise Falha(f"target_label {label!r} repetido")
            labels[label] = i
        ph = _int(fr["phandle"], f"fragment@{i}.phandle", 1, PHANDLE_MAX)
        if ph in phandles:
            raise Falha(f"phandle {ph} duplicado entre fragments")
        phandles.add(ph)
        tam = _int(fr["tamanho_bytes"], f"fragment@{i}.tamanho_bytes", 4)
        if tam % 4:
            raise Falha(f"fragment@{i}.tamanho_bytes desalinhado (multiplo de 4)")
        soma += tam
        nos = _lista(fr["nos"], f"fragment@{i}.nos", 1, 128)
        for no in nos:
            if not isinstance(no, str) or not NO_RE.match(no):
                raise Falha(f"fragment@{i} no {no!r} invalido")
        if len(set(nos)) != len(nos):
            raise Falha(f"fragment@{i}.nos com duplicado")
    if soma > fdt["size_dt_struct"]:
        raise Falha(f"soma dos fragments ({soma}) > size_dt_struct "
                    f"({fdt['size_dt_struct']})")

    def _celula(item, nome, chaves):
        _chaves(item, chaves, nome)
        idx = _int(item["fragment"], f"{nome}.fragment", 0, len(frags) - 1)
        off = _int(item["offset"], f"{nome}.offset", 0)
        if off % 4:
            raise Falha(f"{nome}.offset {off} desalinhado (celula de 4 bytes)")
        if off + 4 > frags[idx]["tamanho_bytes"]:
            raise Falha(f"{nome}: offset {off}+4 fora de fragment@{idx} "
                        f"({frags[idx]['tamanho_bytes']} bytes)")
        return idx, off

    fixups = _lista(ov["fixups"], "fixups", 0, 4096)
    celulas, simbolos = set(), set()
    for j, fx in enumerate(fixups):
        idx, off = _celula(fx, f"fixups[{j}]", FIXUP)
        if not isinstance(fx["simbolo"], str) or not LABEL_RE.match(fx["simbolo"]):
            raise Falha(f"fixups[{j}].simbolo {fx['simbolo']!r} invalido")
        if (idx, off) in celulas:
            raise Falha(f"fixups[{j}]: celula fragment@{idx}+{off} repetida")
        celulas.add((idx, off))
        simbolos.add(fx["simbolo"])
        if fx["simbolo"] in labels and labels[fx["simbolo"]] != idx:
            raise Falha(f"fixup de {fx['simbolo']!r} aponta fragment@{idx}, "
                        f"mas o target_label e de fragment@{labels[fx['simbolo']]}")
    for label, i in labels.items():
        if label not in simbolos:
            raise Falha(f"target_label {label!r} (fragment@{i}) sem __fixups__")
    for j, lf in enumerate(_lista(ov["local_fixups"], "local_fixups", 0, 4096)):
        idx, off = _celula(lf, f"local_fixups[{j}]", LOCAL_FIXUP)
        if (idx, off) in celulas:
            raise Falha(f"local_fixups[{j}]: celula fragment@{idx}+{off} "
                        "ja e fixup/local (uma celula, um dono)")
        celulas.add((idx, off))

    prov = doc["proveniencia"]
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de conteudo de overlay")
        raise Falha(f"fonte ausente ({fonte}) nao apresenta dado hoje")
    if prov["metodo"] not in METODOS:
        raise Falha(f"metodo {prov['metodo']!r} fora de {METODOS}")
    esperado = {"vendor": "extracao_overlay", "serie": "extracao_serie",
                "hw66": "medicao_hw66"}[fonte]
    if prov["metodo"] != esperado:
        raise Falha(f"metodo {prov['metodo']!r} nao casa com fonte {fonte!r}")
    if not isinstance(prov["sha256"], str) or not SHA_RE.match(prov["sha256"]):
        raise Falha("sha256 tem de ser 64 hex minusculo")


def carregar(texto):
    """JSON estrito: chave duplicada e constante nao-JSON sao FAIL."""
    def hook(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise Falha(f"chave duplicada no JSON: {k!r}")
            obj[k] = v
        return obj
    try:
        return json.loads(texto, object_pairs_hook=hook,
                          parse_constant=lambda c: (_ for _ in ()).throw(
                              Falha(f"constante proibida: {c}")))
    except Falha:
        raise
    except Exception as e:  # JSON invalido = FAIL, nunca PASS
        raise Falha(f"JSON invalido: {e}") from e


def main(argv):
    if len(argv) < 2:
        print("uso: check_overlay.py <arquivo.json> [...]", file=sys.stderr)
        return 2
    rc = 0
    for nome in argv[1:]:
        try:
            validar(carregar(Path(nome).read_text(encoding="utf-8")))
        except (Falha, OSError) as e:
            print(f"FAIL {nome}: {e}")
            rc = 1
        else:
            print(f"PASS {nome}")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
