#!/usr/bin/env python3
"""Gate wiring-CI dos checkers defconfig/seed. NAO-FLASHABLE HW=0/190.

Gap medido em 82daa12: fonte-unica/espelho-exato/regen ja cobrem
conteudo (defconfig=seed-off=2063 simbolos, ordem identica), mas
nenhum gate prova que cada scripts/*defconfig*.py|*seed*.py roda no
CI. Orfao silencioso = checker verde no papel, nunca executado
(classe do vermelho que o 82daa12 corrigiu plugando checkers 1342).

Regra fail-closed, sem allowlist: todo scripts/*.py com defconfig ou
seed no nome esta wired se (a) citado em .github/workflows/*.yml ou
scripts/ci/run-lane-tests.sh (direto, incl. glob test_* extraido do
run-lane), ou (b) citado por um tests/test_*.py|scripts/test_*.py
que ele proprio esta wired por (a) (via-teste: baselines/power/
tranche/display-touch/perigoso/providers/regen-checker em 82daa12).
Inventario vazio/truncado (<MIN) = FAIL. Sem flip CONFIG/status.
Uso: check-defconfig-seed-ci-wiring.py [--root DIR]
"""
import argparse, fnmatch, re, sys
from pathlib import Path

MIN_INVENTORY = 10  # 82daa12: 16 (15 check/test + regen)


def wired_names(root):
    """Basenames citados direto + globs test_* do run-lane."""
    texts = []
    wf = root / ".github/workflows"
    if wf.is_dir():
        texts += [p.read_text(errors="replace")
                  for p in sorted(wf.glob("*.yml"))]
    lane = root / "scripts/ci/run-lane-tests.sh"
    if lane.is_file():
        texts.append(lane.read_text(errors="replace"))
    blob = "\n".join(texts)
    globs = sorted(set(re.findall(r"test_[A-Za-z0-9_]+\*", blob)))
    return blob, globs


def is_wired(name, blob, globs):
    return name in blob or any(fnmatch.fnmatch(name, g) for g in globs)


def audit(root):
    findings = []
    scripts = root / "scripts"
    inv = sorted(p.name for p in scripts.glob("*.py")
                 if re.search(r"defconfig|seed", p.name)) \
        if scripts.is_dir() else []
    if len(inv) < MIN_INVENTORY:
        findings.append(f"inventario defconfig/seed truncado: "
                        f"{len(inv)} < {MIN_INVENTORY}")
    blob, globs = wired_names(root)
    if not blob:
        findings.append("sem workflows/run-lane-tests (wiring ilegivel)")
    # via-teste: testes wired que citam o checker
    via = {}
    for pat in ("tests/test_*.py", "scripts/test_*.py"):
        for t in sorted(root.glob(pat)):
            if is_wired(t.name, blob, globs):
                txt = t.read_text(errors="replace")
                for name in inv:
                    if name in txt and name != t.name:
                        via.setdefault(name, t.name)
    for name in inv:
        if not is_wired(name, blob, globs) and name not in via:
            findings.append(f"orfao sem wiring CI: scripts/{name} "
                            f"(nem direto nem via teste wired)")
    return findings, inv, via


def self_test():
    """Fixture sintetica: boa PASS; mutante orfao+via-teste-removido FAIL."""
    import tempfile
    names = [f"check-defconfig-s{i}.py" for i in range(7)] + [
        "check-seed-s7.py", "check-defconfig-power-s8.py",
        "check-defconfig-perigoso-s9.py", "test_check_defconfig_s10.py"]
    for mutante in (False, True):
        with tempfile.TemporaryDirectory() as td:
            r = Path(td)
            (r / "scripts/ci").mkdir(parents=True)
            (r / ".github/workflows").mkdir(parents=True)
            (r / "tests").mkdir()
            for n in names:
                (r / "scripts" / n).write_text("# fixture\n")
            (r / "tests/test_defconfig_power_s.py").write_text(
                'A="check-defconfig-power-s8.py"\n'
                'B="check-defconfig-perigoso-s9.py"\n')
            lane = "explicitos=(scripts/test_check_defconfig_s10.py"
            lane += ")\n" if mutante else \
                " tests/test_defconfig_power_s.py)\n"
            (r / "scripts/ci/run-lane-tests.sh").write_text(lane)
            (r / ".github/workflows/ci-guardas.yml").write_text(
                "run: " + " ".join(names[:8]) + "\n")
            if mutante:
                (r / "scripts/check-defconfig-orfa-novo.py").write_text("#\n")
            findings, inv, via = audit(r)
            print(f"{'mutante' if mutante else 'fixture-boa'}: "
                  f"inventario={len(inv)} via-teste={len(via)} "
                  f"findings={len(findings)}")
            for f in findings:
                print(" -", f)
            if bool(findings) != mutante:
                print("FAIL self-test")
                return 1
    print("PASS self-test defconfig-seed-ci-wiring")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    a = ap.parse_args(argv)
    if a.self_test:
        return self_test()
    findings, inv, via = audit(Path(a.root))
    if findings:
        print(f"FAIL defconfig-seed-ci-wiring inventario={len(inv)}")
        for f in findings:
            print(" -", f)
        return 1
    print(f"PASS defconfig-seed-ci-wiring inventario={len(inv)} "
          f"via-teste={len(via)} orfaos=0 NAO-FLASHABLE HW=0/190")
    return 0


if __name__ == "__main__":
    sys.exit(main())
