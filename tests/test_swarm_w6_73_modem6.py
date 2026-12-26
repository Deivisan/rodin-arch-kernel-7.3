"""Testes w6-73-modem6: arbitragem de propostas, fail-closed."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-modem6"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("modem6_checker")
matrix = _load("modem6_matrix")


def _pass(name="pass-completo"):
    case = json.loads((LANE / "fixtures" / f"{name}.json")
                      .read_text(encoding="utf-8"))
    return case["manifest"]


def test_fixtures_quantidade_e_veredito():
    assert len(FIXTURES) >= 24
    fails = [p for p in FIXTURES if p.name.startswith("fail-")]
    assert len(fails) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        assert (errs == []) == (case["expect"] == "pass"), (path.name, errs)


def test_matriz_sem_sobreposicao_perigosa():
    assert not (set(matrix.RESOURCE_ACCESS) & matrix.FORBIDDEN_RESOURCES)
    assert not (matrix.ALLOWED_POLICY & matrix.FORBIDDEN_POLICY)
    assert not (matrix.ALLOWED_PREEMPTION & matrix.FORBIDDEN_PREEMPTION)
    assert not (matrix.ALLOWED_ON_CONFLICT & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_ON_DEADLOCK & matrix.FORBIDDEN_ACTIONS)
    assert not (matrix.ALLOWED_INCLUDE & matrix.FORBIDDEN_INCLUDE)
    for res in matrix.SACRED_RESOURCES:
        assert matrix.RESOURCE_ACCESS[res] == {"shared_read"}
    for accesses in matrix.RESOURCE_ACCESS.values():
        assert not (accesses & matrix.FORBIDDEN_ACCESS)


def test_shared_shared_coexiste_exclusivo_nao():
    m = _pass("pass-minimo")  # dois shared no mesmo recurso sagrado
    assert checker.check(m) == []
    m["proposals"][0]["resource"] = "md_state"
    m["proposals"][1]["resource"] = "md_state"
    m["proposals"][1]["access"] = "exclusive_read"
    assert checker.check(m)


def test_exclusivo_tocando_na_fronteira_passa():
    m = _pass("pass-exclusivo-sequencial")  # fim == inicio seguinte
    assert checker.check(m) == []
    m["proposals"][1]["start_offset_s"] -= 1  # 1s de sobreposicao
    m["proposals"][1]["wait_for"] = []
    assert checker.check(m)


def test_cooldown_limite_exato_passa_um_segundo_antes_falha():
    m = _pass("pass-cooldown-limite")
    assert checker.check(m) == []
    m["proposals"][1]["start_offset_s"] -= 1
    assert checker.check(m)


def test_deadlock_e_cadeia_profunda_falham():
    m = _pass()
    a, b = m["proposals"][0], m["proposals"][1]
    a["wait_for"], b["wait_for"] = [b["proposal_id"]], [a["proposal_id"]]
    assert checker.check(m)


def test_ultrapassagem_so_com_prioridade_e_aging():
    m = _pass("pass-prioridade-aging")
    assert checker.check(m) == []
    sem_aging = copy.deepcopy(m)
    sem_aging["arbitration"]["aging_enabled"] = False
    assert checker.check(sem_aging)
    sem_prioridade = copy.deepcopy(m)
    sem_prioridade["proposals"][1]["priority"] = 5  # igual a vitima
    assert checker.check(sem_prioridade)
    fifo = copy.deepcopy(m)
    fifo["arbitration"].update(policy="fair_fifo", aging_enabled=False)
    assert checker.check(fifo)


def test_espera_no_limite_passa_acima_falha():
    m = _pass()
    espera = max(p["start_offset_s"] - p["arrival_offset_s"]
                 for p in m["proposals"])
    m["arbitration"]["max_wait_s"] = espera
    assert checker.check(m) == []
    m["arbitration"]["max_wait_s"] = espera - 1
    assert checker.check(m)


def test_concorrencia_pico_calculado_nao_declarado():
    m = _pass()
    m["arbitration"]["max_concurrent"] = 1  # pico real e 2
    assert checker.check(m)
    m["arbitration"]["max_concurrent"] = 2
    assert checker.check(m) == []


def test_quota_por_lane_e_monopolio():
    m = _pass()
    for p in m["proposals"][2:]:
        p["source_lane"] = "w1-73-modem"
    assert checker.check(m)  # 3 de w1 acima de max_per_lane=2
    m["arbitration"]["max_per_lane"] = 3
    assert checker.check(m) == []


def test_nvram_sagrada_curta_e_compartilhada():
    m = _pass()
    m["proposals"][0]["duration_s"] = matrix.SHORT_WINDOW_MAX_S
    assert checker.check(m) == []
    m["proposals"][0]["duration_s"] = matrix.SHORT_WINDOW_MAX_S + 1
    assert checker.check(m)


def test_tipos_e_ausencias_fail_closed():
    for bad in (None, [], "x", 0, True):
        assert checker.check(bad)
    m = _pass(); del m["arbitration"]
    assert checker.check(m)
    m = _pass(); m["proposals"] = {}
    assert checker.check(m)
    m = _pass(); m["proposals"][0] = None
    assert checker.check(m)
    m = _pass(); m["authorizes_reset"] = "false"
    assert checker.check(m)
    m = _pass(); m["disposition"]["max_auto_resets"] = 1
    assert checker.check(m)


def test_chave_identidade_em_qualquer_profundidade():
    m = _pass()
    m["retention"]["include"] = ["schedule", "arbitration"]
    m["arbitration"]["nested"] = {"imei": "x"}
    assert checker.check(m)


def test_cli_pass_fail_ilegivel(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_pass()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    m = _pass(); m["flashable"] = True
    bad.write_text(json.dumps(m), encoding="utf-8")
    broken = tmp_path / "broken.json"
    broken.write_text("{nao-json", encoding="utf-8")
    cli = [sys.executable, str(LANE / "modem6_checker.py")]
    assert subprocess.run(cli + [str(good)]).returncode == 0
    assert subprocess.run(cli + [str(bad)]).returncode == 1
    assert subprocess.run(cli + [str(broken)]).returncode == 2
    assert subprocess.run(cli + [str(tmp_path / "ausente.json")]
                          ).returncode == 2
    assert subprocess.run(cli).returncode == 2
