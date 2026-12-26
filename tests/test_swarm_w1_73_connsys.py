"""Testes w1-73-connsys: CONSYS/WMT/STP, fail-closed, NAO-FLASHABLE."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-connsys"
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


def test_nos_e_proibidas_completas():
    for node in ("/dev/stpwmt", "/dev/wmtWifi", "/dev/stpbt",
                 "/dev/stpgps", "/dev/fm"):
        assert node in matrix.CONNSYS_NODES
    for part in ("nvram", "nvdata", "protect1", "proinfo"):
        assert part in matrix.SACRED_PARTITIONS
    for op in ("power_on", "firmware_load", "wmt_command", "rf_test",
               "set_mac", "efuse_write", "write", "flash"):
        assert op in matrix.FORBIDDEN_OPS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w1-73-connsys/v1"})


def test_identidade_radio_proibida_em_profundidade():
    case = json.loads((LANE / "fixtures/pass-stat-nos-connsys.json")
                      .read_text(encoding="utf-8"))["manifest"]
    case["operations"][0]["nested"] = {"bd_address": "00:11:22:33:44:55"}
    assert checker.check(case)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    ok = json.loads((LANE / "fixtures/pass-hash-firmware-duplo.json")
                    .read_text(encoding="utf-8"))["manifest"]
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(ok), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")

    def run(p):
        return subprocess.run(
            [sys.executable, str(LANE / "checker.py"), str(p)],
            capture_output=True, text=True)

    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    ok["flashable"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w1-73-connsys.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "connsys" in doc.lower() and "wmt" in doc.lower()
