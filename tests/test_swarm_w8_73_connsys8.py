"""Testes w8-73-connsys8: grafo WMT/STP, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w8-73-connsys8"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("connsys8_checker")
matrix = _load("connsys8_matrix")


def _pass_manifest(name="pass-combo-completo.json"):
    return json.loads((LANE / "fixtures" / name)
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_quantidade_e_veredito():
    assert len(FIXTURES) >= 15
    neg = [p for p in FIXTURES if p.name.startswith("fail-")]
    assert len(neg) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_matriz_precedencia_e_canais_unicos():
    ranks = {fn: s[0] for fn, s in matrix.FUNCTIONS.items()}
    assert ranks["wmt_core"] < ranks["stp_transport"] < ranks["wifi"]
    chans = [s[1] for s in matrix.FUNCTIONS.values()]
    assert len(chans) == len(set(chans))
    assert not (matrix.ALLOWED_ACTIONS & matrix.FORBIDDEN_ACTIONS)
    for op in ("power_on", "firmware_load", "rf_test", "nvram_write"):
        assert op in matrix.FORBIDDEN_ACTIONS


def test_fail_closed_tipos_e_ausencias():
    for bad in (None, [], {}, "", 0, True, {"schema": matrix.SCHEMA}):
        assert checker.check(bad), bad


def test_authorizes_bool_exato():
    for val in (True, 0, 1, "false", None):
        m = _pass_manifest()
        m["authorizes"] = val
        assert checker.check(m), val
    m = _pass_manifest()
    del m["authorizes"]
    assert checker.check(m)


def test_ciclo_e_precedencia_rejeitados():
    m = _pass_manifest()
    m["stages"][0]["depends_on"] = ["wifi"]  # core depende de radio
    assert checker.check(m)
    m = _pass_manifest()
    for st in m["stages"]:
        if st["function"] == "gps":
            st["depends_on"] = ["stp", "fm"]  # mesmo rank
    assert checker.check(m)


def test_dependencia_exigida_ausente():
    m = _pass_manifest()
    for st in m["stages"]:
        if st["function"] == "bt":
            st["depends_on"] = []
    assert checker.check(m)


def test_coexistencia_wifi_bt():
    m = _pass_manifest()
    m["coexistence_mode"] = "not_applicable"
    assert checker.check(m)
    m = _pass_manifest("pass-so-wifi.json")
    m["coexistence_mode"] = "declared_arbitration"
    assert checker.check(m)
    m["coexistence_mode"] = "desconhecido"
    assert checker.check(m)


def test_canal_e_funcao_unicos():
    m = _pass_manifest()
    m["stages"].append(copy.deepcopy(m["stages"][2]))
    assert checker.check(m)


def test_identidade_nvram_proibidas_em_profundidade():
    for key in ("mac_address", "bd_address", "nvram", "calibration",
                "tx_power", "content"):
        m = _pass_manifest()
        m["stages"][0]["depends_on"] = []
        m["nested"] = {"deep": [{key: "x"}]}
        assert checker.check(m), key


def test_acao_proibida_e_desconhecida():
    for action in ("power_on", "stp_send", "transmit", "inventada", "", None):
        m = _pass_manifest()
        m["stages"][2]["action"] = action
        assert checker.check(m), action


def test_id_invalido_e_tipos_errados():
    for sid in ("../wifi", "Wi Fi", "", None, 7, "a" * 40):
        m = _pass_manifest()
        m["stages"][2]["id"] = sid
        assert checker.check(m), sid
    m = _pass_manifest()
    m["stages"] = "wifi"
    assert checker.check(m)
    m = _pass_manifest()
    m["stages"][2]["depends_on"] = "stp"
    assert checker.check(m)


def test_kernel_device_soc_exatos():
    for key, val in (("kernel", "6.6"), ("device", "outro"),
                     ("soc", "mt6899 "), ("soc", None)):
        m = _pass_manifest()
        m[key] = val
        assert checker.check(m), (key, val)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")

    def run(p):
        return subprocess.run(
            [sys.executable, str(LANE / "connsys8_checker.py"), str(p)],
            capture_output=True, text=True)

    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    m = _pass_manifest()
    m["flashable"] = True
    good.write_text(json.dumps(m), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable_e_eixo_novo():
    doc = (ROOT / "docs/swarm/w8-73-connsys8.md").read_text(encoding="utf-8")
    for term in ("NAO-FLASHABLE", "HW=0", "authorizes=false", "NVRAM",
                 "coexistencia", "w1-73-connsys"):
        assert term in doc, term
