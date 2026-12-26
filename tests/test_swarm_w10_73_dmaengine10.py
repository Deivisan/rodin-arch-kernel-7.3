"""Testes lane w10-73-dmaengine10: APDMA canais/cyclic vs slave."""
import copy
import glob
import importlib.util
import json
import os
import subprocess
import sys

ROOT = os.path.join(os.path.dirname(__file__), "..")
LANE = os.path.join(ROOT, "lab/swarm/w10-73-dmaengine10")
spec = importlib.util.spec_from_file_location(
    "dmaengine10_checker", os.path.join(LANE, "dmaengine10_checker.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def load(name):
    with open(os.path.join(LANE, "fixtures", name), encoding="utf-8") as fh:
        return json.load(fh)


def base():
    return load("pass-minimo-valores-null.json")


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
                     ("authorizes", 0), ("its_present", 0),
                     ("msi_via_iommu", "false")]:
        doc = base(); doc[key] = val
        assert mod.check(doc), (key, val)


def test_valores_hw_null_sem_fonte():
    for field in ("channel_count", "fifo_bytes", "max_burst"):
        doc = base(); doc["controller"][field] = 8
        assert mod.check(doc), field
    doc = base(); doc["channels"][0]["index"] = 0
    assert mod.check(doc)


def test_valores_com_fonte_sintetica_passam():
    doc = load("pass-com-fonte-sintetica.json")
    assert mod.check(doc) == []
    doc["channels"][0]["index"] = 99
    assert mod.check(doc)


def test_canal_exclusivo_e_clientes_exatos():
    doc = base(); doc["clients"][1]["channel"] = "ch_audio"
    assert mod.check(doc)
    doc = base(); doc["clients"].pop()
    assert mod.check(doc)
    doc = base(); doc["clients"][0]["name"] = "camera"
    assert mod.check(doc)


def test_audio_cyclic_uart_spi_slave():
    doc = base(); doc["clients"][0]["needs_cyclic"] = False
    assert mod.check(doc)
    doc = base(); doc["clients"][1]["needs_cyclic"] = True
    assert mod.check(doc)
    doc = base(); doc["controller"]["cyclic_supported"] = False
    assert mod.check(doc)


def test_buffer_periods_period_bytes():
    doc = base(); doc["operations"][0]["buffer_bytes"] += 1
    assert mod.check(doc)
    doc = base(); doc["operations"][0].update(periods=1, buffer_bytes=4096)
    assert mod.check(doc)
    doc = base(); doc["operations"][0]["period_bytes"] = -4096
    assert mod.check(doc)


def test_callback_ordem_e_wrap():
    doc = base(); doc["operations"][3]["period_index"] = 1
    assert mod.check(doc)
    doc = base(); doc["operations"][7]["period_index"] = 4
    assert mod.check(doc)


def test_cyclic_terminate_nunca_complete():
    doc = base()
    doc["operations"].insert(8, {"op": "complete", "id": "pcm0"})
    assert mod.check(doc)
    doc = base()
    doc["operations"].remove({"op": "terminate", "id": "pcm0"})
    assert mod.check(doc)


def test_slave_complete_antes_release():
    doc = base()
    doc["operations"].remove({"op": "complete", "id": "uart0"})
    assert mod.check(doc)
    doc = base()
    doc["operations"].insert(13, {"op": "terminate", "id": "uart0"})
    assert mod.check(doc)


def test_pause_resume_nao_pula_periodo():
    doc = load("pass-cyclic-pause-resume-wrap.json")
    assert mod.check(doc) == []
    for op in doc["operations"]:
        if op["op"] == "callback" and op["period_index"] == 2:
            op["period_index"] = 3
    assert mod.check(doc)
    doc = base()
    doc["operations"].insert(3, {"op": "resume", "id": "pcm0"})
    assert mod.check(doc)


def test_um_descritor_por_canal_e_id_unico():
    doc = base()
    doc["operations"].insert(1, copy.deepcopy(doc["operations"][0]))
    doc["operations"][1]["id"] = "pcm1"
    assert mod.check(doc)
    doc = base(); doc["operations"].append(copy.deepcopy(doc["operations"][10]))
    assert mod.check(doc)


def test_burst_null_sem_fonte_e_teto_com_fonte():
    doc = base()
    for op in doc["operations"]:
        if op["op"] == "prep_slave":
            op["burst"] = 16
    assert mod.check(doc)
    doc = load("pass-com-fonte-sintetica.json")
    for op in doc["operations"]:
        if op["op"] == "prep_slave":
            op["burst"] = 32
    assert mod.check(doc)


def test_residue_e_vazamento():
    doc = base()
    doc["operations"].insert(5, {"op": "residue", "id": "pcm0",
                                 "residue_bytes": 16384})
    assert mod.check(doc)
    doc = base(); doc["operations"].pop()
    assert mod.check(doc)


def test_mutacao_negativo_desconhecido_lane():
    doc = base(); doc["operations"][10]["len_bytes"] = -1
    assert mod.check(doc)
    doc = base(); doc["operations"][0]["extra"] = 1
    assert mod.check(doc)
    doc = base(); doc["lane"] = "w9-73-dmaheap9"
    assert mod.check(doc)


def test_cli_rc():
    chk = os.path.join(LANE, "dmaengine10_checker.py")
    ok = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/pass-minimo-valores-null.json")],
        capture_output=True, text=True)
    assert ok.returncode == 0 and "PASS" in ok.stdout
    bad = subprocess.run([sys.executable, chk, os.path.join(
        LANE, "fixtures/fail-complete-cyclic.json")],
        capture_output=True, text=True)
    assert bad.returncode == 1
    assert subprocess.run([sys.executable, chk],
                          capture_output=True).returncode != 0
    assert subprocess.run([sys.executable, chk, "/nonexistent.json"],
                          capture_output=True).returncode != 0
