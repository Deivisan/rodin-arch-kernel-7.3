"""Testes w1-73-ufs: UFS somente-leitura, fail-closed, NAO-FLASHABLE."""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w1-73-ufs"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("checker")
matrix = _load("matrix")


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
    for op in ("write", "erase", "rpmb_write", "ioctl", "provision",
               "set_attribute", "blkdiscard"):
        assert op in matrix.FORBIDDEN_OPS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    assert "configuration" not in matrix.ALLOWED_DESCRIPTORS


def test_fail_closed_tipos_e_ausencias():
    assert checker.check(None)
    assert checker.check([])
    assert checker.check({})
    assert checker.check({"schema": "w1-73-ufs/v1"})
    assert checker.check({"schema": "w1-73-ufs/v1", "operations": "write"})


def test_cli_pass_fail_e_ilegivel(tmp_path):
    ok = json.loads((LANE / "fixtures/pass-hash-vbmeta-duplo.json")
                    .read_text(encoding="utf-8"))["manifest"]
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(ok), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text("{nao-json", encoding="utf-8")
    run = lambda p: subprocess.run(  # noqa: E731
        [sys.executable, str(LANE / "checker.py"), str(p)],
        capture_output=True, text=True)
    assert run(good).returncode == 0
    assert run(bad).returncode == 2
    assert run(tmp_path / "ausente.json").returncode == 2
    ok["authorizes_write"] = True
    good.write_text(json.dumps(ok), encoding="utf-8")
    assert run(good).returncode == 1


def test_docs_nao_flashable():
    doc = (ROOT / "docs/swarm/w1-73-ufs.md").read_text(encoding="utf-8")
    assert "NAO-FLASHABLE" in doc
    assert "rpmb" in doc.lower() and "ufs" in doc.lower()
