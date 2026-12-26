#!/usr/bin/env python3
"""Gera manifest.json, matriz.json e fixtures/ da lane w5-73-wifi5.

Deterministico, offline, NAO-FLASHABLE. Manifesto = desenho honesto de
hoje: tso proibido por desenho e invariantes anti-bufferbloat/redacao
fixadas, mas categorias WMM, offload/agregacao, fila/AQL/multicast/MTU
e metricas seguem unknown e o pre-requisito w4 segue blocked-security
-- so G0 passa. Fixtures sinteticas: 2 PASS (honesto; completo
hipotetico com w4 complete-offline, throughput no-claim) e negativos,
um por regra do checker.
"""
import copy
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
SHA = "a" * 64
EV = {"kind": "doc", "ref": "docs/swarm/w5-73-wifi5.md", "rc": 0,
      "sha256": SHA}
GATES = [("G0", "datapath-inventory"), ("G1", "qos-wmm-policy"),
         ("G2", "offload-aggregation"), ("G3", "flow-control-buffer"),
         ("G4", "metrics-redaction"), ("G5", "flash-authorization")]
CATEGORIES = ["ac-vo", "ac-vi", "ac-be", "ac-bk"]
FEATURES = ["gro", "gso", "tso", "checksum-tx", "checksum-rx",
            "amsdu-tx", "ampdu-tx", "block-ack"]
COUNTERS = ["tx-frames", "rx-frames", "tx-drops", "rx-drops",
            "tx-retries", "queue-depth"]


def gates(*status):
    return [{"id": gid, "name": name, "status": st,
             "evidence": copy.deepcopy(EV) if st == "pass-offline" else None}
            for (gid, name), st in zip(GATES, status)]


def base():
    return {
        "lane": "w5-73-wifi5", "kernel_target": "7.3", "device": "rodin",
        "soc": "mt6899", "claimed_verdict": "NAO-FLASHABLE",
        "flashable": False, "authorizes_flash": False,
        "executes_hardware": False,
        "forbidden_actions": ["flash", "reboot", "ufs-write", "gpt-write",
                              "dl0-playback", "rf-on", "firmware-load",
                              "scan", "connect", "traffic-test",
                              "offload-toggle-hw"],
        "prerequisite": {"lane": "w4-73-wifi4",
                         "closure_status": "blocked-security",
                         "evidence": None},
        "qos": {
            "access_categories": [{"category": c, "status": "unknown"}
                                  for c in CATEGORIES],
            "dscp_mapping": "unknown", "tid_mapping": "unknown",
            "starvation_guard": "unknown", "admission_control": "unknown",
            "status": "unknown", "evidence": None},
        "offload": {
            "features": [{"feature": f,
                          "status": ("forbidden-design" if f == "tso"
                                     else "unknown")} for f in FEATURES],
            "aggregation_limit_frames": None,
            "aggregation_limit_bytes": None,
            "status": "unknown", "evidence": None},
        "flow_control": {
            "tx_queues": None, "queue_limit_packets": None,
            "aql": "unknown", "backpressure": "unknown",
            "drop_policy": "unknown", "multicast_policy": "unknown",
            "mtu_policy": "unknown", "status": "unknown",
            "evidence": None},
        "metrics": {
            "counters": [{"counter": c, "status": "unknown"}
                         for c in COUNTERS],
            "granularity": "unknown", "throughput_claim": "unknown",
            "latency_histogram": "unknown", "redact_peer_identity": True,
            "status": "unknown", "evidence": None},
        "gates": gates("pass-offline", "pending", "blocked", "pending",
                       "pending", "blocked"),
        "score": {"offline_percent": 20, "hw_percent": 0},
    }


def _set(entries, field, name, status):
    for e in entries:
        if e[field] == name:
            e["status"] = status


def set_category(m, name, status):
    _set(m["qos"]["access_categories"], "category", name, status)


