#!/usr/bin/env python3
"""Checker fail-closed de comparativo do modem (w4-73-modem4).

Julga um manifesto JSON de *comparativo* baseline x candidate de
resumos sinteticos de janela do modem no rodin (MT6899, Linux 7.3):
comparabilidade, coerencia interna de cada resumo, deltas contra
tolerancias apertadas, veredito declarado conferido contra a
regressao calculada e retencao so de metadado redigido.
NAO-FLASHABLE: nao abre canal, nao reseta o MD, nao le particao,
nao executa nada do manifesto. Duvida, campo desconhecido, tipo
errado, resumo incoerente ou veredito que nao bate = FAIL.
Uso: modem4_checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel/ausente).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modem4_matrix import (  # noqa: E402
    ALLOWED_EXPORT_FORMATS, ALLOWED_INCLUDE, ALLOWED_ON_PASS,
    ALLOWED_ON_REGRESSION, ALLOWED_REDACTION, ALLOWED_STORE,
    COMPARISON_KEYS, DECLARED_OUTCOMES, FINAL_STATES, FORBIDDEN_ACTIONS,
    FORBIDDEN_INCLUDE, FORBIDDEN_KEYS, MAX_EXCEPTION_COUNT,
    MAX_EXCEPTION_DELTA_CEIL, MAX_READY_RATIO_DROP_CEIL_PERMILLE,
    MAX_RETAIN_DAYS, MAX_SAMPLE_COUNT, MIN_RETAIN_DAYS,
    MIN_SAMPLE_COUNT, MIN_SAMPLES_EACH_CEIL, MIN_SAMPLES_EACH_FLOOR,
    REQUIRED_INCLUDE, RETENTION_KEYS, ROLES, SCHEMA, SNAPSHOT_KEYS,
    STATE_RANK, TOLERANCE_KEYS, TOP_KEYS, VERDICT_KEYS,
)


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


def _is_int(v):
    return type(v) is int  # bool nao e int aqui


def _check_comparison(comp, errs):
    """Retorna min_samples_each valido ou None."""
    if not _exact_keys(comp, COMPARISON_KEYS, "comparison", errs):
        return None
    if comp.get("mode") != "baseline_vs_candidate":
        errs.append("comparison.mode: deve ser baseline_vs_candidate")
    for flag in ("same_device_profile", "same_window_params"):
        if comp.get(flag) is not True:
            errs.append(f"comparison.{flag}: deve ser true exato "
                        "(janelas incomparaveis nao geram veredito)")
    floor = comp.get("min_samples_each")
    if not _is_int(floor) or not (MIN_SAMPLES_EACH_FLOOR <= floor
                                  <= MIN_SAMPLES_EACH_CEIL):
        errs.append(f"comparison.min_samples_each: int "
                    f"{MIN_SAMPLES_EACH_FLOOR}..{MIN_SAMPLES_EACH_CEIL}, "
                    f"veio {floor!r}")
        return None
    return floor


def _check_snapshots(snaps, floor, errs):
    """Retorna (baseline, candidate) utilizaveis ou None."""
    if not isinstance(snaps, list) or len(snaps) != 2:
        errs.append("snapshots: exatamente 2 resumos "
                    "(baseline, candidate)")
        return None
    ok = True
    for i, raw in enumerate(snaps):
        where = f"snapshots[{i}]"
        if not _exact_keys(raw, SNAPSHOT_KEYS, where, errs):
            ok = False
            continue
        if raw.get("role") != ROLES[i]:
            errs.append(f"{where}.role: deve ser {ROLES[i]!r} nesta "
                        f"posicao, veio {raw.get('role')!r}")
            ok = False
        if raw.get("final_state") not in FINAL_STATES:
            errs.append(f"{where}.final_state: fora da allowlist "
                        f"{raw.get('final_state')!r}")
            ok = False
        counts = {}
        for name in ("sample_count", "exception_count",
                     "ready_samples", "halted_samples"):
            v = raw.get(name)
            if not _is_int(v) or v < 0:
                errs.append(f"{where}.{name}: int >=0 exato, veio {v!r}")
                ok = False
            else:
                counts[name] = v
        if len(counts) != 4:
            continue
        total = counts["sample_count"]
        if not MIN_SAMPLE_COUNT <= total <= MAX_SAMPLE_COUNT:
            errs.append(f"{where}.sample_count: {total} fora de "
                        f"{MIN_SAMPLE_COUNT}..{MAX_SAMPLE_COUNT}")
            ok = False
        if floor is not None and total < floor:
            errs.append(f"{where}.sample_count: {total} < "
                        f"min_samples_each {floor}")
            ok = False
        if counts["exception_count"] > MAX_EXCEPTION_COUNT:
            errs.append(f"{where}.exception_count: acima do teto")
            ok = False
        for name in ("exception_count", "ready_samples", "halted_samples"):
            if counts[name] > total:
                errs.append(f"{where}.{name}: {counts[name]} > "
                            f"sample_count {total} (resumo incoerente)")
                ok = False
        if counts["ready_samples"] + counts["halted_samples"] > total:
            errs.append(f"{where}: ready+halted > sample_count")
            ok = False
        # Estado final tem que deixar rastro nas contagens.
        final = raw.get("final_state")
        if final == "ready" and counts["ready_samples"] == 0:
            errs.append(f"{where}: final ready sem ready_samples")
            ok = False
        if final == "halted" and counts["halted_samples"] == 0:
            errs.append(f"{where}: final halted sem halted_samples")
            ok = False
        if final == "exception" and counts["exception_count"] == 0:
            errs.append(f"{where}: final exception sem exception_count")
            ok = False
    if not ok:
        return None
    base, cand = snaps
    # Mesmos parametros de janela (w3) => mesmo numero de amostras;
    # senao os deltas comparam janelas diferentes.
    if base["sample_count"] != cand["sample_count"]:
        errs.append("snapshots: sample_count divergente com "
                    "same_window_params (incomparavel)")
        return None
    return base, cand


def _check_tolerances(tol, errs):
    if not _exact_keys(tol, TOLERANCE_KEYS, "tolerances", errs):
        return None
    ok = True
    delta = tol.get("max_exception_delta")
    if not _is_int(delta) or not 0 <= delta <= MAX_EXCEPTION_DELTA_CEIL:
        errs.append(f"tolerances.max_exception_delta: int "
                    f"0..{MAX_EXCEPTION_DELTA_CEIL}, veio {delta!r}")
        ok = False
    drop = tol.get("max_ready_ratio_drop_permille")
    if not _is_int(drop) or not (0 <= drop
                                 <= MAX_READY_RATIO_DROP_CEIL_PERMILLE):
        errs.append(f"tolerances.max_ready_ratio_drop_permille: int "
                    f"0..{MAX_READY_RATIO_DROP_CEIL_PERMILLE}, "
                    f"veio {drop!r}")
        ok = False
    for flag in ("allow_final_state_regression", "allow_new_halted"):
        if tol.get(flag) is not False:
            errs.append(f"tolerances.{flag}: deve ser false exato "
                        "(regressao nao se autoriza na tolerancia)")
            ok = False
    return tol if ok else None


def _is_regression(base, cand, tol):
    if cand["exception_count"] - base["exception_count"] \
            > tol["max_exception_delta"]:
        return True
    base_ratio = base["ready_samples"] * 1000 // base["sample_count"]
    cand_ratio = cand["ready_samples"] * 1000 // cand["sample_count"]
    if base_ratio - cand_ratio > tol["max_ready_ratio_drop_permille"]:
        return True
    if STATE_RANK[cand["final_state"]] < STATE_RANK[base["final_state"]]:
        return True
    if base["halted_samples"] == 0 and cand["halted_samples"] > 0:
        return True
    return False


def _check_verdict(verdict, pair, tol, errs):
    if not _exact_keys(verdict, VERDICT_KEYS, "verdict", errs):
        return
    declared = verdict.get("declared_outcome")
    if declared not in DECLARED_OUTCOMES:
        errs.append(f"verdict.declared_outcome: fora da allowlist "
                    f"{declared!r}")
    elif pair is not None and tol is not None:
        computed = "regression" if _is_regression(*pair, tol) else "pass"
        if declared != computed:
            errs.append(f"verdict.declared_outcome: {declared!r} nao "
                        f"bate com o calculo {computed!r} "
                        "(veredito maquiado = FAIL)")
    for field, allowed in (("on_regression", ALLOWED_ON_REGRESSION),
                           ("on_pass", ALLOWED_ON_PASS)):
        v = verdict.get(field)
        if v in FORBIDDEN_ACTIONS:
            errs.append(f"verdict.{field}: acao proibida {v!r}")
        elif v not in allowed:
            errs.append(f"verdict.{field}: fora da allowlist {v!r} "
                        "(so reportar/escalar/arquivar metadado)")
    if verdict.get("auto_action") != "none":
        errs.append("verdict.auto_action: deve ser 'none' exato")
    resets = verdict.get("max_auto_resets")
    if type(resets) is not int or resets != 0:
        errs.append(f"verdict.max_auto_resets: 0 exato, veio {resets!r}")
    for flag in ("wake_lock", "power_vote"):
        if verdict.get(flag) is not False:
            errs.append(f"verdict.{flag}: deve ser false exato")


def _check_retention(ret, errs):
    if not _exact_keys(ret, RETENTION_KEYS, "retention", errs):
        return
    days = ret.get("retain_days")
    if not _is_int(days) or not MIN_RETAIN_DAYS <= days <= MAX_RETAIN_DAYS:
        errs.append(f"retention.retain_days: int "
                    f"{MIN_RETAIN_DAYS}..{MAX_RETAIN_DAYS}, veio {days!r}")
    if ret.get("store") not in ALLOWED_STORE:
        errs.append(f"retention.store: {ret.get('store')!r} proibido "
                    "(so metadata_only)")
    if ret.get("redaction_profile") not in ALLOWED_REDACTION:
        errs.append("retention.redaction_profile: deve ser strict")
    if ret.get("export_format") not in ALLOWED_EXPORT_FORMATS:
        errs.append(f"retention.export_format: "
                    f"{ret.get('export_format')!r} proibido")
    for flag in ("include_raw", "include_identity", "include_location"):
        if ret.get(flag) is not False:
            errs.append(f"retention.{flag}: deve ser false exato")
    include = ret.get("include")
    if not isinstance(include, list) or not include:
        errs.append("retention.include: lista nao-vazia obrigatoria")
        return
    if len(set(map(str, include))) != len(include):
        errs.append("retention.include: itens duplicados")
    for item in include:
        if item in FORBIDDEN_INCLUDE:
            errs.append(f"retention.include: coleta proibida {item!r}")
        elif item not in ALLOWED_INCLUDE:
            errs.append(f"retention.include: fora da allowlist {item!r}")
    if REQUIRED_INCLUDE - set(include):
        errs.append(f"retention.include: obrigatorios ausentes "
                    f"{sorted(REQUIRED_INCLUDE - set(include))}")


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
                 "authorizes_reset", "authorizes_power"):
        if manifest.get(flag) is not False:
            errs.append(f"{flag}: deve ser false explicito (NAO-FLASHABLE)")
    if not isinstance(manifest.get("synthetic"), bool):
        errs.append("synthetic: deve ser bool explicito")
    floor = _check_comparison(manifest.get("comparison"), errs)
    pair = _check_snapshots(manifest.get("snapshots"), floor, errs)
    tol = _check_tolerances(manifest.get("tolerances"), errs)
    _check_verdict(manifest.get("verdict"), pair, tol, errs)
    _check_retention(manifest.get("retention"), errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("FAIL uso: modem4_checker.py MANIFESTO.json")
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
    print("PASS comparativo modem (NAO-FLASHABLE)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
