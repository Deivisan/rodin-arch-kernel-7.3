"""Testes w3-73-net3: plano de controle de rede, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w3-73-net3"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("checker")
matrix = _load("matrix")


def _pass_manifest():
    return json.loads((LANE / "fixtures/pass-desenho-honesto.json")
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 12
    passes = 0
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            passes += 1
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name
    assert passes >= 3


def test_allowlist_e_proibidas_disjuntas():
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    for op in ("ip_rule_add", "nft_flush", "bpf_load", "vpn_start",
               "tether_enable", "set_dns"):
        assert op in matrix.FORBIDDEN_OPS
    assert len(matrix.DOMAINS) == 8


def test_flags_bool_exato_e_verdict():
    for flag in ("flashable", "authorizes_flash", "authorizes_write",
                 "authorizes_network_change", "executes_hardware"):
        for bad in (True, 0, "", None):
            m = _pass_manifest()
            m[flag] = bad
            assert checker.check(m), (flag, bad)
    m = _pass_manifest()
    m["verdict"] = "FLASHABLE"
    assert checker.check(m)


def test_hw_zero_e_design_derivado():
    for bad in (1, 100, False, "0"):
        m = _pass_manifest()
        m["hw_percent"] = bad
        assert checker.check(m), bad
    m = _pass_manifest()
    m["design_percent"] += 1
    assert checker.check(m)


def test_dominios_completos_e_honestos():
    m = _pass_manifest()
    m["domains"] = m["domains"][:-1]
    assert checker.check(m)
    m = _pass_manifest()
    m["domains"][0]["state"] = "unknown"
    assert checker.check(m)
    m = _pass_manifest()
    m["domains"][2]["blocker"] = None
    assert checker.check(m)


def test_audita_absent_e_contradicao():
    m = _pass_manifest()
    m["operations"].append({"op": "audit_tether_offload",
                            "target": "offload:usb", "mode": "ro"})
    assert checker.check(m)


def test_priority_unica_e_faixa():
    m = _pass_manifest()
    m["operations"].append({"op": "audit_policy_rule",
                            "target": "rule:main", "mode": "ro",
                            "priority": 12000})
    assert checker.check(m)
    for bad in (0, 32766, True, "12000"):
        m = _pass_manifest()
        m["operations"][0]["priority"] = bad
        assert checker.check(m), bad


def test_fwmark_mask_consistentes():
    for mark, mask in ((0x1FFFF, 0xFFFF0000), (0x10000, 0),
                       (True, 0xFFFF0000), (0x10000, -1)):
        m = _pass_manifest()
        m["operations"][0].update(fwmark=mark, mask=mask)
        assert checker.check(m), (mark, mask)
    m = _pass_manifest()
    del m["operations"][0]["mask"]
    assert checker.check(m)


def test_numericos_so_no_lugar_e_na_faixa():
    m = _pass_manifest()
    m["operations"][2]["mtu"] = 1400  # dns nao tem mtu
    assert checker.check(m)
    m = _pass_manifest()
    m["operations"][1]["count"] = -1
    assert checker.check(m)
    m = _pass_manifest()
    m["operations"].append({"op": "audit_vpn_tun", "target": "tun:clat",
                            "mode": "ro", "mtu": 9000})
    assert checker.check(m)


def test_alvo_allowlist_por_op():
    for target in ("rule:custom", "chain:inet-forward", "rule:*",
                   "../rule:vpn", "rule:vpn;id"):
        m = _pass_manifest()
        m["operations"][0]["target"] = target
        assert checker.check(m), target


def test_chave_proibida_em_profundidade():
    for key in ("dns_server", "uid", "gateway", "cidr", "apn", "imsi"):
        m = _pass_manifest()
        m["operations"][0][key] = "x"
        assert checker.check(m), key
    m = _pass_manifest()
    m["gates"][0]["evidence"]["hostname"] = "x"
    assert checker.check(m)


def test_endereco_embutido_em_string():
    for target in ("rule:10.0.0.1", "rule:aa:bb:cc:dd:ee:ff"):
        m = _pass_manifest()
        m["operations"][0]["target"] = target
        assert checker.check(m), target


def test_gates_sequenciais_e_g4_nunca():
    m = _pass_manifest()
    m["gates"][3].update(state="pass", evidence={
        "path": "docs/swarm/w3-73-net3.md", "sha256": "a" * 64, "rc": 0})
    assert checker.check(m)  # pulou G2 blocked
    m = _pass_manifest()
    for gate in m["gates"]:
        gate.update(state="pass", evidence={
            "path": "docs/swarm/w3-73-net3.md",
            "sha256": "a" * 64, "rc": 0})
    assert checker.check(m)  # G4 hardware em lane offline


def test_evidencia_de_gate_pass():
    for patch in ({"sha256": "abc"}, {"path": "/etc/passwd"},
                  {"path": "../fora"}, {"rc": 1}, {"rc": False}):
        m = _pass_manifest()
        m["gates"][0]["evidence"].update(patch)
        assert checker.check(m), patch
    m = _pass_manifest()
    m["gates"][2]["evidence"] = {"path": "x", "sha256": "a" * 64, "rc": 0}
    assert checker.check(m)  # blocked com evidencia


def test_fail_closed_tipos_e_ausencias():
    for bad in (None, [], {}, {"schema": "w3-73-net3/v1"}, "x", 0):
        assert checker.check(bad), bad
    m = _pass_manifest()
    del m["operations"]
    assert checker.check(m)


def test_checker_nao_executa_nada():
    src = (LANE / "checker.py").read_text(encoding="utf-8")
    for banned in ("import subprocess", "import socket", "os.system",
                   "Popen", "import urllib", "import requests"):
        assert banned not in src, banned


def test_cli_pass_fail_e_ilegivel(tmp_path):
    ok = _pass_manifest()
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(ok), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    run = lambda p: subprocess.run(  # noqa: E731
        [sys.executable, str(LANE / "checker.py"), str(p)],
        capture_output=True, text=True)
    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    ok = copy.deepcopy(ok)
    ok["authorizes_network_change"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable_e_escopo():
    doc = (ROOT / "docs/swarm/w3-73-net3.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    for term in ("netd", "fwmark", "CLAT", "w1-73-net"):
        assert term in doc, term
