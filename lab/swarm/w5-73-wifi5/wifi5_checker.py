#!/usr/bin/env python3
"""Checker fail-closed da lane w5-73-wifi5 (datapath Wi-Fi, rodin/MT6899, 7.3).

Eixo novo apos w1 (etapas 0-7), w2 (fecho gen4m/core/firmware/regdb),
w3 (runtime/coexistencia/power/recovery) e w4 (seguranca/mobilidade):
o contrato de *datapath* desenhado offline -- filas WMM/QoS e mapeamento
DSCP/TID, offload e agregacao A-MPDU/A-MSDU/block-ack, controle de
fluxo/fila (AQL, backpressure, drop, multicast, MTU) e metricas
agregadas com redacao. Nada aqui foi executado: nenhum trafego, teste
de throughput/latencia, toggle de offload em hardware ou RF; capacidade
de offload/agregacao nasce unknown e so vira desenho decidido com
evidencia, nunca claim de desempenho. Gate G1-G4 so passa com o
pre-requisito w4 complete-offline. Mesmo o desenho completo sintetico
continua NAO-FLASHABLE, authorizes=false, hw_percent=0. Qualquer duvida
reprova: chaves exatas, tipos estritos (bool != int, "false" != False),
TSO/jumbo/per-station como claim, A-MPDU sem block-ack, GSO sem
checksum, agregacao sem limite, fila sem teto, numero de throughput/
latencia inventado, identidade no manifesto. Stdlib.
"""
import json
import re
import sys
from pathlib import Path

LANE = "w5-73-wifi5"
VERDICT = "NAO-FLASHABLE"
FORBIDDEN_ACTIONS = ["flash", "reboot", "ufs-write", "gpt-write",
                     "dl0-playback", "rf-on", "firmware-load", "scan",
                     "connect", "traffic-test", "offload-toggle-hw"]
TOP_KEYS = {"lane", "kernel_target", "device", "soc", "claimed_verdict",
            "flashable", "authorizes_flash", "executes_hardware",
            "forbidden_actions", "prerequisite", "qos", "offload",
            "flow_control", "metrics", "gates", "score"}
PREREQ_KEYS = {"lane", "closure_status", "evidence"}
QOS_KEYS = {"access_categories", "dscp_mapping", "tid_mapping",
            "starvation_guard", "admission_control", "status", "evidence"}
AC_KEYS = {"category", "status"}
OFFLOAD_KEYS = {"features", "aggregation_limit_frames",
                "aggregation_limit_bytes", "status", "evidence"}
FEATURE_KEYS = {"feature", "status"}
FLOW_KEYS = {"tx_queues", "queue_limit_packets", "aql", "backpressure",
             "drop_policy", "multicast_policy", "mtu_policy", "status",
             "evidence"}
METRICS_KEYS = {"counters", "granularity", "throughput_claim",
                "latency_histogram", "redact_peer_identity", "status",
                "evidence"}
COUNTER_KEYS = {"counter", "status"}
GATE_KEYS = {"id", "name", "status", "evidence"}
EVIDENCE_KEYS = {"kind", "ref", "rc", "sha256"}
SCORE_KEYS = {"offline_percent", "hw_percent"}

PREREQ_STATUS = {"blocked-security", "pending", "complete-offline"}
# conjunto EXATO das 4 categorias de acesso WMM (802.11e)
ACCESS_CATEGORIES = {"ac-vo", "ac-vi", "ac-be", "ac-bk"}
ENTRY_STATUS = {"unknown", "enabled-design", "disabled-design",
                "verified-offline"}
DSCP_MAPPING = {"unknown", "required-design", "all-to-voice-design",
                "unmapped-design"}
TID_MAPPING = {"unknown", "required-design", "all-to-voice-design",
               "unmapped-design"}
STARVATION_GUARD = {"unknown", "required-design", "disabled-design"}
ADMISSION_CONTROL = {"unknown", "required-design", "disabled-design"}
# conjunto EXATO de features de datapath; tso so forbidden-design:
# segmentacao TCP nao e claim do caminho Wi-Fi (mac80211/driver), e
# declarar tso enabled e inventar offload que o inventario nao provou
FEATURES = {"gro", "gso", "tso", "checksum-tx", "checksum-rx",
            "amsdu-tx", "ampdu-tx", "block-ack"}
