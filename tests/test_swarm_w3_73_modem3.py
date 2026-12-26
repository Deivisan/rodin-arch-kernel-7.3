"""Testes w3-73-modem3: janela de observacao, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w3-73-modem3"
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
    case = json.loads((LANE / "fixtures/pass-janela-completa.json")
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
    assert not (matrix.ALLOWED_TRIGGERS & matrix.FORBIDDEN_TRIGGERS)
    assert not (matrix.ALLOWED_INCLUDE & matrix.FORBIDDEN_INCLUDE)
    assert not (set(matrix.COUNTER_POLICY) & matrix.FORBIDDEN_COUNTERS)
    # halted e sumidouro; exception so sai para halted.
    assert not [t for f, t in matrix.ALLOWED_TRANSITIONS if f == "halted"]
    assert {t for f, t in matrix.ALLOWED_TRANSITIONS
            if f == "exception"} == {"halted"}
    for name in ("rf_state_coarse", "sim_state_coarse"):
        _, accesses = matrix.SOURCE_POLICY[name]
        assert accesses == frozenset({"coarse_only"})
    assert "ttyC0" not in matrix.SOURCE_POLICY


def test_mutacoes_criticas_falham():
    base = _pass_manifest()
    assert checker.check(copy.deepcopy(base)) == []
    muts = []
    m = copy.deepcopy(base); m["window"]["max_samples"] = 999; muts.append(m)
    m = copy.deepcopy(base)
    m["transitions"].append({"from_state": "halted", "to_state": "booting",
                             "trigger": "observed_poll"}); muts.append(m)
    m = copy.deepcopy(base); m["thresholds"]["wake_lock"] = True; muts.append(m)
    m = copy.deepcopy(base); m["authorizes_power"] = 0; muts.append(m)
    m = copy.deepcopy(base); m["counters"][0]["reset_on_read"] = True
    muts.append(m)
    m = copy.deepcopy(base); m["report"]["timestamp_mode"] = "wall_clock"
    muts.append(m)
    m = copy.deepcopy(base); m["sources"][2]["access"] = "status_only"
    muts.append(m)
    for m in muts:
        assert checker.check(m), m


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w3-73-modem3/v1"})
    m = _pass_manifest(); m["window"]["duration_s"] = True
    assert checker.check(m)
    m = _pass_manifest(); m["counters"] = "md_exception_count"
    assert checker.check(m)
    m = _pass_manifest(); del m["transitions"]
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
    doc = (ROOT / "docs/swarm/w3-73-modem3.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "w2-73-modem2" in doc and "w1-73-modem" in doc
    assert "ciclo" in doc.lower() and "wakelock" in doc.lower()
