"""Checker fail-closed do desenho NCI (segmentacao/pareamento/creditos).

Eixo novo vs w1 (descritor), w3 (sessao) e w7 (ABI /dev/nq-nci):
aqui trava-se o DESENHO do codec NCI antes de qualquer codigo --
layout de bits, PBF/reassembly, pareamento CMD->RSP vs NTF e
creditos de dados. nxp_i2c so referencia 6.6; eSE fora.
"""
import re
from nfc12_model import (GID_MAX, HEADER_FIELDS, KERNEL, LANE, MT,
                         NFCEE_ALLOWED, OID_MAX, REFERENCE,
                         REGISTRY_KINDS, REQUIRED_REGISTRY)

NAME_RE = re.compile(r"^nfc12_[a-z0-9_]+$")

def _int(v): return isinstance(v, int) and not isinstance(v, bool)
def _bool(v): return isinstance(v, bool)

def _keys(obj, expected, where, err):
    if not isinstance(obj, dict):
        err.append(f"{where}: nao-objeto"); return False
    if set(obj) != expected:
        err.append(f"{where}: chaves {sorted(set(obj) ^ expected)}")
        return False
    return True

def _flag(obj, key, want, where, err):
    if not _bool(obj.get(key)) or obj.get(key) is not want:
        err.append(f"{where}.{key} != {want} estrito")

def _range(obj, key, lo, hi, where, err):
    v = obj.get(key)
    if not _int(v) or not lo <= v <= hi:
        err.append(f"{where}.{key} fora de [{lo},{hi}] inteiro")
        return None
    return v

