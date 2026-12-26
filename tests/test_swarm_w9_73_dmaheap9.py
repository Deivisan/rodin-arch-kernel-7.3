"""Testes lane w9-73-dmaheap9: dma-buf heaps system/CMA + fence."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab/swarm/w9-73-dmaheap9")
spec = importlib.util.spec_from_file_location(
    "dmaheap9_checker", os.path.join(LANE, "dmaheap9_checker.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


def base():
    return load("pass-minimo-tamanhos-null.json")


def test_fixtures_pass():
    for path in glob.glob(os.path.join(LANE, "fixtures/pass-*.json")):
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


def test_tamanho_sem_fonte_reprova_e_com_fonte_passa():
    doc = base(); doc["heaps"][1]["size_bytes"] = 67108864
    assert mod.check(doc)
    doc["heaps"][1]["source"] = "sintetico:teste"
    assert mod.check(doc) == []


def test_ion_proibido():
    doc = base(); doc["heaps"][1]["kind"] = "ion"
    assert mod.check(doc)


def test_contiguidade_system_vs_cma():
    doc = base(); doc["consumers"][0]["heap"] = "system"
    assert mod.check(doc)
    doc = base(); doc["heaps"][0]["contiguous"] = True
    assert mod.check(doc)


def test_fence_wait_antes_signal():
    doc = base()
    doc["operations"].insert(1, {"op": "wait", "id": "frame0", "consumer": "gpu"})
    assert mod.check(doc)


def test_fence_free_antes_signal_e_vazamento():
    doc = base(); doc["operations"].insert(1, {"op": "free", "id": "frame0"})
    assert mod.check(doc)
    doc = base(); doc["operations"].pop()
    assert mod.check(doc)


def test_wait_exige_share():
    doc = base()
    doc["operations"] = [o for o in doc["operations"]
                         if not (o["op"] == "share" and o["to"] == "gpu")]
    assert mod.check(doc)


def test_sync_cacheavel_antes_signal():
    doc = base()
    doc["operations"] = [o for o in doc["operations"] if o["op"] != "sync"]
    assert mod.check(doc)


def test_pool_com_fonte_limita_vivos():
    doc = base()
    doc["heaps"][1].update(size_bytes=4096, source="sintetico:teste")
    assert mod.check(doc)


def test_mutacao_negativo_e_desconhecido():
    doc = base(); doc["operations"][0]["size_bytes"] = -4096
    assert mod.check(doc)
    doc = base(); doc["operations"][0]["extra"] = 1
    assert mod.check(doc)
    doc = copy.deepcopy(base()); doc["lane"] = "outra"
    assert mod.check(doc)


def test_cli_rc():
    chk = os.path.join(LANE, "dmaheap9_checker.py")
    ok = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/pass-minimo-tamanhos-null.json")],
        capture_output=True, text=True)
    assert ok.returncode == 0 and "PASS" in ok.stdout
    bad = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/fail-heap-ion.json")], capture_output=True, text=True)
    assert bad.returncode == 1
    assert subprocess.run([sys.executable, chk],
                          capture_output=True).returncode != 0
    assert subprocess.run([sys.executable, chk, "/nonexistent.json"],
                          capture_output=True).returncode != 0
