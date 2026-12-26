#!/usr/bin/env python3
"""Checker PMIC fail-closed — lane w1-73-pmic (kernel 7.3, rodin).

Offline, stdlib apenas. Valida FORMA e aritmetica exata de uma
descricao PMIC (chip/barramento/rails/proveniencia); nao afirma
nenhum chip, rail ou tensao real do rodin. A matriz canonica e
NAO_EXTRAIDO (tudo null): so o SoC MT6899 e conhecido. Qualquer
duvida = FAIL.

Travas do topo (inviolaveis, mesmo com dado completo e consistente):
verdict=BLOCKED, authorizes=false, flashable=false (NAO-FLASHABLE),
hw_executado=0, gates=NAO-RODADO. Dado completo NAO autoriza flash,
merge, escrita em registrador PMIC nem escrita no rodin.

Uso: check_pmic.py <arquivo.json> [...]  -> exit 0 se todos PASS.
"""
import json
import re
import sys
from pathlib import Path

SCHEMA = "w1-73-pmic/pmic/v1"
LANE = "w1-73-pmic"
KERNEL = "7.3"
SOC = "MT6899"
BARRAMENTOS = ("spmi", "i2c")
TIPOS = ("buck", "ldo")
FONTES = {  # fonte de proveniencia -> pode apresentar dado hoje?
    "vendor": True,    # overlay/recibo do vendor
    "serie": True,     # serie de patches
    "hw66": True,      # medido no 6.6 (nao transfere sozinho p/ 7.3)
    "binding": False,  # binding e schema, nunca rail/tensao
    "datasheet": False,  # datasheet do PMIC ausente
    "hw73": False,     # medicao HW 7.3 ausente (HW=0)
}
METODOS = ("extracao_overlay", "extracao_serie", "medicao_hw66")
GATES = ("apply", "checkpatch", "dtc", "dtbs_check", "qemu", "hw")
TOPO = {"schema", "lane", "kernel", "verdict", "authorizes", "flashable",
        "hw_executado", "gates", "soc", "pmic", "proveniencia"}
PMIC = {"estado", "chip", "barramento", "endereco", "rails"}
RAIL = {"nome", "tipo", "vin_uv", "vout_min_uv", "vout_max_uv",
        "vout_step_uv", "vout_default_uv", "imax_ua", "always_on"}
