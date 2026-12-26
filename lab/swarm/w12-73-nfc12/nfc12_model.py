"""Modelo canonico do desenho NCI (w12-73-nfc12, NAO-FLASHABLE).

Sintetico: nxp_i2c//dev/nq-nci entram SO como referencia do 6.6,
eSE fora de escopo. Nada aqui afirma chip/driver do rodin/MT6899.
"""
LANE = "w12-73-nfc12"
KERNEL = "7.3"
REFERENCE = {"driver_ref": "nxp_i2c", "kernel_ref": "6.6",
             "node_ref": "/dev/nq-nci", "reference_only": True}
# MT NCI: 0=data 1=cmd 2=rsp 3=ntf (desenho travado, nao negociavel)
MT = {"data": 0, "cmd": 1, "rsp": 2, "ntf": 3}
# Layout canonico do cabecalho de 3 bytes: nome -> (byte, shift, largura)
HEADER_FIELDS = {
    "mt": (0, 5, 3), "pbf": (0, 4, 1), "gid": (0, 0, 4),
    "oid": (1, 0, 6), "length": (2, 0, 8),
}
GID_MAX, OID_MAX = 15, 63
NFCEE_ALLOWED = {"host", "uicc"}  # ese proibido nesta lane
REGISTRY_KINDS = {"cmd", "ntf"}
# Comandos core minimos do desenho (gid 0): reset/init sao obrigatorios
REQUIRED_REGISTRY = {("nfc12_core_reset", 0, 0, "cmd"),
                     ("nfc12_core_init", 0, 1, "cmd")}

def baseline():
    """Documento pass canonico (copia profunda via literal novo)."""
    return {
        "lane": LANE, "kernel": KERNEL, "flashable": False,
        "authorizes": False, "hw_evidence": 0,
        "reference": dict(REFERENCE),
        "ese_present": False, "nfcee": ["host", "uicc"],
        "header": {"bytes": 3, "fields": [
            {"name": n, "byte": b, "shift": s, "width": w}
            for n, (b, s, w) in HEADER_FIELDS.items()]},
        "segmentation": {
            "pbf_chaining": True, "max_payload_bytes": 255,
            "max_segments": 8, "reassembly_buffer_bytes": 2040,
            "intermediate_must_be_full": True,
            "allow_interleaved_segments": False,
            "discard_partial_on_reset": True,
            "discard_partial_on_timeout": True,
            "reassembly_timeout_ms": 1000},
        "pairing": {
            "mt": dict(MT), "cmd_requires_rsp": True,
            "rsp_must_match_gid_oid": True,
            "ntf_satisfies_pending_cmd": False,
            "max_outstanding_cmds": 1, "cmd_timeout_ms": 2000,
            "max_retries": 1, "retry_only_idempotent": True,
            "retry_after_partial_rsp": False},
        "credits": {
            "data_requires_credit": True, "initial_credits": 1,
            "max_credits": 16, "max_connections": 4,
            "conn_id_width": 4, "credit_return_on_ntf": True,
            "send_without_credit": False},
        "registry": [
            {"name": "nfc12_core_reset", "gid": 0, "oid": 0,
             "kind": "cmd", "idempotent": True, "retryable": True,
             "timeout_ms": 1000},
            {"name": "nfc12_core_init", "gid": 0, "oid": 1,
             "kind": "cmd", "idempotent": False, "retryable": False,
             "timeout_ms": 1000},
            {"name": "nfc12_rf_discover", "gid": 1, "oid": 3,
             "kind": "cmd", "idempotent": False, "retryable": False,
             "timeout_ms": 2000},
            {"name": "nfc12_rf_intf_activated", "gid": 1, "oid": 5,
             "kind": "ntf", "idempotent": True, "retryable": False,
             "timeout_ms": 0},
        ],
    }
