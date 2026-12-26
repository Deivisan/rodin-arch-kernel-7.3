"""Testes w5-73-ufs5: topologia LU/layout UFS, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w5-73-ufs5"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))
MIB = 1024 ** 2


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("ufs5_checker")
matrix = _load("ufs5_matrix")


def _pass_manifest():
    return json.loads((LANE / "fixtures/pass-layout-base.json")
                      .read_text(encoding="utf-8"))["manifest"]


def _part(m, name):
    return next(p for p in m["partitions"] if p["name"] == name)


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


def test_sagradas_e_proibidas_na_matriz():
    for part in ("preloader", "vbmeta", "boot", "vendor_boot", "frp"):
        assert part in matrix.SACRED_PARTITIONS
    for op in ("write", "erase", "rpmb_write", "ioctl", "provision",
               "create_lu", "delete_lu", "repartition", "blkdiscard",
               "set_active_slot", "write_booster_flush", "hibern8_enter"):
        assert op in matrix.FORBIDDEN_OPS
    # Lane nao aceita alvo/operacao/caminho: chaves proibidas.
    for key in ("operations", "op", "target", "path", "serial",
                "rpmb_key", "auth_key"):
        assert key in matrix.FORBIDDEN_KEYS


def test_contabilidade_fecha_cada_byte():
    m = _pass_manifest()
    total = sum(lu["size_bytes"] for lu in m["logical_units"]) \
        + m["reserved_bytes"]
    assert total == m["total_capacity_bytes"]
    m["reserved_bytes"] += MIB
    assert checker.check(m)


def test_layout_destravado_nao_e_fato():
    m = _pass_manifest()
    m["bConfigDescrLock"] = 0
    assert checker.check(m)
    m = _pass_manifest()
    m["bBootLunEn"] = 0
    assert checker.check(m)


def test_topologia_boot_rpmb_general():
    m = _pass_manifest()
    kinds = {lu["lun"]: lu["kind"] for lu in m["logical_units"]}
    assert kinds[0] == kinds[1] == "boot" and kinds[2] == "rpmb"
    m["logical_units"][2]["kind"] = "general"
    assert checker.check(m)


def test_nenhuma_particao_na_rpmb():
    m = _pass_manifest()
    _part(m, "frp")["lun"] = 2
    assert checker.check(m)


def test_colocacao_sagrada_por_lu():
    for name, lun in (("preloader", 3), ("frp", 0), ("userdata", 1),
                      ("boot_a", 0)):
        m = _pass_manifest()
        _part(m, name)["lun"] = lun
        assert checker.check(m), name


def test_pares_ab_simetricos_e_completos():
    m = _pass_manifest()
    _part(m, "boot_b")["size_bytes"] //= 2
    assert checker.check(m)
    m = _pass_manifest()
    m["partitions"] = [p for p in m["partitions"]
                       if p["name"] != "dtbo_b"]
    assert checker.check(m)
    m = _pass_manifest()
    m["partitions"] = [p for p in m["partitions"]
                       if p["name"] != "tee_b"]
    assert checker.check(m)  # opcional presente exige o par


def test_zonas_gpt_e_alinhamento():
    m = _pass_manifest()
    _part(m, "frp")["offset_bytes"] = 0
    assert checker.check(m)
    m = _pass_manifest()
    _part(m, "userdata")["size_bytes"] += MIB
    assert checker.check(m)
    m = _pass_manifest()
    _part(m, "frp")["offset_bytes"] += 4096
    assert checker.check(m)


def test_buraco_escondido_e_sobreposicao():
    m = _pass_manifest()
    for name in ("metadata", "super", "userdata"):
        _part(m, name)["offset_bytes"] += 128 * MIB
    _part(m, "userdata")["size_bytes"] -= 128 * MIB
    assert checker.check(m)
    m = _pass_manifest()
    _part(m, "boot_b")["offset_bytes"] = \
        _part(m, "boot_a")["offset_bytes"]
    assert checker.check(m)


def test_userdata_fecha_a_lu_geral():
    m = _pass_manifest()
    _part(m, "userdata")["size_bytes"] -= 64 * MIB
    assert checker.check(m)
    m = _pass_manifest()
    m["partitions"] = [p for p in m["partitions"]
                       if p["name"] != "userdata"]
    assert checker.check(m)


def test_authorizes_false_exato():
    for field in ("flashable", "authorizes", "authorizes_flash",
                  "authorizes_write"):
        for bad in (True, 0, "false", None):
            m = _pass_manifest()
            m[field] = bad
            assert checker.check(m), (field, bad)


def test_tipos_estritos_bool_int_float():
    m = _pass_manifest()
    m["logical_units"][0]["bootable"] = 1
    assert checker.check(m)
    m = _pass_manifest()
    _part(m, "frp")["size_bytes"] = float(MIB)
    assert checker.check(m)
    m = _pass_manifest()
    m["bConfigDescrLock"] = True  # bool nao e o int 1
    assert checker.check(m)


def test_fail_closed_estruturas_hostis():
    for bad in (None, [], "x", 42, {}, {"schema": matrix.SCHEMA}):
        assert checker.check(bad)
    m = _pass_manifest()
    m["partitions"] = [{"name": ["frp"]}] * 20
    assert checker.check(m)
    m = _pass_manifest()
    m["logical_units"] = "boot"
    assert checker.check(m)
    m = _pass_manifest()
    deep = copy.deepcopy(m)
    deep["partitions"][0]["content"] = "AAAA"
    assert checker.check(deep)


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
    r = subprocess.run([sys.executable, str(LANE / "ufs5_checker.py"),
                        str(good)], capture_output=True, text=True)
    assert r.returncode == 0 and "NAO-FLASHABLE" in r.stdout
    bad_m = _pass_manifest()
    bad_m["authorizes"] = True
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(bad_m), encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs5_checker.py"),
                        str(bad)], capture_output=True, text=True)
    assert r.returncode == 1 and "FAIL" in r.stdout
    broken = tmp_path / "broken.json"
    broken.write_text("{nao-json", encoding="utf-8")
    r = subprocess.run([sys.executable, str(LANE / "ufs5_checker.py"),
                        str(broken)], capture_output=True, text=True)
    assert r.returncode == 2
    r = subprocess.run([sys.executable, str(LANE / "ufs5_checker.py")],
                       capture_output=True, text=True)
    assert r.returncode == 2
