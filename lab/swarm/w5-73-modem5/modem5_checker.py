#!/usr/bin/env python3
"""Checker fail-closed da cadeia de custodia do modem (w5-73-modem5).

Julga um manifesto JSON de *bundle de evidencias sinteticas* do
modem no rodin (MT6899, Linux 7.3): hash-chain de resumos
recomputavel (troca/remocao/reordenacao quebra o digest), quorum
por papel amarrado ao head, frescura e revogacao. NAO-FLASHABLE,
HW=0: nao abre canal, nao le NVRAM/particao, nao reseta, nao vota
power, nao executa nada do manifesto. Duvida, chave desconhecida,
tipo errado, digest que nao recomputa ou head revogado = FAIL.
Uso: modem5_checker.py MANIFESTO.json (0=PASS, 1=FAIL, 2=ilegivel).
"""
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from modem5_matrix import (  # noqa: E402
    ALLOWED_DECISION, ALLOWED_EXPORT_FORMATS, ALLOWED_INCLUDE,
    ALLOWED_NVRAM_MODE, ALLOWED_ON_TAMPER, ALLOWED_PURPOSE,
    ALLOWED_REDACTION, ALLOWED_STORE, APPROVAL_KEYS, APPROVAL_ROLES,
    BUNDLE_KEYS, DISPOSITION_KEYS, ENTRY_KEYS, FORBIDDEN_ACTIONS,
    FORBIDDEN_INCLUDE, FORBIDDEN_KEYS, FORBIDDEN_KINDS, GENESIS_DIGEST,
    KIND_SOURCE_LANES, MAX_AGE_S, MAX_APPROVALS, MAX_CLOCK_SKEW_S,
    MAX_ENTRIES, MAX_EPOCH, MAX_REQUIRED_APPROVALS, MAX_RETAIN_DAYS,
    MAX_REVOKED_DIGESTS, MAX_VALID_FOR_S, MIN_ENTRIES,
    MIN_REQUIRED_APPROVALS, MIN_RETAIN_DAYS, MIN_VALID_FOR_S,
    QUORUM_KEYS, REQUIRED_INCLUDE, REQUIRED_ROLES, RETENTION_KEYS,
    REVOCATION_KEYS, SCHEMA, SUBSTANTIVE_KINDS, TOP_KEYS,
)

_DIGEST_RE = re.compile(r"^[0-9a-f]{64}$")
_BUNDLE_ID_RE = re.compile(r"^synthetic-[0-9a-f]{8}$")


def entry_digest(seq, kind, source_lane, prev_digest, payload_digest):
    """Digest canonico da entrada: amarra posicao, origem e elo."""
    canon = (f"w5-73-modem5|{seq}|{kind}|{source_lane}|"
             f"{prev_digest}|{payload_digest}")
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


def approval_digest(role, decision, bound_head_digest):
    """Digest canonico da aprovacao: amarra papel ao head aprovado."""
    canon = f"w5-73-modem5-approval|{role}|{decision}|{bound_head_digest}"
    return hashlib.sha256(canon.encode("utf-8")).hexdigest()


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


def _int_range(raw, key, lo, hi, where, errs):
    v = raw.get(key)
    if not _is_int(v) or not lo <= v <= hi:
        errs.append(f"{where}.{key}: int {lo}..{hi} exigido, veio {v!r}")
        return None
    return v


def _false_exact(raw, key, where, errs):
    if raw.get(key) is not False:
        errs.append(f"{where}.{key}: false exato exigido, veio {raw.get(key)!r}")


def _digest_ok(v, allow_genesis=False):
    if not isinstance(v, str) or not _DIGEST_RE.match(v):
        return False
    return allow_genesis or v != GENESIS_DIGEST


