"""Testes w4-73-ufs4: serie temporal UFS, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w4-73-ufs4"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("ufs4_checker")
matrix = _load("ufs4_matrix")


def _pass_manifest():
    return json.loads((LANE / "fixtures/pass-serie-tres.json")
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        assert case["name"] == path.stem
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_sagradas_e_proibidas_na_matriz():
    for part in ("preloader", "vbmeta", "boot", "vendor_boot", "frp"):
        assert part in matrix.SACRED_PARTITIONS
    for op in ("write", "erase", "rpmb_write", "ioctl", "provision",
               "set_attribute", "blkdiscard", "set_active_slot",
               "write_booster_flush", "hibern8_enter", "gear_change"):
        assert op in matrix.FORBIDDEN_OPS
    # Lane nao aceita alvo/operacao: sao chaves proibidas.
    for key in ("operations", "op", "target", "serial", "rpmb_key"):
        assert key in matrix.FORBIDDEN_KEYS


def test_health_nao_rejuvenesce():
    m = _pass_manifest()
    m["snapshots"][2]["life_time_est_b"] = 1
    assert checker.check(m)


def test_contador_de_erro_nao_zera():
    m = _pass_manifest()
    m["snapshots"][1]["err_phy"] = 0
    assert checker.check(m)


def test_imutaveis_capacidade_gear_slot_bootlun():
    for field, value in (("gear", 5), ("lanes", 1), ("rate", "A"),
                         ("active_slot", "b"), ("bBootLunEn", 2)):
        m = _pass_manifest()
        m["snapshots"][1][field] = value
        assert checker.check(m), field


def test_config_lock_so_trava():
    m = _pass_manifest()
    m["snapshots"][0]["bConfigDescrLock"] = 0
    assert checker.check(m) == []
    m["snapshots"][2]["bConfigDescrLock"] = 0
    assert checker.check(m)


def test_encadeamento_digest_e_genesis():
    m = _pass_manifest()
    assert m["snapshots"][0]["prev_digest"] == matrix.GENESIS_PREV_DIGEST
    m["snapshots"][2]["prev_digest"] = "f" * 64
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][1]["digest"] = m["snapshots"][0]["digest"]
    assert checker.check(m)


def test_tempo_estritamente_crescente_e_vao():
    m = _pass_manifest()
    m["snapshots"][1]["captured_at_epoch"] = \
        m["snapshots"][0]["captured_at_epoch"]
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][1]["captured_at_epoch"] += 200 * 86400
    m["snapshots"][2]["captured_at_epoch"] += 200 * 86400
    assert checker.check(m)


def test_saltos_de_desgaste_e_erro_limitados():
    m = _pass_manifest()
    m["snapshots"][1]["life_time_est_a"] = 6
    m["snapshots"][1]["life_time_est_b"] = 6
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][1]["err_protocol"] = matrix.ERROR_MAX_STEP + 1
    assert checker.check(m)


def test_excecao_coerente_wb_bkops_temp():
    m = _pass_manifest()
    m["snapshots"][1].update(exception_event_status=0x06,
                             bkops_status=2, wb_flush_needed=True)
    assert checker.check(m) == []
    for patch in ({"exception_event_status": 0x02},
                  {"wb_flush_needed": True},
                  {"bkops_status": 3},
                  {"exception_event_status": 0x08},
                  {"exception_event_status": 0x40},
                  {"temperature_c": 110}):
        m = _pass_manifest()
        m["snapshots"][1].update(patch)
        assert checker.check(m), patch


def test_bool_exato_e_tipo_estrito():
    m = _pass_manifest()
    m["flashable"] = 0
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][0]["wb_flush_needed"] = 0
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][0]["gear"] = True
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][0]["temperature_c"] = 42.0
    assert checker.check(m)


def test_chave_desconhecida_e_proibida_em_profundidade():
    m = _pass_manifest()
    m["nota"] = "ok"
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"][0]["content"] = "AAAA"
    assert checker.check(m)
    m = _pass_manifest()
    del m["snapshots"][0]["err_link"]
    assert checker.check(m)


def test_proveniencia_e_identidade():
    m = _pass_manifest()
    m["source"] = "sysfs_snapshot"
    assert checker.check(m)
    m = _pass_manifest()
    m.update(synthetic=False, source="declared_offline")
    assert checker.check(m) == []
    for field, value in (("kernel", "6.6"), ("device", "outro"),
                         ("soc", "mt0000"), ("schema", "w3-73-ufs3/v1")):
        m = _pass_manifest()
        m[field] = value
        assert checker.check(m), field


def test_nao_dict_e_serie_invalida():
    assert checker.check(None)
    assert checker.check([])
    m = _pass_manifest()
    m["snapshots"] = []
    assert checker.check(m)
    m = _pass_manifest()
    m["snapshots"] = m["snapshots"] * 6
    assert checker.check(m)


def test_geometria_fecha_e_faixas():
    m = _pass_manifest()
    m["snapshots"][0]["block_count"] -= 1
    assert checker.check(m)
    m = _pass_manifest()
    for snap in m["snapshots"]:
        snap["bBootLunEn"] = 0
    assert checker.check(m)


def test_cli_pass_fail_ilegivel(tmp_path):
    good = tmp_path / "good.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs4_checker.py"),
                        str(good)], capture_output=True, text=True)
    assert r.returncode == 0 and "NAO-FLASHABLE" in r.stdout
    bad = copy.deepcopy(_pass_manifest())
    bad["authorizes_write"] = True
    badp = tmp_path / "bad.json"
    badp.write_text(json.dumps(bad), encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs4_checker.py"),
                        str(badp)], capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL" in r.stdout
    broken = tmp_path / "broken.json"
    broken.write_text("{nao-json", encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs4_checker.py"),
                        str(broken)], capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(LANE / "ufs4_checker.py"),
                        str(tmp_path / "ausente.json")],
                       capture_output=True, text=True)
    assert r.returncode == 2