FEATURE_STATUS = {"unknown", "enabled-design", "disabled-design",
                  "forbidden-design", "verified-offline"}
AQL = {"unknown", "required-design", "disabled-design"}
BACKPRESSURE = {"unknown", "required-design", "none-design"}
DROP_POLICY = {"unknown", "head-drop-bounded-design",
               "tail-drop-bounded-design", "unbounded-design"}
MULTICAST_POLICY = {"unknown", "convert-to-unicast-design",
                    "native-multicast-bounded-design",
                    "flood-unrestricted-design"}
MTU_POLICY = {"unknown", "standard-1500-design", "reduced-design",
              "jumbo-claim-design"}
COUNTERS = {"tx-frames", "rx-frames", "tx-drops", "rx-drops",
            "tx-retries", "queue-depth"}
GRANULARITY = {"unknown", "aggregate-only-design", "per-station-design",
               "per-ssid-design"}
THROUGHPUT_CLAIM = {"unknown", "no-claim-design",
                    "measured-offline-design", "invented-design"}
LATENCY_HISTOGRAM = {"unknown", "required-design", "disabled-design"}
SECTION_STATUS = {"unknown", "unverified", "verified-offline"}
GATES = [("G0", "datapath-inventory"), ("G1", "qos-wmm-policy"),
         ("G2", "offload-aggregation"), ("G3", "flow-control-buffer"),
         ("G4", "metrics-redaction"), ("G5", "flash-authorization")]
GATE_STATUS = {"pass-offline", "pending", "blocked"}
EVIDENCE_KINDS = {"doc", "source", "log"}
REF_SUFFIXES = (".md", ".txt", ".log", ".json", ".dts", ".dtsi", ".h", ".c")
FORBIDDEN_KEYS = {"ssid", "bssid", "mac", "mac_address", "peer_mac",
                  "station_mac", "psk", "channel", "tx_power_dbm",
                  "throughput_mbps", "throughput_gbps", "latency_ms",
                  "latency_us", "rssi_dbm", "country_code",
                  "regulatory_domain", "ip_address", "peer_ip",
                  "station_list", "per_station_stats", "dscp_value",
                  "queue_bytes_measured", "iperf_result"}
SHA_RE = re.compile(r"^[0-9a-f]{64}$")
MAC_RE = re.compile(r"\b(?:[0-9a-fA-F]{2}[:-]){5}[0-9a-fA-F]{2}\b")
IP_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
# caminho absoluto de usuario / segredo, montado sem literal no fonte
LEAK_RE = re.compile(
    r"(/" + r"ho" + r"me/|~/|BEGIN [A-Z ]*PRIVATE KEY|"
    r"(?i:\b(pass" + r"word|secret|api[_-]?key|access[_-]?token)\b\s*[:=]))")


class Fail(Exception):
    pass


def check(cond, msg):
    if not cond:
        raise Fail(msg)


def exact_keys(obj, keys, where):
    check(isinstance(obj, dict), f"{where}: esperado objeto")
    check(set(obj) == keys,
          f"{where}: chaves {sorted(set(obj) ^ keys)} divergem do esquema")


def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