def _check_bundle(raw, errs):
    if not _exact_keys(raw, BUNDLE_KEYS, "bundle", errs):
        return None
    bid = raw["bundle_id"]
    if not isinstance(bid, str) or not _BUNDLE_ID_RE.match(bid):
        errs.append("bundle.bundle_id: synthetic-<8 hex> exigido "
                    "(id real/serial nao viaja)")
    if raw["purpose"] not in ALLOWED_PURPOSE:
        errs.append(f"bundle.purpose: fora da allowlist {raw['purpose']!r}")
    if raw["nvram_mode"] not in ALLOWED_NVRAM_MODE:
        errs.append("bundle.nvram_mode: so none/metadata_only "
                    "(NVRAM sagrada, conteudo nunca)")
    for k in ("sacred_write", "contains_raw", "contains_identity"):
        _false_exact(raw, k, "bundle", errs)
    epoch = _int_range(raw, "bundle_epoch", 0, MAX_EPOCH, "bundle", errs)
    age = _int_range(raw, "age_s", 0, MAX_AGE_S, "bundle", errs)
    valid = _int_range(raw, "valid_for_s", MIN_VALID_FOR_S,
                       MAX_VALID_FOR_S, "bundle", errs)
    _int_range(raw, "max_clock_skew_s", 0, MAX_CLOCK_SKEW_S, "bundle", errs)
    if age is not None and valid is not None and age >= valid:
        errs.append("bundle: expirado (age_s >= valid_for_s)")
    return epoch


def _check_entries(raw, errs):
    """Devolve (head_digest, payload_digests) ou (None, set())."""
    if not isinstance(raw, list) or not MIN_ENTRIES <= len(raw) <= MAX_ENTRIES:
        errs.append(f"entries: lista de {MIN_ENTRIES}..{MAX_ENTRIES} exigida")
        return None, set()
    prev, payloads, kinds = GENESIS_DIGEST, set(), []
    ok = True
    for i, e in enumerate(raw):
        where = f"entries[{i}]"
        if not _exact_keys(e, ENTRY_KEYS, where, errs):
            return None, set()
        kinds.append(e["kind"])
        if e["seq"] != i or not _is_int(e["seq"]):
            errs.append(f"{where}.seq: contiguo a partir de 0 exigido "
                        f"(gap/reordenacao), veio {e['seq']!r}")
            ok = False
        if e["kind"] in FORBIDDEN_KINDS or e["kind"] not in KIND_SOURCE_LANES:
            errs.append(f"{where}.kind: fora da allowlist {e['kind']!r}")
            ok = False
        elif e["source_lane"] not in KIND_SOURCE_LANES[e["kind"]]:
            errs.append(f"{where}.source_lane: {e['source_lane']!r} nao "
                        f"produz {e['kind']!r}")
            ok = False
        for k in ("payload_digest", "entry_digest"):
            if not _digest_ok(e[k]):
                errs.append(f"{where}.{k}: sha256 hex minusculo nao-zero exigido")
                ok = False
        if not _digest_ok(e["prev_digest"], allow_genesis=True):
            errs.append(f"{where}.prev_digest: sha256 hex exigido")
            ok = False
        elif e["prev_digest"] != prev:
            errs.append(f"{where}.prev_digest: elo quebrado "
                        "(entrada removida/trocada/reordenada)")
            ok = False
        if isinstance(e["payload_digest"], str):
            if e["payload_digest"] in payloads:
                errs.append(f"{where}.payload_digest: duplicado "
                            "(resumo reaproveitado)")
                ok = False
            payloads.add(e["payload_digest"])
        if ok or all(isinstance(e[k], str) for k in
                     ("kind", "source_lane", "prev_digest", "payload_digest")):
            try:
                want = entry_digest(e["seq"], e["kind"], e["source_lane"],
                                    e["prev_digest"], e["payload_digest"])
            except Exception:
                want = None
            if want is not None and e["entry_digest"] != want:
                errs.append(f"{where}.entry_digest: nao recomputa "
                            "(entrada adulterada)")
                ok = False
        prev = e["entry_digest"] if isinstance(e["entry_digest"], str) else prev
    if kinds[0] != "inventory_summary":
        errs.append("entries[0].kind: inventario abre a cadeia")
    if kinds[-1] != "report_summary" or kinds.count("report_summary") != 1:
        errs.append("entries: report_summary unico e no fim exigido")
    if kinds.count("inventory_summary") != 1:
        errs.append("entries: inventory_summary unico exigido")
    if not SUBSTANTIVE_KINDS & set(kinds):
        errs.append("entries: nenhuma entrada substantiva "
                    "(hash/janela/comparativo/excecao)")
    return (prev if ok else None), payloads


