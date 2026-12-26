#!/usr/bin/env python3
"""Checker fail-closed UFS wave-3 (w3-73-ufs3) — rodin/MT6899, 7.3.

Julga offline a coerencia de uma cadeia de evidencia somente-leitura
do UFS. NAO-FLASHABLE: nao abre dispositivo, nao le particao/LUN, nao
faz query, nao executa nada do manifesto. Sem escrita em UFS em
nenhuma hipotese. Campo desconhecido, tipo errado, op fora da
allowlist ou contradicao entre ops = FAIL.
Uso: checker.py MANIFESTO.json (exit 0=PASS, 1=FAIL, 2=ilegivel).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_ATTRIBUTES, ALLOWED_DESCRIPTORS, ALLOWED_DRIVERS,
    ALLOWED_MODES, ALLOWED_OPS, ALLOWED_PARTITIONS, ALLOWED_SOURCES,
    ALLOWED_SYSFS, ATTRIBUTE_RANGES, CAPACITY_MAX_BYTES,
    CAPACITY_MIN_BYTES, DRIVER_STATES, FORBIDDEN_KEYS, FORBIDDEN_OPS,
    LIFETIME_AB_MAX_DIFF, LIFETIME_MAX, LINK_GEARS, LINK_LANES,
    LINK_RATES, MAX_OPERATIONS, OP_KEYS, PRE_EOL_MAX, READING_OPS,
    SACRED_PARTITIONS, SCHEMA, SECTOR_SIZES, SLOT_BASES,
    STAT_ONLY_NODES, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
SHELL_META = set(";&|$`\\'\"<> \n\r\t*?[]{}()!#~")
BY_NAME = "/dev/block/by-name/"
GEOMETRY_KEYS = ("sector_size", "block_count", "capacity_bytes")
HEALTH_KEYS = ("pre_eol_info", "life_time_est_a", "life_time_est_b")
LINK_KEYS = ("gear", "lanes", "rate")
HASH_KEYS = ("hash_algo", "read_count", "hashes")


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (conteudo/chave)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _parse_target(target, op, where, errs):
    """Retorna (nome, base, slot, sagrada) ou None se invalido."""
    if not isinstance(target, str) or not target:
        errs.append(f"{where}.target: ausente ou nao-string")
        return None
    if any(c in SHELL_META for c in target) or ".." in target:
        errs.append(f"{where}.target: metacaractere/traversal: {target!r}")
        return None
    if target in STAT_ONLY_NODES:
        if op != "stat":
            errs.append(f"{where}: op {op!r} proibida em LUN cru/no de "
                        f"controle {target} (so stat; query/RPMB nunca)")
        return (target, target, None, True)
    if target in ALLOWED_SYSFS:
        if op not in ("stat", "read_metadata", "list_devices"):
            errs.append(f"{where}: op {op!r} proibida em sysfs {target}")
        return (target, target, None, False)
    name = target[len(BY_NAME):] if target.startswith(BY_NAME) else target
    if "/" in name or name not in ALLOWED_PARTITIONS:
        errs.append(f"{where}.target: fora da allowlist: {target!r}")
        return None
    base, slot = name, None
    if len(name) > 2 and name[-2] == "_" and name[-1] in "ab" \
            and name[:-2] in SLOT_BASES:
        base, slot = name[:-2], name[-1]
    return (name, base, slot, base in SACRED_PARTITIONS)


def _trio(raw, keys, where, label, errs):
    """True se trio completo; erro se parcial. Ausente = False."""
    present = [k for k in keys if k in raw]
    if not present:
        return False
    if len(present) != len(keys):
        errs.append(f"{where}: {label} exige {'+'.join(keys)} juntos")
        return False
    return True


def _check_link(raw, where, errs):
    if not _trio(raw, LINK_KEYS, where, "link", errs):
        return None
    if not _is_int(raw["gear"]) or raw["gear"] not in LINK_GEARS:
        errs.append(f"{where}.gear: fora de HS-G1..G5: {raw['gear']!r}")
    if not _is_int(raw["lanes"]) or raw["lanes"] not in LINK_LANES:
        errs.append(f"{where}.lanes: deve ser 1 ou 2: {raw['lanes']!r}")
    if raw["rate"] not in LINK_RATES:
        errs.append(f"{where}.rate: deve ser A ou B: {raw['rate']!r}")
    return (raw["gear"], raw["lanes"], raw["rate"])


def _check_geometry(raw, where, errs):
    if not _trio(raw, GEOMETRY_KEYS, where, "geometria", errs):
        return None
    ss, bc, cap = (raw[k] for k in GEOMETRY_KEYS)
    if not _is_int(ss) or ss not in SECTOR_SIZES:
        errs.append(f"{where}.sector_size: 512 ou 4096: {ss!r}")
    if not _is_int(bc) or bc <= 0:
        errs.append(f"{where}.block_count: inteiro >0 obrigatorio")
    if not _is_int(cap) or cap <= 0:
        errs.append(f"{where}.capacity_bytes: inteiro >0 obrigatorio")
    elif _is_int(ss) and _is_int(bc) and ss * bc != cap:
        errs.append(f"{where}: capacity_bytes != sector_size*block_count")
    elif not CAPACITY_MIN_BYTES <= cap <= CAPACITY_MAX_BYTES:
        errs.append(f"{where}.capacity_bytes: fora da faixa plausivel "
                    f"de dispositivo UFS: {cap}")
    return (ss, bc, cap)


def _check_health(raw, where, errs):
    if not _trio(raw, HEALTH_KEYS, where, "health", errs):
        return None
    pre, a, b = (raw[k] for k in HEALTH_KEYS)
    if not _is_int(pre) or not 0 <= pre <= PRE_EOL_MAX:
        errs.append(f"{where}.pre_eol_info: 0..{PRE_EOL_MAX}: {pre!r}")
    for k, v in (("life_time_est_a", a), ("life_time_est_b", b)):
        if not _is_int(v) or not 0 <= v <= LIFETIME_MAX:
            errs.append(f"{where}.{k}: 0..{LIFETIME_MAX}: {v!r}")
    if _is_int(a) and _is_int(b) and abs(a - b) > LIFETIME_AB_MAX_DIFF:
        errs.append(f"{where}: life_time_est_a/b divergem "
                    f"({a} vs {b}): evidencia incoerente")
    return (pre, a, b)


def _bind(raw, allowed, where, errs):
    """Campo fora do seu papel = FAIL (health em op de hash etc.)."""
    stray = (set(raw) & OP_KEYS) - allowed - {"seq", "op", "mode"}
    if stray:
        errs.append(f"{where}: campos fora do papel da op: {sorted(stray)}")


def _check_op(raw, idx, errs):
    """Valida uma op; retorna fato normalizado p/ coerencia cruzada."""
    where = f"operations[{idx}]"
    fact = {"idx": idx}
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return fact
    extra = set(raw) - OP_KEYS
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    if not _is_int(raw.get("seq")):
        errs.append(f"{where}.seq: inteiro obrigatorio")
    fact["seq"] = raw.get("seq")
    op = raw.get("op")
    fact["op"] = op
    if op in FORBIDDEN_OPS:
        errs.append(f"{where}.op: operacao proibida {op!r} (sem escrita)")
        return fact
    if op not in ALLOWED_OPS:
        errs.append(f"{where}.op: fora da allowlist {op!r}")
        return fact
    if raw.get("mode") not in ALLOWED_MODES:
        errs.append(f"{where}.mode: deve ser ro/readonly, "
                    f"veio {raw.get('mode')!r}")

    if op == "probe_driver":
        _bind(raw, {"driver", "state"}, where, errs)
        if raw.get("driver") not in ALLOWED_DRIVERS:
            errs.append(f"{where}.driver: fora da allowlist "
                        f"{raw.get('driver')!r}")
        if raw.get("state") not in DRIVER_STATES:
            errs.append(f"{where}.state: {raw.get('state')!r} nao prova "
                        "presenca/ausencia (fail-closed)")
        fact.update(driver=raw.get("driver"), state=raw.get("state"))
        return fact

    if op == "list_devices":
        _bind(raw, {"target"}, where, errs)
        if "target" in raw:
            parsed = _parse_target(raw["target"], op, where, errs)
            if parsed and parsed[0] not in ALLOWED_SYSFS:
                errs.append(f"{where}: list_devices so em sysfs do host")
        return fact

    if op == "read_descriptor":
        desc = raw.get("descriptor")
        if desc not in ALLOWED_DESCRIPTORS:
            errs.append(f"{where}.descriptor: fora da allowlist {desc!r} "
                        "(configuration = escrita)")
            return fact
        fact["descriptor"] = desc
        if desc == "geometry":
            _bind(raw, {"descriptor", *GEOMETRY_KEYS}, where, errs)
            if not any(k in raw for k in GEOMETRY_KEYS):
                errs.append(f"{where}: descriptor geometry sem geometria")
            fact["geometry"] = _check_geometry(raw, where, errs)
        elif desc == "health":
            _bind(raw, {"descriptor", *HEALTH_KEYS}, where, errs)
            if not any(k in raw for k in HEALTH_KEYS):
                errs.append(f"{where}: descriptor health sem health")
            fact["health"] = _check_health(raw, where, errs)
        elif desc == "interconnect":
            _bind(raw, {"descriptor", *LINK_KEYS}, where, errs)
            if not any(k in raw for k in LINK_KEYS):
                errs.append(f"{where}: interconnect sem gear/lanes/rate")
            fact["link"] = _check_link(raw, where, errs)
        elif desc == "power":
            _bind(raw, {"descriptor", *LINK_KEYS}, where, errs)
            fact["link"] = _check_link(raw, where, errs)
        else:  # device/unit/string: so a declaracao, sem numeros soltos
            _bind(raw, {"descriptor"}, where, errs)
        return fact

    if op == "read_attribute":
        _bind(raw, {"attribute", "value"}, where, errs)
        attr = raw.get("attribute")
        if attr not in ALLOWED_ATTRIBUTES:
            errs.append(f"{where}.attribute: fora da allowlist {attr!r}")
            return fact
        fact["attribute"] = attr
        if "value" not in raw or not _is_int(raw["value"]):
            errs.append(f"{where}.value: inteiro obrigatorio (leitura "
                        "declarada sem valor nao prova nada)")
        else:
            lo, hi = ATTRIBUTE_RANGES[attr]
            if not lo <= raw["value"] <= hi:
                errs.append(f"{where}.value: {attr}={raw['value']} fora "
                            f"de {lo}..{hi}")
            fact["value"] = raw["value"]
        return fact

    # stat / read_metadata / hash_readonly: alvo obrigatorio.
    _bind(raw, {"target", *HASH_KEYS} if op == "hash_readonly"
          else {"target"}, where, errs)
    parsed = _parse_target(raw.get("target"), op, where, errs)
    if parsed:
        fact.update(target=parsed[0], base=parsed[1], slot=parsed[2],
                    sacred=parsed[3])
    if op == "hash_readonly":
        if parsed and parsed[0] in STAT_ONLY_NODES | ALLOWED_SYSFS:
            errs.append(f"{where}: hash proibido em LUN cru/sysfs")
        if raw.get("hash_algo") != "sha256":
            errs.append(f"{where}.hash_algo: deve ser sha256")
        hashes = raw.get("hashes")
        if (not isinstance(hashes, list) or len(hashes) < 2
                or not all(isinstance(h, str) and SHA256_RE.match(h)
                           for h in hashes)):
            errs.append(f"{where}.hashes: exige >=2 sha256 (leitura dupla)")
        elif len(set(hashes)) != 1:
            errs.append(f"{where}.hashes: leituras divergentes (instavel?)")
        else:
            fact["hash"] = hashes[0]
        rc = raw.get("read_count")
        if not _is_int(rc) or rc < 2:
            errs.append(f"{where}.read_count: exige inteiro >=2")
        elif isinstance(hashes, list) and rc != len(hashes):
            errs.append(f"{where}.read_count != len(hashes)")
    return fact


def _cross_check(facts, active_slot, errs):
    """Coerencia da cadeia inteira (o coracao da wave-3)."""
    seqs = [f.get("seq") for f in facts]
    if all(_is_int(s) for s in seqs) and seqs != list(range(1, len(seqs) + 1)):
        errs.append(f"operations.seq: deve ser 1..N contiguo e crescente, "
                    f"veio {seqs}")

    # Duplicata de stat/hash/probe = replay. Descritor/atributo pode
    # repetir (releitura), mas os valores tem que concordar (abaixo).
    seen = set()
    for f in facts:
        if f.get("op") in ("read_descriptor", "read_attribute"):
            continue
        key = (f.get("op"), f.get("target"), f.get("driver"))
        if key in seen:
            errs.append(f"operations[{f['idx']}]: op duplicada {key} "
                        "(replay/redundancia nao e evidencia nova)")
        seen.add(key)

    # Probe: leitura de dispositivo exige probe present ANTES dela;
    # probe absent so convive com stat/list (nada foi lido).
    probed_present = False
    for f in facts:
        if f.get("op") == "probe_driver" and f.get("state") == "present":
            probed_present = True
        elif f.get("op") in READING_OPS and not probed_present:
            errs.append(f"operations[{f['idx']}]: {f['op']} sem "
                        "probe_driver present anterior na cadeia")

    # Stat antes de hash do mesmo alvo (tamanho/presenca provados
    # antes de confiar no hash).
    stated = set()
    for f in facts:
        if f.get("op") in ("stat", "read_metadata") and f.get("target"):
            stated.add(f["target"])
        elif f.get("op") == "hash_readonly" \
                and f.get("target") not in stated:
            errs.append(f"operations[{f['idx']}]: hash_readonly sem "
                        f"stat/read_metadata previo de {f.get('target')!r}")

    # Slot: hash sagrado so do slot ativo, nunca dos dois slots.
    sacred_hash_slots = {f["slot"] for f in facts
                         if f.get("op") == "hash_readonly"
                         and f.get("sacred") and f.get("slot")}
    if len(sacred_hash_slots) > 1:
        errs.append("hash sagrado dos dois slots na mesma cadeia: "
                    "cadeia de boot ambigua")
    if active_slot in ("a", "b") and sacred_hash_slots - {active_slot}:
        errs.append(f"hash sagrado fora do slot ativo {active_slot!r}: "
                    f"{sorted(sacred_hash_slots)}")

    # Numeros repetidos tem que concordar: geometria/health/link que
    # mudam no meio da cadeia = dispositivo trocado ou evidencia falsa.
    for field in ("geometry", "health", "link"):
        values = {f[field] for f in facts if f.get(field)}
        if len(values) > 1:
            errs.append(f"{field} divergente entre ops: {sorted(map(str, values))}")
    attr_values = {}
    for f in facts:
        if f.get("attribute") and "value" in f:
            if attr_values.setdefault(f["attribute"], f["value"]) != f["value"]:
                errs.append(f"atributo {f['attribute']} com valores "
                            "divergentes na cadeia")


def check(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan_forbidden(manifest, "$", errs)
    extra = set(manifest) - TOP_KEYS
    if extra:
        errs.append(f"chaves desconhecidas no topo: {sorted(extra)}")
    missing = TOP_KEYS - set(manifest)
    if missing:
        errs.append(f"chaves obrigatorias ausentes: {sorted(missing)}")
    if manifest.get("schema") != SCHEMA:
        errs.append(f"schema: deve ser {SCHEMA!r}")
    if manifest.get("kernel") != "7.3":
        errs.append("kernel: esta lane e so 7.3")
    if manifest.get("device") != "rodin":
        errs.append("device: deve ser rodin")
    if manifest.get("soc") != "mt6899":
        errs.append("soc: deve ser mt6899")
    for flag in ("flashable", "authorizes_flash", "authorizes_write"):
        if manifest.get(flag) is not False:  # 0/""/None nao contam
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    synthetic = manifest.get("synthetic")
    if not isinstance(synthetic, bool):
        errs.append("synthetic: deve ser bool explicito")
    source = manifest.get("source")
    if source not in ALLOWED_SOURCES:
        errs.append(f"source: fora da allowlist {source!r}")
    elif isinstance(synthetic, bool) and \
            (source == "synthetic_fixture") != synthetic:
        errs.append("source/synthetic incoerentes: sintetico nao se "
                    "passa por coleta, coleta nao se diz sintetica")
    if manifest.get("active_slot") not in ("a", "b"):
        errs.append("active_slot: deve ser 'a' ou 'b' declarado")
    ops = manifest.get("operations")
    if not isinstance(ops, list) or not ops:
        errs.append("operations: lista nao-vazia obrigatoria")
    elif len(ops) > MAX_OPERATIONS:
        errs.append(f"operations: maximo {MAX_OPERATIONS} ops por cadeia")
    else:
        facts = [_check_op(raw, i, errs) for i, raw in enumerate(ops)]
        _cross_check(facts, manifest.get("active_slot"), errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: checker.py MANIFESTO.json")
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        print(f"FAIL entrada ilegivel (fail-closed): {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS cadeia UFS somente-leitura coerente "
          "(NAO-FLASHABLE, sem escrita)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
