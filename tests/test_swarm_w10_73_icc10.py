"""Testes lane w10-73-icc10: interconnect bandwidth votes (null)."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab/swarm/w10-73-icc10")
spec = importlib.util.spec_from_file_location(
    "icc10_checker", os.path.join(LANE, "icc10_checker.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


def base():
    return load("pass-minimo-votos-null.json")


def test_fixtures_pass():
    paths = glob.glob(os.path.join(LANE, "fixtures/pass-*.json"))
    assert len(paths) >= 3
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            assert mod.check(json.load(fh)) == [], path


def test_fixtures_fail_ao_menos_12():
    paths = glob.glob(os.path.join(LANE, "fixtures/fail-*.json"))
    assert len(paths) >= 12
    for path in paths:
        with open(path, encoding="utf-8") as fh:
            assert mod.check(json.load(fh)), path


def test_vazio_e_nao_objeto():
    assert mod.check({})
    assert mod.check([])
    assert mod.check(None)
    assert mod.check("false")


def test_bool_int_e_string():
    for key, val in [("hw_evidence", False), ("flashable", "false"),
                     ("authorizes", 0), ("its_present", 0)]:
        doc = base(); doc[key] = val
        assert mod.check(doc), (key, val)


def test_voto_null_e_regra_sem_fonte():
    doc = base()
    assert all(p["avg_kbps"] is None and p["peak_kbps"] is None
               for p in doc["paths"])
    assert doc["providers"][0]["capacity_kbps"] is None
    doc["paths"][0].update(avg_kbps=1000, peak_kbps=2000)
    assert mod.check(doc)  # numero sem fonte = invencao


def test_peak_teto_do_avg():
    doc = load("pass-sintetico-com-fonte-agregacao.json")
    doc["paths"][0].update(avg_kbps=500000, peak_kbps=400000)
    assert mod.check(doc)


def test_agregacao_sum_avg_max_peak():
    doc = base(); doc["providers"][0]["aggregation_avg"] = "max"
    assert mod.check(doc)
    doc = base(); doc["providers"][0]["aggregation_peak"] = "sum"
    assert mod.check(doc)


def test_soma_avg_e_peak_vs_capacity():
    doc = load("pass-sintetico-com-fonte-agregacao.json")
    assert mod.check(doc) == []
    doc["providers"][0]["capacity_kbps"] = 600000  # soma avg=700k
    assert mod.check(doc)


def test_enable_exige_voto_vigente():
    doc = base(); doc["operations"].pop(1)  # sem set_bw
    assert mod.check(doc)
    doc = base()
    doc["operations"][1].update(avg_kbps=0, peak_kbps=0)  # release
    assert mod.check(doc)


def test_ciclo_get_put_e_vazamento():
    doc = base(); doc["operations"].pop()  # sem put final
    assert mod.check(doc)
    doc = base(); doc["operations"].insert(1, dict(doc["operations"][0]))
    assert mod.check(doc)  # get duplicado
    doc = base(); doc["operations"].pop(3)  # put enabled
    assert mod.check(doc)


def test_voto_so_do_dono_do_path():
    doc = base(); doc["operations"][0]["consumer"] = "gpu"
    assert mod.check(doc)


def test_grafo_self_loop_e_ciclo():
    doc = base(); doc["paths"][0]["dst"] = "camera_master"
    assert mod.check(doc)
    assert mod.check(load("fail-ciclo-grafo.json"))


def test_mutacao_negativo_desconhecido_lane():
    doc = base(); doc["paths"][0]["tag"] = -1
    assert mod.check(doc)
    doc = base(); doc["paths"][0]["extra"] = 1
    assert mod.check(doc)
    doc = copy.deepcopy(base()); doc["lane"] = "outra"
    assert mod.check(doc)


def test_cli_rc():
    chk = os.path.join(LANE, "icc10_checker.py")
    ok = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/pass-minimo-votos-null.json")],
        capture_output=True, text=True)
    assert ok.returncode == 0 and "PASS" in ok.stdout
    bad = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/fail-voto-sem-fonte.json")],
        capture_output=True, text=True)
    assert bad.returncode == 1
    assert subprocess.run([sys.executable, chk],
                          capture_output=True).returncode != 0
    assert subprocess.run([sys.executable, chk, "/nonexistent.json"],
                          capture_output=True).returncode != 0