PROV = {"fonte", "metodo", "sha256"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
CHIP_RE = re.compile(r"^mt[0-9]{4}[a-z]?$")  # forma MTK, nao dado real
NOME_RE = re.compile(r"^[a-z][a-z0-9_]{0,31}$")
# Tetos de sanidade do checker (politica de forma, nao dado do rodin):
TETO_UV = 6_000_000        # 6 V
TETO_IMAX_UA = 10_000_000  # 10 A por rail
MAX_RAILS = 64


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


def _bool(v, nome):
    if not isinstance(v, bool):
        raise Falha(f"{nome}: bool obrigatorio, veio {v!r}")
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


def _rail(r, idx):
    nome_campo = f"rails[{idx}]"
    _chaves(r, RAIL, nome_campo)
    nome = r["nome"]
    if not isinstance(nome, str) or not NOME_RE.match(nome):
        raise Falha(f"{nome_campo}.nome {nome!r} fora da forma ^[a-z][a-z0-9_]{{0,31}}$")
    if r["tipo"] not in TIPOS:
        raise Falha(f"rail {nome}: tipo {r['tipo']!r} fora de {TIPOS}")
    vin = _int(r["vin_uv"], f"rail {nome}.vin_uv", 1, TETO_UV)
    vmin = _int(r["vout_min_uv"], f"rail {nome}.vout_min_uv", 1, TETO_UV)
    vmax = _int(r["vout_max_uv"], f"rail {nome}.vout_max_uv", 1, TETO_UV)
    step = _int(r["vout_step_uv"], f"rail {nome}.vout_step_uv", 1, TETO_UV)
    vdef = _int(r["vout_default_uv"], f"rail {nome}.vout_default_uv", 1, TETO_UV)
    _int(r["imax_ua"], f"rail {nome}.imax_ua", 1, TETO_IMAX_UA)
    _bool(r["always_on"], f"rail {nome}.always_on")
    if vmin > vmax:
        raise Falha(f"rail {nome}: vout_min_uv > vout_max_uv")
    if not vmin <= vdef <= vmax:
        raise Falha(f"rail {nome}: vout_default_uv fora de [min,max]")
    if (vmax - vmin) % step != 0 or (vdef - vmin) % step != 0:
        raise Falha(f"rail {nome}: passo nao fecha (range/default fora da grade)")
    # Buck e LDO so abaixam: saida maxima tem de ficar abaixo da entrada.
    if vmax >= vin:
        raise Falha(f"rail {nome}: {r['tipo']} sem queda (vout_max_uv >= vin_uv)")
    return nome


def validar(doc):
    """Levanta Falha na primeira violacao; retorna None se PASS de forma."""
    _sem_float(doc)
    _chaves(doc, TOPO, "topo")
    if doc["schema"] != SCHEMA:
        raise Falha(f"schema {doc['schema']!r} != {SCHEMA!r}")
    if doc["lane"] != LANE or doc["kernel"] != KERNEL:
        raise Falha("lane/kernel divergentes de w1-73-pmic/7.3")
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
    if doc["soc"] != SOC:
        raise Falha(f"soc tem de ser {SOC} (unico dado conhecido)")

    pmic = doc["pmic"]
    _chaves(pmic, PMIC, "pmic")
    estado = pmic["estado"]
    if estado not in ("NAO_EXTRAIDO", "EXTRAIDO"):
        raise Falha(f"pmic.estado {estado!r} invalido")
    campos = ["chip", "barramento", "endereco", "rails"]
    if estado == "NAO_EXTRAIDO":
        for c in campos:
            if pmic[c] is not None:
                raise Falha(f"NAO_EXTRAIDO mas pmic.{c}={pmic[c]!r} (null honesto)")
        if doc["proveniencia"] is not None:
            raise Falha("NAO_EXTRAIDO nao tem proveniencia (sem dado, sem fonte)")
        return
    # EXTRAIDO: tudo presente ou FAIL (parcial nao e estado nesta lane).
    for c in campos:
        if pmic[c] is None:
            raise Falha(f"EXTRAIDO mas pmic.{c} e null (parcial = FAIL)")
    chip = pmic["chip"]
    if not isinstance(chip, str) or not CHIP_RE.match(chip):
        raise Falha(f"chip {chip!r} fora da forma mtNNNN[a-z]? (forma, nao dado)")
    barramento = pmic["barramento"]
    if barramento not in BARRAMENTOS:
        raise Falha(f"barramento {barramento!r} fora de {BARRAMENTOS}")
    # SPMI: slave id 0..15. I2C: endereco 7-bit utilizavel 0x08..0x77.
    lo, hi = (0, 15) if barramento == "spmi" else (0x08, 0x77)
    _int(pmic["endereco"], "endereco", lo, hi)
    rails = pmic["rails"]
    if not isinstance(rails, list) or not 1 <= len(rails) <= MAX_RAILS:
        raise Falha(f"rails tem de ser lista de 1..{MAX_RAILS}")
    nomes = [_rail(r, i) for i, r in enumerate(rails)]
    if len(set(nomes)) != len(nomes):
        raise Falha("rail duplicado (nomes tem de ser unicos)")
    if nomes != sorted(nomes):
        raise Falha("rails desordenados (ordem canonica por nome)")

    prov = doc["proveniencia"]
    _chaves(prov, PROV, "proveniencia")
    fonte = prov["fonte"]
    if fonte not in FONTES:
        raise Falha(f"fonte {fonte!r} desconhecida")
    if not FONTES[fonte]:
        if fonte == "binding":
            raise Falha("binding e schema, nunca fonte de rail/tensao")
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
        print("uso: check_pmic.py <arquivo.json> [...]", file=sys.stderr)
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