def validate(doc):
    err = []
    if not isinstance(doc, dict) or not doc:
        return ["documento vazio/nao-objeto"]
    top = {"lane", "kernel", "flashable", "authorizes", "hw_evidence",
           "reference", "ese_present", "nfcee", "header",
           "segmentation", "pairing", "credits", "registry"}
    if not _keys(doc, top, "doc", err):
        return err
    if doc["lane"] != LANE: err.append("lane != w12-73-nfc12")
    if doc["kernel"] != KERNEL: err.append("kernel != 7.3")
    _flag(doc, "flashable", False, "doc", err)
    _flag(doc, "authorizes", False, "doc", err)
    if not _int(doc["hw_evidence"]) or doc["hw_evidence"] != 0:
        err.append("hw_evidence != 0 inteiro (HW=0)")
    _flag(doc, "ese_present", False, "doc", err)

    # Referencia 6.6: nxp_i2c NUNCA vira afirmacao de driver 7.3.
    ref = doc["reference"]
    if _keys(ref, set(REFERENCE), "reference", err) and (
            ref != REFERENCE or not _bool(ref.get("reference_only"))):
        err.append("reference != nxp_i2c/6.6//dev/nq-nci reference_only")

    nfcee = doc["nfcee"]
    if (not isinstance(nfcee, list) or not nfcee
            or any(not isinstance(x, str) for x in nfcee)
            or len(set(nfcee)) != len(nfcee)
            or not set(nfcee) <= NFCEE_ALLOWED or "host" not in nfcee):
        err.append("nfcee: host obrigatorio, subset {host,uicc}, sem dup/ese")

    # Cabecalho: layout de bits canonico exato, sem sobreposicao.
    hdr = doc["header"]
    if _keys(hdr, {"bytes", "fields"}, "header", err):
        if not _int(hdr["bytes"]) or hdr["bytes"] != 3:
            err.append("header.bytes != 3")
        fields = hdr["fields"]
        if not isinstance(fields, list) or len(fields) != len(HEADER_FIELDS):
            err.append("header.fields: conjunto canonico exigido")
        else:
            seen, occupied = set(), set()
            for f in fields:
                if not _keys(f, {"name", "byte", "shift", "width"},
                             "header.field", err):
                    continue
                spec = HEADER_FIELDS.get(f["name"]) \
                    if isinstance(f["name"], str) else None
                if spec is None or f["name"] in seen:
                    err.append(f"header.field desconhecido/dup {f['name']!r}")
                    continue
                seen.add(f["name"])
                if not all(_int(f[k]) for k in ("byte", "shift", "width")) \
                        or (f["byte"], f["shift"], f["width"]) != spec:
                    err.append(f"header.{f['name']} != layout canonico {spec}")
                    continue
                bits = {(f["byte"], f["shift"] + i) for i in range(f["width"])}
                if bits & occupied: err.append("header: campos sobrepostos")
                occupied |= bits
            if seen != set(HEADER_FIELDS):
                err.append("header.fields incompleto")

    seg = doc["segmentation"]
    seg_keys = {"pbf_chaining", "max_payload_bytes", "max_segments",
                "reassembly_buffer_bytes", "intermediate_must_be_full",
                "allow_interleaved_segments", "discard_partial_on_reset",
                "discard_partial_on_timeout", "reassembly_timeout_ms"}
    max_payload = max_seg = None
    if _keys(seg, seg_keys, "segmentation", err):
        _flag(seg, "pbf_chaining", True, "segmentation", err)
        _flag(seg, "intermediate_must_be_full", True, "segmentation", err)
        # Sem numero de sequencia no NCI: intercalar corrompe reassembly.
        _flag(seg, "allow_interleaved_segments", False, "segmentation", err)
        _flag(seg, "discard_partial_on_reset", True, "segmentation", err)
        _flag(seg, "discard_partial_on_timeout", True, "segmentation", err)
        max_payload = _range(seg, "max_payload_bytes", 1, 255, "seg", err)
        max_seg = _range(seg, "max_segments", 2, 16, "seg", err)
        buf = _range(seg, "reassembly_buffer_bytes", 1, 255 * 16, "seg", err)
        _range(seg, "reassembly_timeout_ms", 10, 10000, "seg", err)
        if None not in (max_payload, max_seg, buf) \
                and buf != max_payload * max_seg:
            err.append("reassembly_buffer != max_payload*max_segments")

    pair = doc["pairing"]
    pair_keys = {"mt", "cmd_requires_rsp", "rsp_must_match_gid_oid",
                 "ntf_satisfies_pending_cmd", "max_outstanding_cmds",
                 "cmd_timeout_ms", "max_retries", "retry_only_idempotent",
                 "retry_after_partial_rsp"}
    max_retries = None
    if _keys(pair, pair_keys, "pairing", err):
        if _keys(pair["mt"], set(MT), "pairing.mt", err) and (
                pair["mt"] != MT
                or not all(_int(v) for v in pair["mt"].values())):
            err.append("pairing.mt != data0/cmd1/rsp2/ntf3")
        _flag(pair, "cmd_requires_rsp", True, "pairing", err)
        _flag(pair, "rsp_must_match_gid_oid", True, "pairing", err)
        _flag(pair, "ntf_satisfies_pending_cmd", False, "pairing", err)
        _flag(pair, "retry_only_idempotent", True, "pairing", err)
        _flag(pair, "retry_after_partial_rsp", False, "pairing", err)
        # Um CMD pendente: RSP nao tem transaction-id p/ desambiguar.
        if not _int(pair["max_outstanding_cmds"]) \
                or pair["max_outstanding_cmds"] != 1:
            err.append("max_outstanding_cmds != 1")
        _range(pair, "cmd_timeout_ms", 10, 10000, "pairing", err)
        max_retries = _range(pair, "max_retries", 0, 3, "pairing", err)

    cred = doc["credits"]
    cred_keys = {"data_requires_credit", "initial_credits", "max_credits",
                 "max_connections", "conn_id_width",
                 "credit_return_on_ntf", "send_without_credit"}
    if _keys(cred, cred_keys, "credits", err):
        _flag(cred, "data_requires_credit", True, "credits", err)
        _flag(cred, "credit_return_on_ntf", True, "credits", err)
        _flag(cred, "send_without_credit", False, "credits", err)
        init = _range(cred, "initial_credits", 0, 255, "credits", err)
        mx = _range(cred, "max_credits", 1, 255, "credits", err)
        conns = _range(cred, "max_connections", 1, 16, "credits", err)
        width = _range(cred, "conn_id_width", 1, 8, "credits", err)
        if None not in (init, mx) and init > mx:
            err.append("initial_credits > max_credits")
        if None not in (conns, width) and conns > (1 << width):
            err.append("max_connections excede conn_id_width")

    reg = doc["registry"]
    if not isinstance(reg, list) or not reg:
        err.append("registry vazio/nao-lista")
    else:
        names, tuples = set(), set()
        for e in reg:
            if not _keys(e, {"name", "gid", "oid", "kind", "idempotent",
                             "retryable", "timeout_ms"}, "registry[]", err):
                continue
            name = e["name"]
            if not isinstance(name, str) or not NAME_RE.match(name) \
                    or "_ese_" in name or name.endswith("_ese") \
                    or name in names:
                err.append(f"registry.name invalido/dup/ese {name!r}")
            else:
                names.add(name)
            gid = _range(e, "gid", 0, GID_MAX, "registry[]", err)
            oid = _range(e, "oid", 0, OID_MAX, "registry[]", err)
            if e["kind"] not in REGISTRY_KINDS:
                err.append("registry.kind fora de {cmd,ntf}")
            for k in ("idempotent", "retryable"):
                if not _bool(e[k]): err.append(f"registry.{k} nao-bool")
            if e.get("retryable") is True and e.get("idempotent") is not True:
                err.append("retryable exige idempotent")
            if e.get("retryable") is True and e.get("kind") != "cmd":
                err.append("ntf nao e retryable")
            tmo = _range(e, "timeout_ms", 0, 10000, "registry[]", err)
            if e["kind"] == "cmd" and tmo == 0:
                err.append("cmd exige timeout_ms > 0")
            if e["kind"] == "ntf" and _int(e["timeout_ms"]) \
                    and e["timeout_ms"] != 0:
                err.append("ntf nao espera rsp: timeout_ms != 0")
            if None not in (gid, oid) and e["kind"] in REGISTRY_KINDS:
                t = (name, gid, oid, e["kind"])
                key = (gid, oid, e["kind"])
                if key in tuples: err.append(f"registry (gid,oid,kind) dup {key}")
                tuples.add(key)
                if t in REQUIRED_REGISTRY: pass
        present = {(e.get("name"), e.get("gid"), e.get("oid"), e.get("kind"))
                   for e in reg if isinstance(e, dict)}
        if not REQUIRED_REGISTRY <= present:
            err.append("registry sem core_reset/core_init canonicos")
        if max_retries and not any(
                isinstance(e, dict) and e.get("retryable") is True
                for e in reg):
            err.append("max_retries>0 sem nenhum cmd retryable/idempotente")
    return err
