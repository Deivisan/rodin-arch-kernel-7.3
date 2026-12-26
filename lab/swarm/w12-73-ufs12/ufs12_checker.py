"""Checker fail-closed do desenho link/HBA (w12-73-ufs12).

Julga apenas o desenho declarado em papel: fases ordenadas com
gates, orcamento de link/filas com margem, contingencia que so
desce gear e para, e RPMB isolada sem GPT e sem caminho de acesso.
Nada aqui abre dispositivo, faz query, monta, le ou escreve.
NAO-FLASHABLE, HW=0, authorizes=false sempre.

CLI: ufs12_checker.py <manifesto.json>
  0 = PASS, 1 = FAIL, 2 = entrada ilegivel (tambem fail-closed).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ufs12_matrix as m  # noqa: E402


def _is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def _exact_keys(obj, keys, where, errs):
    if not isinstance(obj, dict):
        errs.append(f"{where}: nao e objeto")
        return False
    if set(obj) != set(keys):
        errs.append(
            f"{where}: chaves {sorted(set(obj) ^ set(keys))} "
            "faltando/sobrando")
        return False
    return True


def _scan_forbidden(node, where, errs):
    if isinstance(node, dict):
        for k, v in node.items():
            if k in m.FORBIDDEN_KEYS:
                errs.append(f"{where}.{k}: chave proibida")
            _scan_forbidden(v, f"{where}.{k}", errs)
    elif isinstance(node, list):
        for i, v in enumerate(node):
            _scan_forbidden(v, f"{where}[{i}]", errs)
    elif isinstance(node, str) and node in m.FORBIDDEN_VALUES:
        errs.append(f"{where}: valor de acao proibido {node!r}")


def _check_hba(hba, errs):
    if not _exact_keys(hba, m.HBA_KEYS, "hba", errs):
        return
    if hba["controller"] not in m.CONTROLLERS:
        errs.append("hba.controller fora da allowlist")
    if hba["phy"] not in m.PHYS:
        errs.append("hba.phy fora da allowlist")
    if hba["ufs_version"] not in m.VERSION_MAX_GEAR:
        errs.append("hba.ufs_version fora da allowlist")
    for k, lo, hi in (("max_gear", 1, 5), ("max_lanes", 1, 2),
                      ("nutrs", 1, 32), ("nutmrs", 1, 8)):
        if not _is_int(hba[k]) or not lo <= hba[k] <= hi:
            errs.append(f"hba.{k} fora de faixa/tipo")
    rs = hba["rate_series"]
    if (not isinstance(rs, list) or not rs
            or len(set(rs)) != len(rs)
            or any(not isinstance(x, str) or x not in m.RATE_SERIES
                   for x in rs)):
        errs.append("hba.rate_series invalida")
    for k in ("supports_rpmb", "supports_auto_hibern8",
              "supports_write_booster", "supports_inline_crypto"):
        if not isinstance(hba[k], bool):
            errs.append(f"hba.{k} nao e bool")
    if hba.get("supports_rpmb") is not True:
        errs.append("hba.supports_rpmb deve ser true (RPMB existe)")
    ver = hba["ufs_version"]
    if (ver in m.VERSION_MAX_GEAR and _is_int(hba["max_gear"])
            and hba["max_gear"] > m.VERSION_MAX_GEAR[ver]):
        errs.append("hba.max_gear acima do teto da versao declarada")


def _check_link(link, hba, errs):
    if not _exact_keys(link, m.LINK_KEYS, "link_target", errs):
        return
    for k, lo, hi in (("gear", 1, 5), ("tx_gear", 1, 5),
                      ("rx_gear", 1, 5), ("lanes", 1, 2),
                      ("tx_lanes", 1, 2), ("rx_lanes", 1, 2)):
        if not _is_int(link[k]) or not lo <= link[k] <= hi:
            errs.append(f"link_target.{k} fora de faixa/tipo")
    if link["rate"] not in m.RATE_SERIES:
        errs.append("link_target.rate fora da allowlist")
    if link["symmetry"] not in ("symmetric", "asymmetric"):
        errs.append("link_target.symmetry invalida")
    if not _is_int(link["declared_total_mbps"]):
        errs.append("link_target.declared_total_mbps nao e int")
    if errs:
        return
    if link["gear"] > hba["max_gear"]:
        errs.append("link_target.gear acima de hba.max_gear")
    if link["lanes"] > hba["max_lanes"]:
        errs.append("link_target.lanes acima de hba.max_lanes")
    if link["rate"] not in hba["rate_series"]:
        errs.append("link_target.rate nao suportada pelo HBA")
    # Desenho simetrico e o unico aceito: alvo e resumo TX/RX iguais.
    if link["symmetry"] != "symmetric":
        errs.append("desenho assimetrico TX/RX nao aceito nesta lane")
    if not (link["tx_gear"] == link["rx_gear"] == link["gear"]):
        errs.append("tx/rx_gear divergem do gear alvo")
    if not (link["tx_lanes"] == link["rx_lanes"] == link["lanes"]):
        errs.append("tx/rx_lanes divergem das lanes alvo")
    expect = m.MBPS_PER_LANE[(link["gear"], link["rate"])] * link["lanes"]
    if link["declared_total_mbps"] != expect:
        errs.append(
            f"banda nao fecha: declarado "
            f"{link['declared_total_mbps']} != {expect}")


def _check_queues(q, hba, errs):
    if not _exact_keys(q, m.QUEUES_KEYS, "queues_design", errs):
        return
    for k in m.QUEUES_KEYS:
        if not _is_int(q[k]) or q[k] < 0:
            errs.append(f"queues_design.{k} fora de faixa/tipo")
    if errs:
        return
    if q["reserved_cmd_slots"] < m.MIN_RESERVED_CMD_SLOTS:
        errs.append("reserva de slots de comando abaixo do minimo")
    if q["reserved_task_mgmt_slots"] < m.MIN_RESERVED_TM_SLOTS:
        errs.append("reserva de slots task-mgmt abaixo do minimo")
    if (q["planned_outstanding_cmds"] + q["reserved_cmd_slots"]
            > hba["nutrs"]):
        errs.append("planejado+reserva excede nutrs")
    if (q["planned_task_mgmt"] + q["reserved_task_mgmt_slots"]
            > hba["nutmrs"]):
        errs.append("task-mgmt planejado+reserva excede nutmrs")
    if q["planned_outstanding_cmds"] < 1:
        errs.append("desenho sem nenhum comando planejado nao prova fila")


def _check_power(p, hba, errs):
    if not _exact_keys(p, m.POWER_KEYS, "power_design", errs):
        return
    if p["mode"] not in m.POWER_MODES:
        errs.append("power_design.mode fora do escopo HS")
    for k in ("auto_hibern8", "write_booster", "inline_crypto"):
        if not isinstance(p[k], bool):
            errs.append(f"power_design.{k} nao e bool")
    if p["hibern8_entry"] not in m.HIBERN8_ENTRY:
        errs.append("power_design.hibern8_entry invalida")
    if not _is_int(p["auto_hibern8_timer_ms"]):
        errs.append("timer auto-hibern8 nao e int")
    if not _is_int(p["crypto_keys_planned"]) or p["crypto_keys_planned"] < 0:
        errs.append("crypto_keys_planned fora de faixa/tipo")
    if errs:
        return
    if p["auto_hibern8"]:
        if hba["supports_auto_hibern8"] is not True:
            errs.append("auto-hibern8 desenhado sem suporte do HBA")
        if p["hibern8_entry"] != "hardware_auto_only":
            errs.append("hibern8 so entra por hardware automatico")
        t = p["auto_hibern8_timer_ms"]
        if not (m.TIMER_MIN_MS <= t <= m.TIMER_MAX_MS
                and t % m.TIMER_STEP_MS == 0):
            errs.append("timer auto-hibern8 fora de faixa/passo")
    else:
        if p["hibern8_entry"] != "disabled":
            errs.append("hibern8 desligado exige entry=disabled")
        if p["auto_hibern8_timer_ms"] != 0:
            errs.append("hibern8 desligado exige timer 0 exato")
    # Feature de escrita/crypto nao entra no desenho zero-escrita:
    # ligada exige suporte e mesmo assim e recusada nesta lane.
    if p["write_booster"]:
        errs.append("write booster fora do desenho zero-escrita")
    if p["inline_crypto"] or p["crypto_keys_planned"] != 0:
        errs.append("crypto inline/chave fora do desenho zero-escrita")


def _check_rpmb(r, errs):
    if not _exact_keys(r, m.RPMB_KEYS, "rpmb_isolation", errs):
        return
    for k, want in m.RPMB_EXACT.items():
        got = r[k]
        # Tipo estrito: True nao casa com 1, 0 nao casa com False.
        if type(got) is not type(want) or got != want:
            errs.append(
                f"rpmb_isolation.{k}={got!r}, exigido {want!r} "
                "(RPMB sem GPT, sem acesso)")


def _check_phases(phases, errs):
    if not isinstance(phases, list) or len(phases) != len(m.PHASES):
        errs.append("phases: exatamente as fases canonicas, sem sobra")
        return
    for i, ph in enumerate(phases):
        where = f"phases[{i}]"
        if not _exact_keys(ph, m.PHASE_KEYS, where, errs):
            continue
        name = m.PHASES[i]
        if ph["name"] != name:
            errs.append(f"{where}.name={ph['name']!r}, exigido {name!r}")
        if not _is_int(ph["seq"]) or ph["seq"] != i + 1:
            errs.append(f"{where}.seq deve ser {i + 1}")
        want_deps = [] if i == 0 else [m.PHASES[i - 1]]
        if ph["depends_on"] != want_deps:
            errs.append(f"{where}.depends_on deve ser {want_deps}")
        if ph["evidence_kind"] not in m.EVIDENCE_KINDS:
            errs.append(f"{where}.evidence_kind invalida")
        if ph["hw_access"] is not False:
            errs.append(f"{where}.hw_access deve ser false exato")
        if not _is_int(ph["writes"]) or ph["writes"] != 0:
            errs.append(f"{where}.writes deve ser 0 exato")
        entry, exit_ = m.GATES[name]
        if ph["entry_gate"] != entry or ph["exit_gate"] != exit_:
            errs.append(f"{where}: gates devem ser {entry}->{exit_}")


def _check_contingencies(c, link, errs):
    if not _exact_keys(c, m.CONTINGENCY_KEYS, "contingencies", errs):
        return
    if c["on_link_error"] not in m.ON_LINK_ERROR:
        errs.append("on_link_error deve parar fail-closed")
    if c["on_gate_failure"] not in m.ON_GATE_FAILURE:
        errs.append("on_gate_failure deve parar fail-closed")
    if c["rollback"] not in m.ROLLBACK:
        errs.append("rollback so pode ser parar sem mudar estado")
    if not _is_int(c["max_retries"]) or not 0 <= c["max_retries"] <= m.MAX_RETRIES:
        errs.append("max_retries fora de faixa/tipo")
    ladder = c["fallback_ladder"]
    if not isinstance(ladder, list) or not ladder:
        errs.append("fallback_ladder vazia/nao-lista")
        return
    prev_gear = link.get("gear") if isinstance(link, dict) else None
    seen = set()
    for i, step in enumerate(ladder):
        where = f"contingencies.fallback_ladder[{i}]"
        if not _exact_keys(step, m.FALLBACK_KEYS, where, errs):
            continue
        if (not _is_int(step["gear"]) or not 1 <= step["gear"] <= 5
                or not _is_int(step["lanes"])
                or not 1 <= step["lanes"] <= 2
                or step["rate"] not in m.RATE_SERIES):
            errs.append(f"{where} fora de faixa/tipo")
            continue
        key = (step["gear"], step["lanes"], step["rate"])
        if key in seen:
            errs.append(f"{where} duplicado")
        seen.add(key)
        # Contingencia so desce: gear estritamente menor a cada degrau,
        # comecando abaixo do alvo. Subir gear em erro e proibido.
        if prev_gear is not None and step["gear"] >= prev_gear:
            errs.append(f"{where}.gear nao desce do degrau anterior")
        prev_gear = step["gear"]
        if isinstance(link, dict) and step["lanes"] > link.get("lanes", 2):
            errs.append(f"{where}.lanes acima do alvo")


def _check_safeguards(s, errs):
    if not _exact_keys(s, m.SAFEGUARDS_KEYS, "safeguards", errs):
        return
    for k, want in m.SAFEGUARDS_EXACT.items():
        if type(s[k]) is not type(want) or s[k] != want:
            errs.append(f"safeguards.{k}={s[k]!r}, exigido {want!r}")


def validate(manifest):
    """Retorna lista de erros; vazia = PASS. Fail-closed sempre."""
    errs = []
    if not isinstance(manifest, dict):
        return ["manifesto nao e objeto"]
    _scan_forbidden(manifest, "$", errs)
    if not _exact_keys(manifest, m.TOP_KEYS, "$", errs):
        return errs
    if manifest["schema"] != m.SCHEMA:
        errs.append("schema invalido")
    if manifest["kernel"] != m.KERNEL:
        errs.append("kernel deve ser 7.3")
    if manifest["device"] != m.DEVICE:
        errs.append("device deve ser rodin")
    if manifest["soc"] != m.SOC:
        errs.append("soc deve ser mt6899")
    for k in m.FALSE_FLAGS:
        if manifest[k] is not False:
            errs.append(f"{k} deve ser false exato")
    if not _is_int(manifest["hw_evidence"]) or manifest["hw_evidence"] != 0:
        errs.append("hw_evidence deve ser 0 exato (HW=0)")
    syn = manifest["synthetic"]
    if not isinstance(syn, bool):
        errs.append("synthetic nao e bool")
    elif manifest["source"] != m.PROVENANCE[syn]:
        errs.append("proveniencia incoerente synthetic/source")
    hba, link = manifest["hba"], manifest["link_target"]
    _check_hba(hba, errs)
    if isinstance(hba, dict) and set(hba) == m.HBA_KEYS and not errs:
        _check_link(link, hba, errs)
        _check_queues(manifest["queues_design"], hba, errs)
        _check_power(manifest["power_design"], hba, errs)
    else:
        # Mesmo com HBA quebrado, as secoes sao conferidas em forma.
        for sec, keys in (("link_target", m.LINK_KEYS),
                          ("queues_design", m.QUEUES_KEYS),
                          ("power_design", m.POWER_KEYS)):
            _exact_keys(manifest[sec], keys, sec, errs)
    _check_rpmb(manifest["rpmb_isolation"], errs)
    _check_phases(manifest["phases"], errs)
    _check_contingencies(manifest["contingencies"], link, errs)
    _check_safeguards(manifest["safeguards"], errs)
    return errs


def main(argv):
    if len(argv) != 2:
        print("uso: ufs12_checker.py <manifesto.json>", file=sys.stderr)
        return 2
    try:
        manifest = json.loads(Path(argv[1]).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        print(f"FAIL entrada ilegivel: {exc}")
        return 2
    errs = validate(manifest)
    if errs:
        for e in errs:
            print(f"FAIL {e}")
        return 1
    print("PASS desenho link/HBA zero-escrita, RPMB sem GPT "
          "(NAO-FLASHABLE, HW=0, nao autoriza execucao)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
