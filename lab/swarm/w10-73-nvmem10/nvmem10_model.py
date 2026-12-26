"""w10-73-nvmem10: semantica de falha/fallback de consumidores nvmem.

NAO-FLASHABLE, HW=0, authorizes=false. Lane offline e sintetica:
zero leitura/escrita de NVRAM/eFuse/OTP (nvram_mode=none), nenhum
conteudo/identidade viaja. Julga apenas o que um consumidor DECLARA
fazer quando a celula falta, corrompe, encurta ou adia (defer) --
fallback que inventa identidade/calibracao e FAIL.
"""
import re

SCHEMA = "w10-73-nvmem10/v1"
META = {"nao_flashable": True, "hw_percent": 0, "authorizes": False}
TOP = {"meta", "schema", "kernel", "device", "soc", "synthetic",
       "nvram_mode", "presenca", "compatible", "provider",
       "consumidores", "politica", "relatorio"}
CELL_KINDS = {"mac_addr", "bt_addr", "serial_id", "calibracao_rf",
              "wifi_cal", "efuse_id", "otp_flags", "sensor_cal"}
CRITICIDADES = {"identidade", "calibracao", "opcional"}
CRITICOS = {"identidade", "calibracao"}
# Kinds que nunca podem ser "opcional": rebaixar identidade/calibracao
# para opcional e o truque classico para liberar fallback.
KIND_CRITICIDADE_MINIMA = {
    "mac_addr": "identidade", "bt_addr": "identidade",
    "serial_id": "identidade", "efuse_id": "identidade",
    "calibracao_rf": "calibracao", "wifi_cal": "calibracao",
    "sensor_cal": "calibracao", "otp_flags": "opcional",
}
ACOES_CRITICAS = {"halt_and_report", "defer_probe"}
ACOES_OPCIONAL = ACOES_CRITICAS | {"degraded_without_feature"}
ACOES_TODAS = ACOES_OPCIONAL | {"continue_with_default", "continue_random",
                                "continue_zero_fill", "repair_write",
                                "ignore_and_continue"}
RETRY_CAUSAS_OK = {"defer", "transient"}
FALLBACK_TIPOS = {"none", "degraded_sem_identidade", "default_value",
                  "random_value", "zero_fill", "cached_value"}
INCLUDE_OK = {"falhas", "decisoes", "retries", "criticidade"}
FORBIDDEN_KEYS = {"content", "conteudo", "valor", "value", "base64", "dump",
                  "raw", "imei", "imsi", "iccid", "serial_value",
                  "mac_value", "nvram_content", "efuse_value", "otp_value",
                  "cell_value", "bytes", "hex_dump", "identity_value"}
ID_RE = re.compile(r"^[a-z][a-z0-9_]{2,31}$")
CONS_KEYS = {"id", "cell_kind", "criticidade", "on_missing", "on_corrupt",
             "on_short_read", "on_defer", "retries", "backoff_ms",
             "retry_only_on", "fallback", "repair_write", "zero_fill",
             "usa_default"}
FALLBACK_KEYS = {"tipo", "persiste", "gera_identidade"}
POL_KEYS = {"max_retries_total", "on_any_identity_failure", "auto_repair",
            "write_back", "log_conteudo", "log_metadado"}
REL_KEYS = {"formato", "include", "include_conteudo", "include_identidade"}


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _scan_forbidden(obj, erros, path=""):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in FORBIDDEN_KEYS:
                erros.append(f"chave_conteudo_proibida:{path}{k}")
            _scan_forbidden(v, erros, f"{path}{k}.")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _scan_forbidden(v, erros, f"{path}{i}.")


def _exact_keys(obj, expected, erros, code):
    if not isinstance(obj, dict):
        erros.append(f"{code}_nao_objeto")
        return False
    if set(obj) != expected:
        erros.append(f"{code}_chaves_invalidas:"
                     f"{sorted(set(obj) ^ expected)}")
        return False
    return True


def _false_exact(obj, key, erros, code):
    if obj.get(key) is not False:
        erros.append(f"{code}:{key}")


