"""Testes w3-73-ufs3: coerencia cruzada UFS, fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w3-73-ufs3"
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
    return json.loads((LANE / "fixtures/pass-cadeia-completa.json")
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_em_quantidade_e_veredito():
    assert len(FIXTURES) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_sagradas_e_proibidas():
    for part in ("preloader", "vbmeta", "boot", "vendor_boot", "frp"):
        assert part in matrix.SACRED_PARTITIONS
    assert "userdata" not in matrix.ALLOWED_PARTITIONS
    assert "vbmeta_a" in matrix.ALLOWED_PARTITIONS
    assert "vbmeta_c" not in matrix.ALLOWED_PARTITIONS
    for op in ("write", "erase", "rpmb_write", "ioctl", "provision",
               "set_attribute", "blkdiscard", "set_active_slot"):
        assert op in matrix.FORBIDDEN_OPS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    assert "configuration" not in matrix.ALLOWED_DESCRIPTORS


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w3-73-ufs3/v1"})
    assert checker.check({"schema": "w3-73-ufs3/v1", "operations": "write"})
    m = _pass_manifest()
    m["operations"] = []
    assert checker.check(m)


def test_seq_contigua_obrigatoria():
    m = _pass_manifest()
    m["operations"][1]["seq"] = 99
    assert checker.check(m)
    m = _pass_manifest()
    del m["operations"][0]["seq"]
    assert checker.check(m)
    m = _pass_manifest()
    m["operations"][0]["seq"] = True  # bool nao e inteiro aqui
    assert checker.check(m)


def test_probe_antes_de_leitura():
    m = _pass_manifest()
    m["operations"] = m["operations"][1:]
    for i, op in enumerate(m["operations"], 1):
        op["seq"] = i
    assert checker.check(m)  # hash/descritor sem probe present


def test_stat_antes_de_hash():
    m = _pass_manifest()
    m["operations"] = [m["operations"][0], m["operations"][2]]
    for i, op in enumerate(m["operations"], 1):
        op["seq"] = i
    assert checker.check(m)


def test_slot_ativo_e_mistura():
    m = _pass_manifest()
    m["active_slot"] = "b"  # hash e de vbmeta_a
    assert checker.check(m)
    m = _pass_manifest()
    m["active_slot"] = "c"
    assert checker.check(m)


def test_numeros_repetidos_concordam():
    m = _pass_manifest()
    extra = copy.deepcopy(m["operations"][3])  # health de novo, igual
    extra["seq"] = len(m["operations"]) + 1
    m["operations"].append(extra)
    assert checker.check(m) == []
    m["operations"][-1]["pre_eol_info"] = 2  # health "mudou" na cadeia
    assert checker.check(m)


def test_campo_fora_do_papel():
    m = _pass_manifest()
    m["operations"][1]["gear"] = 4  # link solto num stat
    assert checker.check(m)
    m = _pass_manifest()
    m["operations"][3]["capacity_bytes"] = 512000000000
    assert checker.check(m)  # geometria dentro do health


def test_atributo_faixa_e_bootlun():
    assert matrix.ATTRIBUTE_RANGES["bBootLunEn"] == (1, 2)
    m = _pass_manifest()
    m["operations"][-1]["value"] = 0
    assert checker.check(m)


def test_proveniencia_coerente():
    m = _pass_manifest()
    m["source"] = "declared_offline"  # synthetic=true
    assert checker.check(m)
    m = _pass_manifest()
    m["synthetic"] = False
    m["source"] = "sysfs_snapshot"
    assert checker.check(m) == []


def test_teto_de_operacoes():
    m = _pass_manifest()
    stat = {"op": "stat", "target": "super", "mode": "ro"}
    while len(m["operations"]) <= matrix.MAX_OPERATIONS:
        op = dict(stat)
        op["seq"] = len(m["operations"]) + 1
        op["target"] = f"super" if len(m["operations"]) % 2 else "vendor"
        m["operations"].append(op)
    assert checker.check(m)


def test_cli_pass_fail_e_ilegivel(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_pass_manifest()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")

    def run(p):
        return subprocess.run(
            [sys.executable, str(LANE / "checker.py"), str(p)],
            capture_output=True, text=True)

    assert run(good).returncode == 0
    assert "NAO-FLASHABLE" in run(good).stdout
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    m = _pass_manifest()
    m["authorizes_write"] = True
    good.write_text(json.dumps(m), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w3-73-ufs3.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "rpmb" in doc.lower() and "ufs" in doc.lower()
    assert "slot" in doc.lower()
