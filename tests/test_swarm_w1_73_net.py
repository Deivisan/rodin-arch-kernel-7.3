"""Testes w1-73-net: rede CCMNI/WLAN/RNDIS, fail-closed."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-net"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("checker")
matrix = _load("matrix")


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_allowlist_e_proibidas():
    for iface in ("wlan0", "ccmni0", "rndis0", "lo"):
        assert iface in matrix.ALLOWED_INTERFACES
    for op in ("link_up", "iptables", "rfkill_unblock", "set_mac",
               "tcpdump", "firmware_load"):
        assert op in matrix.FORBIDDEN_OPS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    assert "mac_address" in matrix.FORBIDDEN_KEYS
    assert "ssid" in matrix.FORBIDDEN_KEYS


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w1-73-net/v1"})


def test_cli_pass_fail_e_ilegivel(tmp_path):
    ok = json.loads((LANE / "fixtures/pass-ccmni-contadores.json")
                    .read_text(encoding="utf-8"))["manifest"]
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
    ok["authorizes_network_change"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w1-73-net.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "ccmni" in doc.lower() and "conninfra" in doc.lower()