def _check_quorum(raw, head, errs):
    if not _exact_keys(raw, QUORUM_KEYS, "quorum", errs):
        return
    req = _int_range(raw, "required_approvals", MIN_REQUIRED_APPROVALS,
                     MAX_REQUIRED_APPROVALS, "quorum", errs)
    apps = raw["approvals"]
    if not isinstance(apps, list) or not 1 <= len(apps) <= MAX_APPROVALS:
        errs.append(f"quorum.approvals: lista de 1..{MAX_APPROVALS} exigida")
        return
    if req is not None and len(apps) < req:
        errs.append("quorum: aprovacoes abaixo do exigido")
    roles, digests = set(), set()
    for i, a in enumerate(apps):
        where = f"quorum.approvals[{i}]"
        if not _exact_keys(a, APPROVAL_KEYS, where, errs):
            continue
        if a["role"] not in APPROVAL_ROLES:
            errs.append(f"{where}.role: fora da allowlist {a['role']!r}")
        if a["role"] in roles:
            errs.append(f"{where}.role: papel duplicado nao conta duas vezes")
        roles.add(a["role"])
        if a["decision"] not in ALLOWED_DECISION:
            errs.append(f"{where}.decision: so approve (rejeicao = sem quorum)")
        if not _digest_ok(a["bound_head_digest"]):
            errs.append(f"{where}.bound_head_digest: sha256 hex exigido")
        elif head is not None and a["bound_head_digest"] != head:
            errs.append(f"{where}.bound_head_digest: aprovou outro head "
                        "(bundle trocado apos aprovacao)")
        if not _digest_ok(a["approval_digest"]):
            errs.append(f"{where}.approval_digest: sha256 hex exigido")
        elif a["approval_digest"] in digests:
            errs.append(f"{where}.approval_digest: duplicado")
        elif all(isinstance(a[k], str) for k in
                 ("role", "decision", "bound_head_digest")):
            if a["approval_digest"] != approval_digest(
                    a["role"], a["decision"], a["bound_head_digest"]):
                errs.append(f"{where}.approval_digest: nao recomputa")
        digests.add(a["approval_digest"])
    if not REQUIRED_ROLES <= roles:
        errs.append("quorum: modem_reviewer e nvram_guardian obrigatorios")


def _check_revocation(raw, bundle_epoch, head, payloads, errs):
    if not _exact_keys(raw, REVOCATION_KEYS, "revocation", errs):
        return
    if raw["checked"] is not True:
        errs.append("revocation.checked: true exato exigido")
    _false_exact(raw, "revoked", "revocation", errs)
    epoch = _int_range(raw, "revocation_epoch", 0, MAX_EPOCH,
                       "revocation", errs)
    if epoch is not None and bundle_epoch is not None and epoch != bundle_epoch:
        errs.append("revocation: epoca diverge do bundle "
                    "(consulta velha nao prova ausencia de revogacao)")
    rev = raw["revoked_digests"]
    if not isinstance(rev, list) or len(rev) > MAX_REVOKED_DIGESTS:
        errs.append(f"revocation.revoked_digests: lista ate "
                    f"{MAX_REVOKED_DIGESTS} exigida")
        return
    if len(set(map(str, rev))) != len(rev):
        errs.append("revocation.revoked_digests: duplicado")
    for d in rev:
        if not _digest_ok(d):
            errs.append("revocation.revoked_digests: sha256 hex exigido")
        elif d == head or d in payloads:
            errs.append("revocation: head/payload revogado no bundle")


