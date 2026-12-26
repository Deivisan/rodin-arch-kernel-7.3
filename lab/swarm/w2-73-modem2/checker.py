#!/usr/bin/env python3
"""Checker fail-closed de plano do modem (w2-73-modem2).

Julga um manifesto JSON de *plano* de inspecao somente-leitura do
modem no rodin (MT6899, Linux 7.3): ordem das fases, canais CCCI,
coerencia de firmware do MD e politica de excecao/reset.
NAO-FLASHABLE: nao abre canal, nao reseta o MD, nao le particao,
nao executa nada do manifesto. Duvida, campo desconhecido, tipo
errado, fase fora de ordem, skew de firmware ou auto-reset = FAIL.
Uso: checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel/ausente).
"""
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from matrix import (  # noqa: E402
    ALLOWED_ACTIONS, ALLOWED_COLLECT, ALLOWED_ON_EXCEPTION,
    CHANNEL_KEYS, CHANNEL_POLICY, FIRMWARE_COMPONENTS, FIRMWARE_KEYS,
    FORBIDDEN_ACTIONS, FORBIDDEN_COLLECT, FORBIDDEN_KEYS,
    MAX_CHANNELS, MAX_FIRMWARE, MAX_PHASES, PHASE_ACTIONS,
    PHASE_KEYS, PHASE_ORDER, POLICY_KEYS, REQUIRED_FIRMWARE, SCHEMA,
    SKEW_PAIR, TOP_KEYS,
)

SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
VERSION_RE = re.compile(r"^(\d+)\.(\d+)\.(\d+)$")


def _scan_forbidden(obj, path, errs):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                errs.append(f"{path}: chave nao-string {k!r}")
                continue
            if k.lower() in FORBIDDEN_KEYS:
                errs.append(f"{path}.{k}: chave proibida (conteudo/identidade)")
            _scan_forbidden(v, f"{path}.{k}", errs)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, f"{path}[{i}]", errs)


def _exact_keys(raw, keys, where, errs):
    if not isinstance(raw, dict):
        errs.append(f"{where}: nao e objeto")
        return False
    extra, missing = set(raw) - keys, keys - set(raw)
    if extra:
        errs.append(f"{where}: chaves desconhecidas {sorted(extra)}")
    if missing:
        errs.append(f"{where}: chaves ausentes {sorted(missing)}")
    return not extra and not missing


def _check_phases(phases, errs):
    if not isinstance(phases, list) or not phases:
        errs.append("phases: lista nao-vazia obrigatoria")
        return
    if len(phases) > MAX_PHASES:
        errs.append(f"phases: {len(phases)} > teto {MAX_PHASES}")
    seen, order = set(), []
    for i, raw in enumerate(phases):
        where = f"phases[{i}]"
        if not _exact_keys(raw, PHASE_KEYS, where, errs):
            continue
        phase, action = raw.get("phase"), raw.get("action")
        if action in FORBIDDEN_ACTIONS:
            errs.append(f"{where}.action: acao proibida {action!r}")
            continue
        if phase not in PHASE_ORDER:
            errs.append(f"{where}.phase: fora da allowlist {phase!r}")
            continue
        if action not in ALLOWED_ACTIONS:
            errs.append(f"{where}.action: fora da allowlist {action!r}")
            continue
        if action not in PHASE_ACTIONS[phase]:
            errs.append(f"{where}: acao {action!r} nao pertence a fase {phase!r}")
        if (phase, action) in seen:
            errs.append(f"{where}: passo duplicado {phase}/{action}")
        seen.add((phase, action))
        order.append(PHASE_ORDER.index(phase))
    if order != sorted(order):
        errs.append("phases: ordem violada (inventory<probe<hash<report)")
    present = {p for p, _ in seen}
    if present != set(PHASE_ORDER):
        errs.append(f"phases: fases ausentes {sorted(set(PHASE_ORDER) - present)}")


def _check_channels(channels, errs):
    if not isinstance(channels, list) or not channels:
        errs.append("channels: lista nao-vazia obrigatoria")
        return
    if len(channels) > MAX_CHANNELS:
        errs.append(f"channels: {len(channels)} > teto {MAX_CHANNELS}")
    seen = set()
    for i, raw in enumerate(channels):
        where = f"channels[{i}]"
        if not _exact_keys(raw, CHANNEL_KEYS, where, errs):
            continue
        name = raw.get("name")
        if name not in CHANNEL_POLICY:
            errs.append(f"{where}.name: canal fora da allowlist {name!r}")
            continue
        if name in seen:
            errs.append(f"{where}.name: canal duplicado {name!r}")
        seen.add(name)
        transports, directions, accesses = CHANNEL_POLICY[name]
        if raw.get("transport") not in transports:
            errs.append(f"{where}.transport: {raw.get('transport')!r} "
                        f"invalido p/ {name} (esperado {sorted(transports)})")
        if raw.get("direction") not in directions:
            errs.append(f"{where}.direction: {raw.get('direction')!r} "
                        f"proibida p/ {name} (trafego/AT nao)")
        if raw.get("access") not in accesses:
            errs.append(f"{where}.access: {raw.get('access')!r} "
                        f"proibido p/ {name} (so estado/metadado)")


