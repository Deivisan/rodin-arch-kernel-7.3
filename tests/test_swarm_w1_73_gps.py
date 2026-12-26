"""Testes w1-73-gps: GNSS/connsys + NVRAM sagrada, fail-closed."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-gps"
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


def test_sagradas_e_privacidade():
    for part in ("nvram", "nvdata", "nvcfg", "protect1", "protect2",
                 "sec1", "proinfo"):
        assert part in matrix.SACRED_PARTITIONS
    for op in ("write", "gnss_start", "inject_location", "nmea_read"):
        assert op in matrix.FORBIDDEN_OPS
    for key in ("latitude", "longitude", "nmea", "ephemeris"):
        assert key in matrix.FORBIDDEN_KEYS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w1-73-gps/v1"})


def test_cli_pass_fail_e_ilegivel(tmp_path):
    ok = json.loads((LANE / "fixtures/pass-hash-nvram-duplo.json")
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
    ok["authorizes_rf"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w1-73-gps.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "nvram" in doc.lower() and "connsys" in doc.lower()