def _check_disposition(raw, errs):
    if not _exact_keys(raw, DISPOSITION_KEYS, "disposition", errs):
        return
    if raw["on_tamper"] in FORBIDDEN_ACTIONS or \
            raw["on_tamper"] not in ALLOWED_ON_TAMPER:
        errs.append(f"disposition.on_tamper: fora da allowlist "
                    f"{raw['on_tamper']!r}")
    if raw["auto_action"] != "none":
        errs.append("disposition.auto_action: none exato exigido")
    if not _is_int(raw["max_auto_resets"]) or raw["max_auto_resets"] != 0:
        errs.append("disposition.max_auto_resets: 0 exato exigido")
    _false_exact(raw, "wake_lock", "disposition", errs)
    _false_exact(raw, "power_vote", "disposition", errs)


def _check_retention(raw, errs):
    if not _exact_keys(raw, RETENTION_KEYS, "retention", errs):
        return
    _int_range(raw, "retain_days", MIN_RETAIN_DAYS, MAX_RETAIN_DAYS,
               "retention", errs)
    if raw["store"] not in ALLOWED_STORE:
        errs.append("retention.store: metadata_only exigido")
    if raw["redaction_profile"] not in ALLOWED_REDACTION:
        errs.append("retention.redaction_profile: strict exigido")
    if raw["export_format"] not in ALLOWED_EXPORT_FORMATS:
        errs.append("retention.export_format: json/text exigido")
    inc = raw["include"]
    if not isinstance(inc, list) or not inc or len(set(map(str, inc))) != len(inc):
        errs.append("retention.include: lista nao-vazia sem duplicado exigida")
    else:
        bad = [x for x in inc if x in FORBIDDEN_INCLUDE
               or x not in ALLOWED_INCLUDE]
        if bad:
            errs.append(f"retention.include: fora da allowlist {bad!r}")
        if not REQUIRED_INCLUDE <= set(inc):
            errs.append("retention.include: chain+quorum obrigatorios")
    for k in ("include_raw", "include_identity", "include_location"):
        _false_exact(raw, k, "retention", errs)


def check(manifest):
    """Lista de erros; vazia = PASS. Qualquer duvida = erro."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto: objeto JSON exigido"]
    _scan_forbidden(manifest, "$", errs)
    if not _exact_keys(manifest, TOP_KEYS, "$", errs):
        return errs
    if manifest["schema"] != SCHEMA:
        errs.append(f"schema: {SCHEMA} exigido")
    if manifest["kernel"] != "7.3":
        errs.append("kernel: 7.3 exigido")
    if manifest["device"] != "rodin" or manifest["soc"] != "mt6899":
        errs.append("device/soc: rodin/mt6899 exigidos")
    for k in ("flashable", "authorizes_flash", "authorizes_write",
              "authorizes_reset", "authorizes_power"):
        _false_exact(manifest, k, "$", errs)
    if manifest["synthetic"] is not True:
        errs.append("synthetic: true exato exigido (HW=0)")
    epoch = _check_bundle(manifest["bundle"], errs)
    head, payloads = _check_entries(manifest["entries"], errs)
    _check_quorum(manifest["quorum"], head, errs)
    _check_revocation(manifest["revocation"], epoch, head, payloads, errs)
    _check_disposition(manifest["disposition"], errs)
    _check_retention(manifest["retention"], errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: modem5_checker.py MANIFESTO.json", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except Exception as exc:  # ilegivel/ausente tambem e fail-closed
        print(f"FAIL ilegivel: {exc}")
        return 2
    errs = check(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS cadeia de custodia integra, quorum no head, sem autorizacao")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
