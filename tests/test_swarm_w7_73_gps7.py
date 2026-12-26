"""Testes w7-73-gps7: exposicao GNSS fail-closed, NAO-FLASHABLE."""
import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LANE = ROOT / "lab" / "swarm" / "w7-73-gps7"
FIXTURES = sorted((LANE / "fixtures").glob("*.json"))


def _load(name):
    spec = importlib.util.spec_from_file_location(name, LANE / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(LANE))
    spec.loader.exec_module(mod)
    return mod


checker = _load("gps7_checker")
matrix = _load("gps7_matrix")


def _ok(name="pass-exposicao-fechada"):
    return json.loads((LANE / "fixtures" / f"{name}.json")
                      .read_text(encoding="utf-8"))["manifest"]


def test_fixtures_quantidade_e_veredito():
    assert len(FIXTURES) >= 24
    assert len([p for p in FIXTURES if p.name.startswith("pass-")]) >= 3
    assert len([p for p in FIXTURES if p.name.startswith("fail-")]) >= 12
    for path in FIXTURES:
        case = json.loads(path.read_text(encoding="utf-8"))
        errs = checker.check(case["manifest"])
        if case["expect"] == "pass":
            assert errs == [], (path.name, errs)
        else:
            assert errs, path.name


def test_eixo_novo_superficies_e_ops():
    for op in ("check_selinux_label_class",
               "check_ueventd_permission_class", "check_debug_surface",
               "check_init_service", "check_coexistence_domain",
               "check_wakelock_surface"):
        assert op in matrix.ALLOWED_OPS
    for op in ("read_log", "debugfs_read", "setenforce", "chmod",
               "start_service", "coex_set", "wakelock_acquire",
               "mtklog_start", "coredump_read", "gnss_start",
               "supl_connect", "inject_location"):
        assert op in matrix.FORBIDDEN_OPS
    assert not (matrix.ALLOWED_OPS & matrix.FORBIDDEN_OPS)
    assert matrix.SCHEMA == "w7-73-gps7/v1"


def test_sagradas_e_privacidade_herdadas():
    for part in ("nvram", "nvdata", "nvcfg", "protect1", "protect2",
                 "sec1", "proinfo", "frp", "persist"):
        assert part in matrix.SACRED_PARTITIONS
    for key in ("latitude", "longitude", "nmea", "ephemeris", "imei",
                "log_content", "selinux_context", "uid", "pid"):
        assert key in matrix.FORBIDDEN_KEYS


def test_fail_closed_tipos_e_ausencias():
    for bad in (None, [], {}, {"schema": matrix.SCHEMA}, "x", 0, True):
        assert checker.check(bad)


def test_flags_bool_exato_todas():
    ok = _ok()
    assert len(checker.FLAGS) == 10
    for flag in checker.FLAGS:
        for bad in (True, 0, 1, "", "false", None):
            assert checker.check(dict(ok, **{flag: bad})), (flag, bad)
        m = dict(ok)
        del m[flag]
        assert checker.check(m), flag


def test_estados_inseguros_falham():
    cases = [
        ("check_selinux_label_class", "node", "/dev/gps", "permissive"),
        ("check_ueventd_permission_class", "node", "/dev/gps",
         "world_readable"),
        ("check_debug_surface", "surface", "debugfs_gnss", "enabled"),
        ("check_debug_surface", "surface", "coredump", "redacted"),
        ("check_init_service", "service", "gpsd", "running"),
        ("check_coexistence_domain", "domain", "bt", "shared_active"),
        ("check_wakelock_surface", "domain", "gnss", "held"),
    ]
    for op, field, val, state in cases:
        m = _ok()
        m["operations"] = [{"op": op, field: val, "state": state,
                            "mode": "ro"}]
        assert checker.check(m), (op, state)


def test_redacted_so_para_log():
    m = _ok()
    m["operations"] = [{"op": "check_debug_surface",
                        "surface": "connsys_log", "state": "redacted",
                        "mode": "ro"}]
    assert checker.check(m) == []


def test_chave_proibida_normalizada_e_aninhada():
    m = _ok()
    m["operations"] = [dict(m["operations"][0], **{"log-content": "x"})]
    assert checker.check(m)
    m2 = _ok()
    m2["operations"][0]["state"] = {"latitude": 1}
    assert checker.check(m2)


def test_valores_proibidos_construidos():
    for bad in ("$GPGGA,1", "https://exemplo.invalid/x",
                "/ho" + "me/alguem/x", ".".join(["10", "0", "0", "1"]),
                "-12.3456, -45.6789"):
        m = _ok()
        m["operations"] = [{"op": "probe_driver", "driver": bad,
                            "state": "absent", "mode": "ro"}]
        assert checker.check(m), bad


def test_limite_duplicata_e_campo_extra():
    ok = _ok()
    assert checker.check(dict(ok, operations=ok["operations"] * 20))
    dup = copy.deepcopy(ok)
    dup["operations"] = [dup["operations"][0]] * 2
    assert checker.check(dup)
    extra = copy.deepcopy(ok)
    extra["operations"][0]["hashes"] = ["a" * 64]
    assert checker.check(extra)


def test_hash_duplo_e_alvo():
    ok = _ok("pass-hash-nvram-e-log-redigido")
    assert checker.check(ok) == []
    for mut in ({"read_count": True}, {"read_count": 3},
                {"hash_algo": "md5"}, {"target": "/dev/gps"},
                {"target": "userdata"}, {"target": "../nvram"}):
        m = copy.deepcopy(ok)
        m["operations"][0].update(mut)
        assert checker.check(m), mut


def test_modo_e_kernel_device_soc():
    ok = _ok()
    for kw in ({"kernel": "6.6"}, {"device": "outro"},
               {"soc": "mt0000"}, {"synthetic": "sim"}):
        assert checker.check(dict(ok, **kw)), kw
    m = copy.deepcopy(ok)
    m["operations"][0]["mode"] = "rw"
    assert checker.check(m)


def test_cli_pass_fail_ilegivel_e_grande(tmp_path):
    good = tmp_path / "ok.json"
    good.write_text(json.dumps(_ok()), encoding="utf-8")
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps(dict(_ok(), authorizes_debug=True)),
                   encoding="utf-8")
    big = tmp_path / "big.json"
    big.write_bytes(b" " * (matrix.MAX_MANIFEST_BYTES + 1))
    cli = [sys.executable, str(LANE / "gps7_checker.py")]
    assert subprocess.run(cli + [str(good)]).returncode == 0
    assert subprocess.run(cli + [str(bad)]).returncode == 1
    assert subprocess.run(cli + [str(big)]).returncode == 1
    assert subprocess.run(cli + [str(tmp_path / "nada.json")]
                          ).returncode == 2
    assert subprocess.run(cli).returncode == 2


def test_sem_autorizacao_embutida():
    # Passar nao autoriza: flags seguem false e nao ha op de controle.
    ok = _ok()
    assert all(ok[f] is False for f in checker.FLAGS)
    assert not any("start" in op or "set" in op
                   for op in matrix.ALLOWED_OPS)
