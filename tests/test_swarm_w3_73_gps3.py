"""Testes w3-73-gps3: GNSS w3 fail-closed, NAO-FLASHABLE."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w3-73-gps3"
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
    passes = [p for p in FIXTURES if p.name.startswith("pass-")]
    assert len(passes) >= 3
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_sagradas_privacidade_e_w3():
    for part in ("nvram", "nvdata", "nvcfg", "protect1", "protect2",
                 "sec1", "proinfo", "frp", "persist"):
        assert part in matrix.SACRED_PARTITIONS
    for op in ("write", "gnss_start", "inject_location", "nmea_read",
               "supl_connect", "agps_download", "enable_location",
               "lna_on", "tcxo_on", "clk_enable", "regulator_enable",
               "set_gps_property", "firmware_load"):
        assert op in matrix.FORBIDDEN_OPS
    for key in ("latitude", "longitude", "nmea", "ephemeris",
                "supl_server", "imsi", "pseudorange"):
        assert key in matrix.FORBIDDEN_KEYS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    assert matrix.SCHEMA == "w3-73-gps3/v1"


def test_fail_closed_tipos_e_ausencias():
    for bad in (None, [], {}, {"schema": "w3-73-gps3/v1"}, "x", 0):
        assert checker.check(bad)


def test_flags_bool_exato():
    ok = json.loads((LANE / "fixtures/pass-hash-nvram-duplo.json")
                    .read_text(encoding="utf-8"))["manifest"]
    for flag in checker.FLAGS:
        for bad in (True, 0, "", None):
            m = dict(ok, **{flag: bad})
            assert checker.check(m), (flag, bad)


def test_limite_operacoes_e_duplicata():
    ok = json.loads((LANE / "fixtures/pass-hash-nvram-duplo.json")
                    .read_text(encoding="utf-8"))["manifest"]
    m = dict(ok, operations=ok["operations"] * 20)
    assert checker.check(m)


def test_cli_pass_fail_ilegivel_e_grande(tmp_path):
    ok = json.loads((LANE / "fixtures/pass-hal-power-firmware.json")
                    .read_text(encoding="utf-8"))["manifest"]
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(ok), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    big = tmp_path / "big.json"
    big.write_text(json.dumps(dict(ok, operations=ok["operations"]))
                   + " " * 70000, encoding="utf-8")

    def run(p):
        return subprocess.run(
            [sys.executable, str(LANE / "checker.py"), str(p)],
            capture_output=True, text=True)
    assert run(good).returncode == 0
    assert "NAO-FLASHABLE" in run(good).stdout
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    assert run(big).returncode == 1
    ok["authorizes_location"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w3-73-gps3.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    for term in ("nvram", "connsys", "supl", "lna"):
        assert term in doc.lower()
