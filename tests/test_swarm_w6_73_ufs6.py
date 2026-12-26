"""Testes w6-73-ufs6: envelope HBA/link UFS, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w6-73-ufs6"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))
MIB = 1024 ** 2


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("ufs6_checker")
matrix = _load("ufs6_matrix")


def _pass_manifest():
    return json.loads((LANE / "fixtures/pass-envelope-base.json")
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 24
    fails = [p for p in FIXTURES if p.name.startswith("fail-")]
    assert len(fails) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        assert case["name"] == path.stem
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_proibidas_na_matriz():
    for op in ("write", "erase", "rpmb_write", "ioctl", "provision",
               "power_mode_change", "gear_change", "hibern8_enter",
               "write_booster_flush", "crypto_key_program", "reset",
               "link_startup", "set_active_slot", "blkdiscard"):
        assert op in matrix.FORBIDDEN_OPS
    for key in ("operations", "op", "target", "path", "command",
                "serial", "rpmb_key", "auth_key", "content"):
        assert key in matrix.FORBIDDEN_KEYS


def test_versao_limita_gear_e_features():
    m = _pass_manifest()
    m["hba"]["ufs_version"] = "2.1"  # gear4/WB/crypto fora do envelope
    assert checker.check(m)
    m = _pass_manifest()
    m["hba"].update(ufs_version="4.0", max_gear=5)
    m["link"].update(gear=5, declared_total_mbps=46592)
    m["power"].update(tx_gear=5, rx_gear=5)
    assert checker.check(m) == []


def test_negociado_cabe_no_hba():
    for mutate in (
            lambda m: m["hba"].update(max_gear=3),
            lambda m: m["hba"].update(max_lanes=1),
            lambda m: m["hba"].update(rate_b_supported=False),
            lambda m: m["power"].update(tx_gear=5)):
        m = _pass_manifest()
        mutate(m)
        assert checker.check(m)


def test_banda_fecha_exata():
    m = _pass_manifest()
    expect = matrix.MBPS_PER_LANE[(4, "B")] * 2
    assert m["link"]["declared_total_mbps"] == expect == 23296
    m["link"]["declared_total_mbps"] += 1
    assert checker.check(m)


def test_resumo_link_e_gargalo_tx_rx():
    m = _pass_manifest()
    m["power"].update(tx_gear=4, rx_gear=3)
    assert checker.check(m)  # link.gear=4 != min=3
    m["link"].update(gear=3, declared_total_mbps=11648)
    assert checker.check(m) == []  # assimetria de 1 com gargalo certo
    m["power"].update(rx_gear=2)
    m["link"].update(gear=2, declared_total_mbps=5824)
    assert checker.check(m)  # assimetria de 2 nao passa


def test_power_mode_escopo_hs():
    for mode in ("slow", "slow_auto", "turbo", "", None):
        m = _pass_manifest()
        m["power"]["mode"] = mode
        assert checker.check(m), mode
    m = _pass_manifest()
    m["power"]["mode"] = "fast_auto"
    assert checker.check(m) == []


def test_filas_cabem_nos_slots():
    m = _pass_manifest()
    m["queues"].update(outstanding_cmds=32, outstanding_task_mgmt=8)
    assert checker.check(m) == []
    m["queues"]["outstanding_cmds"] = 33
    assert checker.check(m)
    m = _pass_manifest()
    m["hba"]["nutrs"] = 8  # 16 em uso nao cabem mais
    assert checker.check(m)


def test_feature_ligada_exige_suporte_e_parametro():
    cases = (
        ("auto_hibern8_supported", "auto_hibern8_enabled"),
        ("clock_scaling_supported", "clock_scaling_enabled"),
        ("write_booster_supported", "write_booster_enabled"),
        ("crypto_supported", "crypto_enabled"),
    )
    for support, enabled in cases:
        m = _pass_manifest()
        m["hba"][support] = False
        m["features"][enabled] = True
        if support == "write_booster_supported":
            m["hba"]["wb_max_bytes"] = 0
        if support == "crypto_supported":
            m["hba"]["crypto_slots"] = 0
        assert checker.check(m), enabled


def test_parametro_sem_feature_e_fail():
    m = _pass_manifest()
    m["features"]["auto_hibern8_enabled"] = False  # timer segue 150
    assert checker.check(m)
    m = _pass_manifest()
    m["features"]["write_booster_enabled"] = False  # buffer segue > 0
    assert checker.check(m)
    m = _pass_manifest()
    m["features"]["crypto_enabled"] = False  # chaves seguem > 0
    assert checker.check(m)


def test_wb_buffer_cabe_no_maximo_e_alinha():
    m = _pass_manifest()
    m["features"]["wb_buffer_bytes"] = 512 * MIB
    assert checker.check(m) == []
    m["features"]["wb_buffer_bytes"] = 513 * MIB
    assert checker.check(m)
    m = _pass_manifest()
    m["features"]["wb_buffer_bytes"] += 4096
    assert checker.check(m)


def test_crypto_chaves_cabem_nos_slots():
    m = _pass_manifest()
    m["features"]["crypto_keys_in_use"] = 32
    assert checker.check(m) == []
    m["features"]["crypto_keys_in_use"] = 33
    assert checker.check(m)
    m = _pass_manifest()
    m["hba"]["crypto_slots"] = 2  # 4 em uso nao cabem
    assert checker.check(m)


def test_auto_hibern8_timer_faixa_e_passo():
    for bad in (0, 5, 155, 10010, -10, 150.0, True):
        m = _pass_manifest()
        m["features"]["auto_hibern8_timer_ms"] = bad
        assert checker.check(m), bad


def test_authorizes_hw_e_rpmb_exatos():
    for field in ("flashable", "authorizes", "authorizes_flash",
                  "authorizes_write"):
        for bad in (True, 0, "false", None):
            m = _pass_manifest()
            m[field] = bad
            assert checker.check(m), (field, bad)
    for bad in (1, True, False, "0", None):
        m = _pass_manifest()
        m["hw_evidence"] = bad
        assert checker.check(m), bad
    m = _pass_manifest()
    m["hba"]["rpmb_supported"] = False
    assert checker.check(m)


def test_tipos_estritos_bool_int_float():
    m = _pass_manifest()
    m["hba"]["nutrs"] = True
    assert checker.check(m)
    m = _pass_manifest()
    m["link"]["declared_total_mbps"] = 23296.0
    assert checker.check(m)
    m = _pass_manifest()
    m["hba"]["rpmb_supported"] = 1
    assert checker.check(m)
    m = _pass_manifest()
    m["features"]["crypto_enabled"] = 1
    assert checker.check(m)


def test_fail_closed_estruturas_hostis():
    for bad in (None, [], "x", 42, {}, {"schema": matrix.SCHEMA}):
        assert checker.check(bad)
    m = _pass_manifest()
    m["hba"] = ["3.1"]
    assert checker.check(m)
    m = _pass_manifest()
    deep = copy.deepcopy(m)
    deep["features"]["content"] = "AAAA"
    assert checker.check(deep)
    m = _pass_manifest()
    m["link"]["rate"] = ["B"]  # nao-hashavel nao pode quebrar
    assert checker.check(m)
    m = _pass_manifest()
    m["hba"]["ufs_version"] = {"v": "3.1"}
    assert checker.check(m)


def test_proveniencia_coerente():
    m = _pass_manifest()
    m["source"] = "declared_offline"  # synthetic segue True
    assert checker.check(m)
    m = _pass_manifest()
    m.update(synthetic=False, source="declared_offline")
    assert checker.check(m) == []


def test_cli_pass_fail_ilegivel(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs6_checker.py"),
                        str(good)], capture_output=True, text=True)
    assert r.returncode == 0 and "NAO-FLASHABLE" in r.stdout
    assert "HW=0" in r.stdout
    bad_m = _pass_manifest()
    bad_m["authorizes"] = True
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(bad_m), encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs6_checker.py"),
                        str(bad)], capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL" in r.stdout
    broken = tmp_path / "broken.json"
    broken.write_text("{nao-json", encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs6_checker.py"),
                        str(broken)], capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(LANE / "ufs6_checker.py")],
                       capture_output=True, text=True)
    assert r.returncode == 2