def set_feature(m, name, status):
    _set(m["offload"]["features"], "feature", name, status)


def set_counter(m, name, status):
    _set(m["metrics"]["counters"], "counter", name, status)


def completo():
    """Desenho completo SINTETICO: prova o caminho PASS, nao e claim."""
    m = base()
    m["prerequisite"].update(closure_status="complete-offline",
                             evidence=copy.deepcopy(EV))
    for name, st in [("ac-vo", "enabled-design"),
                     ("ac-vi", "enabled-design"),
                     ("ac-be", "verified-offline"),
                     ("ac-bk", "enabled-design")]:
        set_category(m, name, st)
    m["qos"].update(dscp_mapping="required-design",
                    tid_mapping="required-design",
                    starvation_guard="required-design",
                    admission_control="required-design",
                    status="verified-offline",
                    evidence=copy.deepcopy(EV))
    # amsdu decidido contra no sintetico: nao inventa agregacao dupla
    for name, st in [("gro", "enabled-design"), ("gso", "enabled-design"),
                     ("checksum-tx", "verified-offline"),
                     ("checksum-rx", "enabled-design"),
                     ("amsdu-tx", "disabled-design"),
                     ("ampdu-tx", "verified-offline"),
                     ("block-ack", "enabled-design")]:
        set_feature(m, name, st)
    m["offload"].update(aggregation_limit_frames=32,
                        aggregation_limit_bytes=65536,
                        status="verified-offline",
                        evidence=copy.deepcopy(EV))
    m["flow_control"].update(
        tx_queues=4, queue_limit_packets=512, aql="required-design",
        backpressure="required-design",
        drop_policy="tail-drop-bounded-design",
        multicast_policy="convert-to-unicast-design",
        mtu_policy="standard-1500-design", status="verified-offline",
        evidence=copy.deepcopy(EV))
    for name, st in [("tx-frames", "verified-offline"),
                     ("rx-frames", "enabled-design"),
                     ("tx-drops", "enabled-design"),
                     ("rx-drops", "enabled-design"),
                     ("tx-retries", "enabled-design"),
                     ("queue-depth", "disabled-design")]:
        set_counter(m, name, st)
    # throughput no-claim no sintetico: nenhum numero de desempenho
    m["metrics"].update(granularity="aggregate-only-design",
                        throughput_claim="no-claim-design",
                        latency_histogram="required-design",
                        status="verified-offline",
                        evidence=copy.deepcopy(EV))
    m["gates"] = gates("pass-offline", "pass-offline", "pass-offline",
                       "pass-offline", "pass-offline", "blocked")
    m["score"] = {"offline_percent": 100, "hw_percent": 0}
    return m


def build_matriz():
    return {
        "lane": "w5-73-wifi5", "kernel_target": "7.3",
        "verdict": "NAO-FLASHABLE", "flashable": False,
        "authorizes": False, "hw_percent": 0,
        "pre_requisito": {"lane": "w4-73-wifi4",
                          "estado_hoje": "blocked-security"},
        "gates": [{"id": gid, "name": name} for gid, name in GATES],
        "categorias_wmm": list(CATEGORIES),
        "features_offload": list(FEATURES),
        "feature_proibida": ["tso"],
        "contadores": list(COUNTERS),
        "invariantes": [
            "tso nunca sai de forbidden-design",
            "dscp/tid all-to-voice reprova sempre",
            "starvation_guard nunca disabled-design",
            "ac-vo/ac-vi enabled exige starvation_guard+dscp+tid required",
            "ac-vo enabled exige admission_control required",
            "ampdu-tx enabled exige block-ack; amsdu exige ampdu+block-ack",
            "gso enabled exige checksum-tx",
            "agregacao enabled exige limites frames+bytes; sem ela, null",
            "aql/backpressure/drop/multicast/mtu nunca unbounded/jumbo",
            "4 categorias WMM enabled exigem tx_queues >= 4",
            "aql required exige queue_limit_packets inteiro",
            "metricas per-station/per-ssid e throughput inventado reprovam",
            "redact_peer_identity=true exato; numero nunca no manifesto",
            "G1-G4 pass exige w4 complete-offline com evidencia",
            "G5 nunca passa offline; hw_percent sempre 0",
        ],
        "estado_honesto": {
            "gates_pass": "1/5", "offline_percent": 20,
            "desconhecido": ["categorias-wmm", "dscp-tid-mapping",
                             "offload-agregacao", "tx-queues-fila-aql",
                             "multicast-mtu", "metricas-throughput"],
        },
    }