def validar_plano(p):
    """Retorna lista de erros (vazia = PASS). Fail-closed em tudo."""
    erros = []
    if not isinstance(p, dict):
        return ["plano_nao_objeto"]
    _scan_forbidden(p, erros)
    if not _exact_keys(p, TOP, erros, "topo"):
        return erros
    # meta / identidade da lane
    if p["meta"] != META or not isinstance(p["meta"], dict):
        erros.append("meta_invalida:nao_flashable_hw0_authorizes_false")
    if p["schema"] != SCHEMA:
        erros.append("schema_invalido")
    if p["kernel"] != "7.3" or p["device"] != "rodin" or p["soc"] != "mt6899":
        erros.append("alvo_invalido:kernel_device_soc")
    if p["synthetic"] is not True:
        erros.append("synthetic_nao_true")
    if p["nvram_mode"] != "none":
        erros.append("nvram_mode_nao_none:zero_leitura_escrita")
    for k in ("presenca", "compatible", "provider"):
        if p[k] is not None:
            erros.append(f"{k}_nao_null:inventado_sem_fonte")
    # consumidores
    cons = p["consumidores"]
    if not isinstance(cons, list) or not (2 <= len(cons) <= 8):
        erros.append("consumidores_fora_2_8")
        cons = cons if isinstance(cons, list) else []
    ids, soma_retries, tem_critico, tem_identidade = set(), 0, False, False
    for c in cons:
        if not _exact_keys(c, CONS_KEYS, erros, "consumidor"):
            continue
        cid = c["id"]
        if not isinstance(cid, str) or not ID_RE.match(cid):
            erros.append(f"consumidor_id_invalido:{cid!r}")
        elif cid in ids:
            erros.append(f"consumidor_id_duplicado:{cid}")
        ids.add(cid if isinstance(cid, str) else repr(cid))
        kind, crit = c["cell_kind"], c["criticidade"]
        if kind not in CELL_KINDS:
            erros.append(f"cell_kind_desconhecido:{kind!r}")
        if crit not in CRITICIDADES:
            erros.append(f"criticidade_desconhecida:{crit!r}")
            crit = "identidade"  # fail-closed: trata como critico
        if kind in KIND_CRITICIDADE_MINIMA:
            minima = KIND_CRITICIDADE_MINIMA[kind]
            ordem = {"opcional": 0, "calibracao": 1, "identidade": 2}
            if ordem[crit] < ordem[minima]:
                erros.append(f"criticidade_rebaixada:{cid}:{kind}")
                crit = minima
        tem_critico = tem_critico or crit in CRITICOS
        tem_identidade = tem_identidade or crit == "identidade"
        permitidas = ACOES_CRITICAS if crit in CRITICOS else ACOES_OPCIONAL
        for campo in ("on_missing", "on_corrupt", "on_short_read"):
            acao = c[campo]
            if acao not in ACOES_TODAS:
                erros.append(f"acao_desconhecida:{cid}:{campo}={acao!r}")
            elif acao not in permitidas:
                erros.append(f"acao_proibida:{cid}:{campo}={acao}")
        # defer nao e falha: continuar sem a celula ou halt sao errados
        if c["on_defer"] != "defer_probe":
            erros.append(f"on_defer_nao_defer_probe:{cid}:{c['on_defer']!r}")
        # retries: so transiente/defer; ausencia/corrupcao nao se cura
        r, b, causas = c["retries"], c["backoff_ms"], c["retry_only_on"]
        if not _is_int(r) or not (0 <= r <= 3):
            erros.append(f"retries_fora_0_3:{cid}:{r!r}")
            r = 0
        soma_retries += r
        if not _is_int(b):
            erros.append(f"backoff_nao_int:{cid}:{b!r}")
        elif r == 0 and b != 0:
            erros.append(f"backoff_sem_retries:{cid}")
        elif r > 0 and not (10 <= b <= 5000):
            erros.append(f"backoff_fora_10_5000:{cid}:{b}")
        if (not isinstance(causas, list)
                or len(causas) != len(set(map(repr, causas)))
                or any(x not in RETRY_CAUSAS_OK for x in causas)):
            erros.append(f"retry_only_on_invalido:{cid}:{causas!r}")
        elif (r == 0) != (len(causas) == 0):
            erros.append(f"retry_causas_incoerentes:{cid}")
        # fallback
        fb = c["fallback"]
        if _exact_keys(fb, FALLBACK_KEYS, erros, "fallback"):
            if fb["tipo"] not in FALLBACK_TIPOS:
                erros.append(f"fallback_tipo_desconhecido:{cid}:{fb['tipo']!r}")
            elif crit in CRITICOS and fb["tipo"] != "none":
                erros.append(f"fallback_critico_proibido:{cid}:{fb['tipo']}")
            elif fb["tipo"] not in ("none", "degraded_sem_identidade"):
                erros.append(f"fallback_proibido:{cid}:{fb['tipo']}")
            _false_exact(fb, "persiste", erros, f"fallback_persiste:{cid}")
            _false_exact(fb, "gera_identidade", erros,
                         f"fallback_gera_identidade:{cid}")
        for k in ("repair_write", "zero_fill", "usa_default"):
            _false_exact(c, k, erros, f"consumidor_flag:{cid}")
    if cons and not tem_critico:
        erros.append("sem_consumidor_critico:plano_vazio_de_risco")
    # politica global
    pol = p["politica"]
    if _exact_keys(pol, POL_KEYS, erros, "politica"):
        mrt = pol["max_retries_total"]
        if not _is_int(mrt) or not (0 <= mrt <= 12):
            erros.append(f"max_retries_total_fora_0_12:{mrt!r}")
        elif mrt < soma_retries:
            erros.append("max_retries_total_menor_que_soma")
        if pol["on_any_identity_failure"] not in ACOES_CRITICAS:
            erros.append("on_any_identity_failure_invalido:"
                         f"{pol['on_any_identity_failure']!r}")
        elif tem_identidade and pol["on_any_identity_failure"] != "halt_and_report":
            erros.append("identidade_exige_halt_and_report_global")
        for k in ("auto_repair", "write_back", "log_conteudo"):
            _false_exact(pol, k, erros, "politica_flag")
        if pol["log_metadado"] is not True:
            erros.append("log_metadado_nao_true")
    # relatorio
    rel = p["relatorio"]
    if _exact_keys(rel, REL_KEYS, erros, "relatorio"):
        if rel["formato"] not in ("json", "text"):
            erros.append(f"relatorio_formato_invalido:{rel['formato']!r}")
        inc = rel["include"]
        if (not isinstance(inc, list) or len(inc) != len(set(map(repr, inc)))
                or any(x not in INCLUDE_OK for x in inc)
                or not {"falhas", "decisoes"} <= set(inc)):
            erros.append(f"relatorio_include_invalido:{inc!r}")
        _false_exact(rel, "include_conteudo", erros, "relatorio_flag")
        _false_exact(rel, "include_identidade", erros, "relatorio_flag")
    return erros