def _check_firmware(firmware, errs):
    if not isinstance(firmware, list) or not firmware:
        errs.append("firmware: lista nao-vazia obrigatoria")
        return
    if len(firmware) > MAX_FIRMWARE:
        errs.append(f"firmware: {len(firmware)} > teto {MAX_FIRMWARE}")
    versions = {}
    for i, raw in enumerate(firmware):
        where = f"firmware[{i}]"
        if not _exact_keys(raw, FIRMWARE_KEYS, where, errs):
            continue
        comp = raw.get("component")
        if comp not in FIRMWARE_COMPONENTS:
            errs.append(f"{where}.component: fora da allowlist {comp!r} "
                        "(particao sagrada nao e firmware)")
            continue
        if comp in versions:
            errs.append(f"{where}.component: duplicado {comp!r}")
        m = VERSION_RE.match(raw["version"]) \
            if isinstance(raw.get("version"), str) else None
        if not m:
            errs.append(f"{where}.version: formato x.y.z obrigatorio, "
                        f"veio {raw.get('version')!r}")
        else:
            versions[comp] = (int(m.group(1)), int(m.group(2)))
        if not (isinstance(raw.get("sha256"), str)
                and SHA256_RE.match(raw["sha256"])):
            errs.append(f"{where}.sha256: sha256 hex de 64 obrigatorio")
    missing = REQUIRED_FIRMWARE - set(versions)
    # Componente presente mas com versao invalida ja gerou erro acima;
    # aqui so cobra ausencia de verdade no manifesto.
    declared = {r.get("component") for r in firmware if isinstance(r, dict)}
    if REQUIRED_FIRMWARE - declared:
        errs.append(f"firmware: par obrigatorio ausente "
                    f"{sorted(REQUIRED_FIRMWARE - declared)}")
    elif not missing:
        a, b = SKEW_PAIR
        if versions[a] != versions[b]:
            errs.append(f"firmware: skew {a}={versions[a]} vs "
                        f"{b}={versions[b]} (major.minor devem casar)")


def _check_policy(policy, errs):
    if not _exact_keys(policy, POLICY_KEYS, "exception_policy", errs):
        return
    if policy.get("on_exception") not in ALLOWED_ON_EXCEPTION:
        errs.append(f"exception_policy.on_exception: "
                    f"{policy.get('on_exception')!r} proibido "
                    "(so parar e reportar; auto-restart nao)")
    resets = policy.get("max_auto_resets")
    # int exato 0: False/0.0/"0" nao contam como zero declarado.
    if type(resets) is not int or resets != 0:
        errs.append(f"exception_policy.max_auto_resets: deve ser 0 "
                    f"exato, veio {resets!r}")
    collect = policy.get("collect")
    if not isinstance(collect, list) or not collect:
        errs.append("exception_policy.collect: lista nao-vazia obrigatoria")
        return
    if len(set(map(str, collect))) != len(collect):
        errs.append("exception_policy.collect: itens duplicados")
    for item in collect:
        if item in FORBIDDEN_COLLECT:
            errs.append(f"exception_policy.collect: coleta proibida {item!r}")
        elif item not in ALLOWED_COLLECT:
            errs.append(f"exception_policy.collect: fora da allowlist {item!r}")


def check(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed em tudo."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: nao e objeto JSON"]
    _scan_forbidden(manifest, "$", errs)
    extra, missing = set(manifest) - TOP_KEYS, TOP_KEYS - set(manifest)
    if extra:
        errs.append(f"chaves desconhecidas no topo: {sorted(extra)}")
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
    for flag in ("flashable", "authorizes_flash", "authorizes_write",
                 "authorizes_reset"):
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    _check_phases(manifest.get("phases"), errs)
    _check_channels(manifest.get("channels"), errs)
    _check_firmware(manifest.get("firmware"), errs)
    _check_policy(manifest.get("exception_policy"), errs)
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
    print("PASS plano modem sequencia/canais/firmware (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