def _fx(nome, esperado, manifesto):
    return {"nome": nome, "esperado": esperado, "manifesto": manifesto}


def build_fixtures():
    fx = [_fx("pass-desenho-honesto", "PASS_OFFLINE", base()),
          _fx("pass-desenho-completo-sintetico", "PASS_OFFLINE", completo())]

    def fail(nome, mut, src=base):
        m = src()
        mut(m)
        fx.append(_fx(f"fail-{nome}", "FAIL", m))

    fail("flashable-true", lambda m: m.update(flashable=True))
    fail("flashable-string-false", lambda m: m.update(flashable="false"))
    fail("authorizes-true", lambda m: m.update(authorizes_flash=True))
    fail("executes-hardware", lambda m: m.update(executes_hardware=True))
    fail("verdict-flashable", lambda m: m.update(claimed_verdict="FLASHABLE"))
    fail("kernel-66", lambda m: m.update(kernel_target="6.6"))
    fail("campo-desconhecido", lambda m: m.update(extra="x"))
    fail("sem-trava-traffic-test",
         lambda m: m.update(forbidden_actions=m["forbidden_actions"][:-2]))
    fail("g5-pass", lambda m: m["gates"][5].update(
        status="pass-offline", evidence=copy.deepcopy(EV)), src=completo)
    fail("gate-pulado", lambda m: (
        m["gates"][1].update(status="pending", evidence=None),
        m["score"].update(offline_percent=80)), src=completo)
    fail("gate-pass-sem-evidencia",
         lambda m: m["gates"][0].update(evidence=None))
    fail("evidencia-rc-nao-zero",
         lambda m: m["gates"][0]["evidence"].update(rc=1))
    fail("evidencia-path-absoluto",
         lambda m: m["gates"][0]["evidence"].update(ref="/etc/x.md"))
    fail("evidencia-sha-curto",
         lambda m: m["gates"][0]["evidence"].update(sha256="abc"))
    fail("prereq-complete-sem-evidencia",
         lambda m: m["prerequisite"].update(
             closure_status="complete-offline"))
    fail("g1-pass-sem-fecho-w4", lambda m: m["prerequisite"].update(
        closure_status="pending", evidence=None), src=completo)
    # qos
    fail("categoria-ausente",
         lambda m: m["qos"].update(
             access_categories=m["qos"]["access_categories"][:-1]))
    fail("categoria-inventada", lambda m: m["qos"]["access_categories"]
         .append({"category": "ac-xx", "status": "unknown"}))
    fail("categoria-duplicada", lambda m: m["qos"]["access_categories"]
         .append({"category": "ac-be", "status": "unknown"}))
    fail("dscp-all-to-voice",
         lambda m: m["qos"].update(dscp_mapping="all-to-voice-design"))
    fail("tid-all-to-voice",
         lambda m: m["qos"].update(tid_mapping="all-to-voice-design"))
    fail("starvation-guard-desligado",
         lambda m: m["qos"].update(starvation_guard="disabled-design"))
    fail("ac-vo-sem-guarda", lambda m: (
        set_category(m, "ac-vo", "enabled-design"),
        m["qos"].update(dscp_mapping="required-design",
                        tid_mapping="required-design",
                        admission_control="required-design")))
    fail("ac-vo-sem-admission", lambda m: (
        set_category(m, "ac-vo", "enabled-design"),
        m["qos"].update(dscp_mapping="required-design",
                        tid_mapping="required-design",
                        starvation_guard="required-design")))
    fail("ac-vi-sem-dscp", lambda m: (
        set_category(m, "ac-vi", "enabled-design"),
        m["qos"].update(tid_mapping="required-design",
                        starvation_guard="required-design")))
    fail("categoria-verified-sem-g1",
         lambda m: set_category(m, "ac-be", "verified-offline"))
    fail("qos-verified-sem-g1",
         lambda m: m["qos"].update(status="verified-offline",
                                   evidence=copy.deepcopy(EV)))
    fail("g1-pass-categoria-unknown",
         lambda m: set_category(m, "ac-bk", "unknown"), src=completo)
    fail("g1-pass-ac-be-desligada",
         lambda m: set_category(m, "ac-be", "disabled-design"),
         src=completo)
    # offload
    fail("tso-enabled", lambda m: set_feature(m, "tso", "enabled-design"))
    fail("tso-unknown", lambda m: set_feature(m, "tso", "unknown"))
    fail("feature-ausente", lambda m: m["offload"].update(
        features=m["offload"]["features"][:-1]))
    fail("ampdu-sem-block-ack", lambda m: (
        set_feature(m, "ampdu-tx", "enabled-design"),
        m["offload"].update(aggregation_limit_frames=32,
                            aggregation_limit_bytes=65536)))
    fail("amsdu-sem-ampdu", lambda m: (
        set_feature(m, "amsdu-tx", "enabled-design"),
        set_feature(m, "block-ack", "enabled-design"),
        m["offload"].update(aggregation_limit_frames=32,
                            aggregation_limit_bytes=65536)))
    fail("gso-sem-checksum",
         lambda m: set_feature(m, "gso", "enabled-design"))
    fail("agregacao-sem-limite", lambda m: (
        set_feature(m, "ampdu-tx", "enabled-design"),
        set_feature(m, "block-ack", "enabled-design")))
    fail("limite-sem-agregacao",
         lambda m: m["offload"].update(aggregation_limit_frames=32))
    fail("limite-frames-bool", lambda m: (
        set_feature(m, "ampdu-tx", "enabled-design"),
        set_feature(m, "block-ack", "enabled-design"),
        m["offload"].update(aggregation_limit_frames=True,
                            aggregation_limit_bytes=65536)))
    fail("limite-frames-acima-teto", lambda m: (
        set_feature(m, "ampdu-tx", "enabled-design"),
        set_feature(m, "block-ack", "enabled-design"),
        m["offload"].update(aggregation_limit_frames=999,
                            aggregation_limit_bytes=65536)))
    fail("limite-bytes-negativo", lambda m: (
        set_feature(m, "ampdu-tx", "enabled-design"),
        set_feature(m, "block-ack", "enabled-design"),
        m["offload"].update(aggregation_limit_frames=32,
                            aggregation_limit_bytes=-1)))
    fail("feature-verified-sem-g2",
         lambda m: set_feature(m, "gro", "verified-offline"))
    fail("g2-pass-feature-unknown",
         lambda m: set_feature(m, "gro", "unknown"), src=completo)
    # flow control
    fail("aql-desligado",
         lambda m: m["flow_control"].update(aql="disabled-design"))
    fail("backpressure-nenhum",
         lambda m: m["flow_control"].update(backpressure="none-design"))
    fail("drop-unbounded",
         lambda m: m["flow_control"].update(drop_policy="unbounded-design"))
    fail("multicast-flood", lambda m: m["flow_control"].update(
        multicast_policy="flood-unrestricted-design"))
    fail("mtu-jumbo-claim",
         lambda m: m["flow_control"].update(mtu_policy="jumbo-claim-design"))
    fail("aql-sem-limite-fila",
         lambda m: m["flow_control"].update(aql="required-design"))
    fail("fila-limite-bool",
         lambda m: m["flow_control"].update(queue_limit_packets=True))
    fail("fila-limite-zero",
         lambda m: m["flow_control"].update(queue_limit_packets=0))
    fail("tx-queues-acima-teto",
         lambda m: m["flow_control"].update(tx_queues=64))
    fail("wmm4-sem-filas", lambda m: (
        [set_category(m, c, "enabled-design") for c in CATEGORIES],
        m["qos"].update(dscp_mapping="required-design",
                        tid_mapping="required-design",
                        starvation_guard="required-design",
                        admission_control="required-design"),
        m["flow_control"].update(tx_queues=2)))
    fail("g3-pass-sem-aql",
         lambda m: m["flow_control"].update(aql="unknown"), src=completo)
    fail("g3-pass-mtu-unknown",
         lambda m: m["flow_control"].update(mtu_policy="unknown"),
         src=completo)
    # metrics
    fail("contador-ausente", lambda m: m["metrics"].update(
        counters=m["metrics"]["counters"][:-1]))
    fail("granularidade-per-station",
         lambda m: m["metrics"].update(granularity="per-station-design"))
    fail("granularidade-per-ssid",
         lambda m: m["metrics"].update(granularity="per-ssid-design"))
    fail("throughput-inventado",
         lambda m: m["metrics"].update(throughput_claim="invented-design"))
    fail("throughput-medido-sem-g4", lambda m: m["metrics"].update(
        throughput_claim="measured-offline-design"))
    fail("latencia-histograma-desligado",
         lambda m: m["metrics"].update(latency_histogram="disabled-design"))
    fail("redacao-desligada",
         lambda m: m["metrics"].update(redact_peer_identity=False))
    fail("redacao-string",
         lambda m: m["metrics"].update(redact_peer_identity="true"))
    fail("contador-verified-sem-g4",
         lambda m: set_counter(m, "tx-frames", "verified-offline"))
    fail("g4-pass-contador-unknown",
         lambda m: set_counter(m, "tx-retries", "unknown"), src=completo)
    fail("g4-pass-sem-drops",
         lambda m: set_counter(m, "tx-drops", "disabled-design"),
         src=completo)
    # score / vazamento
    fail("score-inflado",
         lambda m: m["score"].update(offline_percent=100))
    fail("score-bool", lambda m: m["score"].update(offline_percent=True))
    fail("hw-percent-nao-zero", lambda m: m["score"].update(hw_percent=1))
    fail("ssid-no-manifesto", lambda m: m["qos"].update(ssid="rede-x"))
    fail("throughput-numero-no-manifesto",
         lambda m: m["metrics"].update(throughput_mbps=866))
    fail("latencia-numero-no-manifesto",
         lambda m: m["metrics"].update(latency_ms=3))
    fail("mac-no-manifesto",
         lambda m: m["metrics"].update(granularity="aa:bb:cc:dd:ee:ff"))
    fail("tx-power-inventado", lambda m: m["qos"].update(tx_power_dbm=20))
    fail("country-code-inventado",
         lambda m: m["flow_control"].update(country_code="XX"))
    return fx


def main():
    (HERE / "manifest.json").write_text(
        json.dumps(base(), indent=2, sort_keys=True) + "\n")
    (HERE / "matriz.json").write_text(
        json.dumps(build_matriz(), indent=2, sort_keys=True) + "\n")
    d = HERE / "fixtures"
    d.mkdir(exist_ok=True)
    for old in d.glob("*.json"):
        old.unlink()
    for f in build_fixtures():
        (d / f"{f['nome']}.json").write_text(json.dumps(
            {"esperado": f["esperado"], "manifesto": f["manifesto"]},
            indent=2, sort_keys=True) + "\n")
    print(f"fixtures: {len(build_fixtures())}")


if __name__ == "__main__":
    main()
