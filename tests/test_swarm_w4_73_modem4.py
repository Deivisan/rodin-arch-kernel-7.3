"""Testes w4-73-modem4: comparativo baseline x candidate, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w4-73-modem4"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("modem4_checker")
matrix = _load("modem4_matrix")


def _pass_manifest():
    case = json.loads((LANE / "fixtures/pass-comparativo-completo.json")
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
    assert not (matrix.ALLOWED_ON_REGRESSION & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_ON_PASS & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_INCLUDE & matrix.FORBIDDEN_INCLUDE)
    assert set(matrix.STATE_RANK) == set(matrix.FINAL_STATES)
    assert matrix.STATE_RANK["ready"] > matrix.STATE_RANK["halted"]
    assert matrix.ROLES == ("baseline", "candidate")
    assert matrix.MAX_EXCEPTION_DELTA_CEIL <= 4
    assert matrix.MAX_READY_RATIO_DROP_CEIL_PERMILLE <= 200


def test_mutacoes_criticas_falham():
    base = _pass_manifest()
    assert checker.check(copy.deepcopy(base)) == []
    muts = []
    # Regressao real com veredito maquiado de pass.
    m = copy.deepcopy(base); m["snapshots"][1]["exception_count"] = 9
    muts.append(m)
    m = copy.deepcopy(base); m["snapshots"][1]["halted_samples"] = 1
    muts.append(m)
    m = copy.deepcopy(base)
    m["snapshots"][1].update(final_state="off", ready_samples=27)
    muts.append(m)
    # Incomparavel / incoerente.
    m = copy.deepcopy(base); m["snapshots"][1]["sample_count"] = 29
    muts.append(m)
    m = copy.deepcopy(base); m["snapshots"][1]["ready_samples"] = 99
    muts.append(m)
    # Gate furado / auto-acao.
    m = copy.deepcopy(base); m["tolerances"]["max_exception_delta"] = 99
    muts.append(m)
    m = copy.deepcopy(base); m["verdict"]["auto_action"] = "auto_reset"
    muts.append(m)
    m = copy.deepcopy(base); m["authorizes_power"] = 0; muts.append(m)
    m = copy.deepcopy(base); m["retention"]["include_raw"] = True
    muts.append(m)
    for m in muts:
        assert checker.check(m), m


def test_regressao_declarada_passa_e_limite_exato():
    # Delta exatamente na tolerancia nao e regressao; +1 e.
    m = _pass_manifest()
    m["snapshots"][1]["exception_count"] = (
        m["snapshots"][0]["exception_count"]
        + m["tolerances"]["max_exception_delta"])
    assert checker.check(m) == []
    m["snapshots"][1]["exception_count"] += 1
    assert checker.check(m)  # declarado pass, calculado regression
    m["verdict"]["declared_outcome"] = "regression"
    assert checker.check(m) == []


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w4-73-modem4/v1"})
    m = _pass_manifest(); m["snapshots"] = {"role": "baseline"}
    assert checker.check(m)
    m = _pass_manifest(); m["comparison"]["min_samples_each"] = True
    assert checker.check(m)
    m = _pass_manifest(); del m["verdict"]
    assert checker.check(m)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    run = lambda p: subprocess.run(  # noqa: E731
        [sys.executable, str(LANE / "modem4_checker.py"), str(p)],
        capture_output=True, text=True)
    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    m = _pass_manifest(); m["flashable"] = True
    good.write_text(json.dumps(m), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w4-73-modem4.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "w3-73-modem3" in doc and "w1-73-modem" in doc
    assert "baseline" in doc and "regress" in doc.lower()
