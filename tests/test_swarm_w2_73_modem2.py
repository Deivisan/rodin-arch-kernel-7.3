"""Testes w2-73-modem2: plano do modem, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w2-73-modem2"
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
    case = json.loads((LANE / "fixtures/pass-plano-completo.json")
                      .read_text(encoding="utf-8"))
    return case["manifest"]


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_matriz_sem_sobreposicao_perigosa():
    assert not (matrix.ALLOWED_ACTIONS & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_COLLECT & matrix.FORBIDDEN_COLLECT)
    assert matrix.PHASE_ORDER == ("inventory", "probe", "hash", "report")
    for name in ("ttyC0", "ttyC1", "ccci_ioctl"):
        _, directions, accesses = matrix.CHANNEL_POLICY[name]
        assert "tx" not in directions and "rw" not in accesses
    assert "nvram" not in matrix.FIRMWARE_COMPONENTS


def test_mutacoes_criticas_falham():
    base = _pass_manifest()
    assert checker.check(copy.deepcopy(base)) == []
    muts = []
    m = copy.deepcopy(base); m["exception_policy"]["max_auto_resets"] = 2; muts.append(m)
    m = copy.deepcopy(base); m["firmware"][1]["version"] = "4.7.0"; muts.append(m)
    m = copy.deepcopy(base); m["phases"] = list(reversed(m["phases"])); muts.append(m)
    m = copy.deepcopy(base); m["authorizes_reset"] = 0; muts.append(m)
    m = copy.deepcopy(base); m["channels"][2]["direction"] = "rx_tx"; muts.append(m)
    m = copy.deepcopy(base); m["exception_policy"]["collect"] = ["raw_logs"]; muts.append(m)
    for m in muts:
        assert checker.check(m), m


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w2-73-modem2/v1"})
    m = _pass_manifest(); m["phases"] = "inventory"
    assert checker.check(m)
    m = _pass_manifest(); m["firmware"][0]["version"] = 3.7
    assert checker.check(m)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    run = lambda p: subprocess.run(  # noqa: E731
        [sys.executable, str(LANE / "checker.py"), str(p)],
        capture_output=True, text=True)
    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    m = _pass_manifest(); m["flashable"] = True
    good.write_text(json.dumps(m), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w2-73-modem2.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "w1-73-modem" in doc  # relacao com a lane anterior explicita
    assert "reset" in doc.lower() and "skew" in doc.lower()