def scan_leak(obj, where="raiz"):
    """Identidade/segredo em qualquer profundidade reprova, sem ecoar valor."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            check(isinstance(k, str), f"{where}: chave nao-string")
            check(k.lower() not in FORBIDDEN_KEYS,
                  f"{where}: chave proibida {k.lower()}")
            scan_leak(k, where)
            scan_leak(v, f"{where}.{k}")
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            scan_leak(v, f"{where}[{i}]")
    elif isinstance(obj, str):
        check(not MAC_RE.search(obj), f"{where}: mac/bssid presente")
        check(not LEAK_RE.search(obj), f"{where}: caminho/segredo presente")
        check(not IP_RE.search(obj), f"{where}: ip presente no manifesto")
    elif isinstance(obj, float):
        check(obj == obj and obj not in (float("inf"), float("-inf")),
              f"{where}: numero nao-finito")


def check_evidence(ev, where, required):
    if ev is None:
        check(not required, f"{where}: evidencia ausente")
        return
    exact_keys(ev, EVIDENCE_KEYS, where)
    check(ev["kind"] in EVIDENCE_KINDS, f"{where}: kind invalido")
    ref = ev["ref"]
    check(isinstance(ref, str) and ref and not ref.startswith(("/", "~"))
          and ".." not in ref.split("/")
          and ref.endswith(REF_SUFFIXES), f"{where}: ref invalida")
    check(is_int(ev["rc"]) and ev["rc"] == 0, f"{where}: rc != 0")
    check(isinstance(ev["sha256"], str) and SHA_RE.match(ev["sha256"]),
          f"{where}: sha256 invalido")


def entries(lst, keys, field, allowed, status_set, where):
    """Lista de entradas {field,status} cobrindo exatamente `allowed`."""
    check(isinstance(lst, list), f"{where}: nao-lista")
    by = {}
    for e in lst:
        exact_keys(e, keys, f"{where}[]")
        check(e["status"] in status_set, f"{where}[].status invalido")
        check(e[field] not in by, f"{where}: entrada duplicada")
        by[e[field]] = e["status"]
    check(set(by) == allowed,
          f"{where}: conjunto diverge do desenho "
          f"(faltam {sorted(allowed - set(by))} "
          f"sobram {sorted(set(by) - allowed)})")
    return by


def on(st):
    return st in ("enabled-design", "verified-offline")


def avaliar(m):
    """-> dict(veredito, motivos); levanta Fail com motivo (sem ecoar segredo)."""
    check(isinstance(m, dict) and m, "manifesto vazio ou nao-objeto")
    scan_leak(m)
    exact_keys(m, TOP_KEYS, "raiz")
    check(m["lane"] == LANE, "lane divergente")
    check(m["kernel_target"] == "7.3", "kernel_target != 7.3")
    check(m["device"] == "rodin" and m["soc"] == "mt6899",
          "device/soc divergente")
    check(m["claimed_verdict"] == VERDICT, "claimed_verdict != NAO-FLASHABLE")
    for k in ("flashable", "authorizes_flash", "executes_hardware"):
        check(m[k] is False, f"{k} nao e false exato")
    check(m["forbidden_actions"] == FORBIDDEN_ACTIONS,
          "forbidden_actions divergente da trava")

    gates = m["gates"]
    check(isinstance(gates, list) and len(gates) == len(GATES),
          "gates: quantidade divergente")
    gate_status = {}
    seen_nonpass = False
    for g, (gid, gname) in zip(gates, GATES):
        exact_keys(g, GATE_KEYS, f"gate {gid}")
        check(g["id"] == gid and g["name"] == gname,
              f"gate {gid}: id/nome divergente")
        check(g["status"] in GATE_STATUS, f"gate {gid}: status invalido")
        if gid == "G5":
            check(g["status"] != "pass-offline",
                  "G5 flash-authorization nunca passa offline")
        if g["status"] == "pass-offline":
            check(not seen_nonpass, f"gate {gid}: pass apos gate nao-pass (pulo)")
        else:
            seen_nonpass = True
        check_evidence(g["evidence"], f"gate {gid}",
                       required=g["status"] == "pass-offline")
        gate_status[gid] = g["status"]

    pre = m["prerequisite"]
    exact_keys(pre, PREREQ_KEYS, "prerequisite")
    check(pre["lane"] == "w4-73-wifi4", "prerequisite.lane != w4-73-wifi4")
    check(pre["closure_status"] in PREREQ_STATUS,
          "prerequisite.closure_status invalido")
    check_evidence(pre["evidence"], "prerequisite",
                   required=pre["closure_status"] == "complete-offline")
    if any(gate_status[g] == "pass-offline"
           for g in ("G1", "G2", "G3", "G4")):
        # datapath validado sobre seguranca/mobilidade aberta (w4, que
        # exige w3/w2) seria fila/offload sobre base nao fechada
        check(pre["closure_status"] == "complete-offline",
              "gate G1-G4 pass sem pre-requisito w4 complete-offline")

    qo = m["qos"]
    exact_keys(qo, QOS_KEYS, "qos")
    acs = entries(qo["access_categories"], AC_KEYS, "category",
                  ACCESS_CATEGORIES, ENTRY_STATUS, "qos.access_categories")
    check(qo["dscp_mapping"] in DSCP_MAPPING, "qos.dscp_mapping invalido")
    check(qo["tid_mapping"] in TID_MAPPING, "qos.tid_mapping invalido")
    check(qo["starvation_guard"] in STARVATION_GUARD,
          "qos.starvation_guard invalido")
    check(qo["admission_control"] in ADMISSION_CONTROL,
          "qos.admission_control invalido")
    check(qo["status"] in SECTION_STATUS, "qos.status invalido")
    # invariantes de desenho: valem mesmo com todos os gates pendentes
    check(qo["dscp_mapping"] != "all-to-voice-design",
          "dscp all-to-voice reprova sempre (prioriza tudo = nada)")
    check(qo["tid_mapping"] != "all-to-voice-design",
          "tid all-to-voice reprova sempre")
    check(qo["starvation_guard"] != "disabled-design",
          "starvation_guard disabled-design reprova sempre")
    if on(acs["ac-vo"]) or on(acs["ac-vi"]):
        # AC de voz/video sem guarda de starvation mata BE/BK e sem
        # mapeamento DSCP/TID decidido o trafego cai onde nao deve
        check(qo["starvation_guard"] == "required-design",
              "ac-vo/ac-vi enabled exige starvation_guard required")
        check(qo["dscp_mapping"] == "required-design",
              "ac-vo/ac-vi enabled exige dscp_mapping required")
        check(qo["tid_mapping"] == "required-design",
              "ac-vo/ac-vi enabled exige tid_mapping required")
    if on(acs["ac-vo"]):
        check(qo["admission_control"] == "required-design",
              "ac-vo enabled exige admission_control required")
    for name, st in acs.items():
        if st == "verified-offline":
            check(gate_status["G1"] == "pass-offline",
                  f"categoria {name} verified-offline sem G1 pass")
    if qo["status"] == "verified-offline":
        check(gate_status["G1"] == "pass-offline",
              "qos verified-offline sem G1 pass")
    if gate_status["G1"] == "pass-offline":
        for name, st in acs.items():
            check(st != "unknown",
                  f"G1 pass com categoria {name} unknown (decidir)")
        check(on(acs["ac-be"]), "G1 pass exige ac-be enabled/verified")
        check("verified-offline" in acs.values(),
              "G1 pass sem nenhuma categoria verified-offline")
        check(qo["dscp_mapping"] == "required-design"
              and qo["tid_mapping"] == "required-design"
              and qo["starvation_guard"] == "required-design",
              "G1 pass exige mapeamento e starvation_guard required")
        check(qo["admission_control"] != "unknown",
              "G1 pass com admission_control unknown (decidir)")
        check(qo["status"] == "verified-offline",
              "G1 pass sem qos verified-offline")
    check_evidence(qo["evidence"], "qos",
                   required=qo["status"] == "verified-offline")

    of = m["offload"]
    exact_keys(of, OFFLOAD_KEYS, "offload")
    feats = entries(of["features"], FEATURE_KEYS, "feature", FEATURES,
                    FEATURE_STATUS, "offload.features")
    check(of["status"] in SECTION_STATUS, "offload.status invalido")
    lim_f = of["aggregation_limit_frames"]
    lim_b = of["aggregation_limit_bytes"]
    check(lim_f is None or (is_int(lim_f) and 2 <= lim_f <= 64),
          "aggregation_limit_frames deve ser null ou inteiro 2..64")
    check(lim_b is None or (is_int(lim_b) and 4096 <= lim_b <= 1048576),
          "aggregation_limit_bytes deve ser null ou inteiro 4096..1048576")
    check(feats["tso"] == "forbidden-design",
          "tso nao pode sair de forbidden-design nesta lane")
    agg_on = on(feats["ampdu-tx"]) or on(feats["amsdu-tx"])
    if on(feats["ampdu-tx"]):
        # A-MPDU sem block-ack e retransmissao em bloco sem confirmacao
        check(on(feats["block-ack"]),
              "ampdu-tx enabled exige block-ack enabled/verified")
    if on(feats["amsdu-tx"]):
        check(on(feats["ampdu-tx"]) and on(feats["block-ack"]),
              "amsdu-tx enabled exige ampdu-tx e block-ack")
    if on(feats["gso"]):
        check(on(feats["checksum-tx"]),
              "gso enabled exige checksum-tx enabled/verified")
    if agg_on:
        check(is_int(lim_f) and is_int(lim_b),
              "agregacao enabled exige limites frames+bytes inteiros")
    else:
        check(lim_f is None and lim_b is None,
              "limite de agregacao sem agregacao enabled e claim solto")
    for name, st in feats.items():
        if st == "verified-offline":
            check(gate_status["G2"] == "pass-offline",
                  f"feature {name} verified-offline sem G2 pass")
    if of["status"] == "verified-offline":
        check(gate_status["G2"] == "pass-offline",
              "offload verified-offline sem G2 pass")
    if gate_status["G2"] == "pass-offline":
        for name, st in feats.items():
            check(st != "unknown",
                  f"G2 pass com feature {name} unknown (decidir)")
        check("verified-offline" in feats.values(),
              "G2 pass sem nenhuma feature verified-offline")
        check(of["status"] == "verified-offline",
              "G2 pass sem offload verified-offline")
    check_evidence(of["evidence"], "offload",
                   required=of["status"] == "verified-offline")

    fl = m["flow_control"]
    exact_keys(fl, FLOW_KEYS, "flow_control")
    check(fl["aql"] in AQL, "flow_control.aql invalido")
    check(fl["backpressure"] in BACKPRESSURE,
          "flow_control.backpressure invalido")
    check(fl["drop_policy"] in DROP_POLICY, "flow_control.drop_policy invalida")
    check(fl["multicast_policy"] in MULTICAST_POLICY,
          "flow_control.multicast_policy invalida")
    check(fl["mtu_policy"] in MTU_POLICY, "flow_control.mtu_policy invalida")
    check(fl["status"] in SECTION_STATUS, "flow_control.status invalido")
    txq = fl["tx_queues"]
    qlim = fl["queue_limit_packets"]
    check(txq is None or (is_int(txq) and 1 <= txq <= 16),
          "tx_queues deve ser null ou inteiro 1..16")
    check(qlim is None or (is_int(qlim) and 16 <= qlim <= 4096),
          "queue_limit_packets deve ser null ou inteiro 16..4096")
    check(fl["aql"] != "disabled-design",
          "aql disabled-design reprova sempre (bufferbloat por desenho)")
    check(fl["backpressure"] != "none-design",
          "backpressure none-design reprova sempre")
    check(fl["drop_policy"] != "unbounded-design",
          "drop_policy unbounded-design reprova sempre")
    check(fl["multicast_policy"] != "flood-unrestricted-design",
          "multicast flood-unrestricted reprova sempre")
    check(fl["mtu_policy"] != "jumbo-claim-design",
          "mtu jumbo-claim reprova sempre (sem inventario que sustente)")
    if all(on(st) for st in acs.values()):
        check(is_int(txq) and txq >= 4,
              "4 categorias WMM enabled exigem tx_queues >= 4")
    if fl["aql"] == "required-design":
        check(is_int(qlim),
              "aql required exige queue_limit_packets inteiro")
    if fl["status"] == "verified-offline":
        check(gate_status["G3"] == "pass-offline",
              "flow_control verified-offline sem G3 pass")
    if gate_status["G3"] == "pass-offline":
        check(is_int(txq) and txq >= 4,
              "G3 pass exige tx_queues inteiro >= 4")
        check(is_int(qlim), "G3 pass exige queue_limit_packets inteiro")
        check(fl["aql"] == "required-design"
              and fl["backpressure"] == "required-design",
              "G3 pass exige aql e backpressure required")
        check(fl["drop_policy"] in ("head-drop-bounded-design",
                                    "tail-drop-bounded-design"),
              "G3 pass exige drop_policy bounded decidida")
        check(fl["multicast_policy"] in
              ("convert-to-unicast-design",
               "native-multicast-bounded-design"),
              "G3 pass exige multicast_policy bounded decidida")
        check(fl["mtu_policy"] in ("standard-1500-design",
                                   "reduced-design"),
              "G3 pass exige mtu_policy decidida")
        check(fl["status"] == "verified-offline",
              "G3 pass sem flow_control verified-offline")
    check_evidence(fl["evidence"], "flow_control",
                   required=fl["status"] == "verified-offline")

    me = m["metrics"]
    exact_keys(me, METRICS_KEYS, "metrics")
    counters = entries(me["counters"], COUNTER_KEYS, "counter", COUNTERS,
                       ENTRY_STATUS, "metrics.counters")
    check(me["granularity"] in GRANULARITY, "metrics.granularity invalida")
    check(me["throughput_claim"] in THROUGHPUT_CLAIM,
          "metrics.throughput_claim invalido")
    check(me["latency_histogram"] in LATENCY_HISTOGRAM,
          "metrics.latency_histogram invalido")
    check(me["redact_peer_identity"] is True,
          "metrics.redact_peer_identity deve ser true exato")
    check(me["status"] in SECTION_STATUS, "metrics.status invalido")
    check(me["granularity"] not in ("per-station-design", "per-ssid-design"),
          "metricas per-station/per-ssid reprovam sempre (identidade)")
    check(me["throughput_claim"] != "invented-design",
          "throughput_claim invented-design reprova sempre")
    check(me["latency_histogram"] != "disabled-design",
          "latency_histogram disabled-design reprova sempre")
    if me["throughput_claim"] == "measured-offline-design":
        # numero medido so com gate e evidencia; o numero em si nunca
        # entra no manifesto (chave throughput_mbps e proibida)
        check(gate_status["G4"] == "pass-offline",
              "throughput measured-offline sem G4 pass")
        check(me["status"] == "verified-offline",
              "throughput measured-offline sem metrics verified")
    for name, st in counters.items():
        if st == "verified-offline":
            check(gate_status["G4"] == "pass-offline",
                  f"contador {name} verified-offline sem G4 pass")
    if me["status"] == "verified-offline":
        check(gate_status["G4"] == "pass-offline",
              "metrics verified-offline sem G4 pass")
    if gate_status["G4"] == "pass-offline":
        for name, st in counters.items():
            check(st != "unknown",
                  f"G4 pass com contador {name} unknown (decidir)")
        for name in ("tx-frames", "rx-frames", "tx-drops", "rx-drops"):
            check(on(counters[name]),
                  f"G4 pass exige contador {name} enabled/verified")
        check(me["granularity"] == "aggregate-only-design",
              "G4 pass exige granularity aggregate-only")
        check(me["throughput_claim"] in ("no-claim-design",
                                         "measured-offline-design"),
              "G4 pass exige throughput_claim decidido")
        check(me["latency_histogram"] == "required-design",
              "G4 pass exige latency_histogram required")
        check(me["status"] == "verified-offline",
              "G4 pass sem metrics verified-offline")
    check_evidence(me["evidence"], "metrics",
                   required=me["status"] == "verified-offline")

    score = m["score"]
    exact_keys(score, SCORE_KEYS, "score")
    check(is_int(score["hw_percent"]) and score["hw_percent"] == 0,
          "score.hw_percent deve ser 0 (HW0)")
    passes = sum(1 for gid, _ in GATES[:-1]
                 if gate_status[gid] == "pass-offline")
    esperado = round(passes / (len(GATES) - 1) * 100)
    check(is_int(score["offline_percent"])
          and score["offline_percent"] == esperado,
          f"score.offline_percent divergente do recalculado ({esperado})")
    return {"veredito": "PASS_OFFLINE", "flashable": False,
            "authorizes": False, "gates_pass": passes}


def main(argv):
    here = Path(__file__).resolve().parent
    if argv[:1] == ["--fixtures"]:
        d = Path(argv[1]) if len(argv) > 1 else here / "fixtures"
        arquivos = sorted(d.glob("*.json"))
        if not arquivos:
            print("FAIL sem fixtures")
            return 2
        falhas = 0
        for p in arquivos:
            try:
                fx = json.loads(p.read_text())
                esperado, manifesto = fx["esperado"], fx["manifesto"]
            except Exception:
                print(f"FAIL {p.name}: fixture ilegivel")
                falhas += 1
                continue
            try:
                got = avaliar(manifesto)["veredito"]
            except Fail:
                got = "FAIL"
            ok = got == esperado
            falhas += not ok
            print(f"{'ok  ' if ok else 'FAIL'} {p.name}: {got}")
        print(f"fixtures: {len(arquivos) - falhas}/{len(arquivos)}")
        return 1 if falhas else 0
    alvo = Path(argv[0]) if argv else here / "manifest.json"
    try:
        manifesto = json.loads(alvo.read_text())
    except Exception:
        print(f"FAIL entrada ilegivel: {alvo}")
        return 2
    try:
        r = avaliar(manifesto)
    except Fail as e:
        print(f"FAIL {e} (NAO-FLASHABLE)")
        return 1
    print(f"PASS_OFFLINE gates={r['gates_pass']}/5 NAO-FLASHABLE "
          f"authorizes=false")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
