#!/usr/bin/env python3
"""Gate anti skip-silencioso (caca5 lane06). NAO-FLASHABLE, HW=0.

unittest rc=0 mesmo com tudo skipped: cobertura some com CI verde.
Dois modos, ambos fail-closed:
  estatico (default): AST dos testes plugados (explicitos+globs do
    run-lane-tests.sh + patch_subsistema do ci-guardas). Reprova
    skip/skipIf/skipUnless/skipTest/expectedFailure fora da
    allowlist, teste vazio/pass, arquivo plugado vazio/so
    import/docstring/def sem chamada (script-style roda direto
    no runner, sem runtime-log/Ran 0: rc=0 com cobertura zero),
    test_* async fora de IsolatedAsyncioTestCase (unittest comum
    nao aguarda a corrotina: corpo nunca roda, Ran 1/OK/rc=0 com
    cobertura zero; idem async test_* solto em nivel de modulo),
    assertTrue(True)/assert True,
    nome test_* duplicado na mesma classe (sombreia o anterior) e
    classe TestCase sem nenhum test_*. Entrada de allowlist que nao
    casa nenhum site (morta) tambem reprova.
  --runtime-log LOG --arquivo TESTE.py: parseia a saida -v do
    unittest; skipped fora da secao runtime da allowlist reprova,
    Ran 0 reprova, e divergencia entre 'OK (skipped=N)' e as linhas
    parseadas reprova (drift do parser nao vira fail-open).
Allowlist: scripts/ci/skip-allowlist.txt, uma linha por site com
motivo obrigatorio apos '#'. Sem motivo = FAIL.
"""
import ast
import glob
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
ALLOW = ROOT / "scripts/ci/skip-allowlist.txt"
SKIP_NAMES = {"skip", "skipIf", "skipUnless", "skipTest",
              "expectedFailure"}


def plugged():
    sh = (ROOT / "scripts/ci/run-lane-tests.sh").read_text()
    expl = set(re.findall(r"(?:tests|scripts)/[\w./-]+\.py",
                           sh.split("explicitos=(")[1].split(")")[0]))
    files = expl | set(glob.glob("tests/test_73_real_*.py",
                                 root_dir=ROOT)) \
        | set(glob.glob("tests/test_rodin_audio_*.py", root_dir=ROOT))
    # ci-guardas roda este direto (fora do runner): mesma regra.
    files.add("tests/test_rodin_patch_subsistema.py")
    return sorted(files)


def load_allow():
    static, runtime, errs = [], set(), []
    for i, raw in enumerate(ALLOW.read_text().splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "#" not in line or not line.split("#", 1)[1].strip():
            errs.append(f"allowlist:{i} sem motivo: {raw!r}")
            continue
        body = line.split("#", 1)[0].strip()
        if body.startswith("static "):
            parts = body.split(None, 2)
            if len(parts) != 3:
                errs.append(f"allowlist:{i} static malformada: {raw!r}")
            else:
                static.append((parts[1], parts[2].strip()))
        elif body.startswith("runtime "):
            runtime.add(body.split(None, 1)[1].strip())
        else:
            errs.append(f"allowlist:{i} tipo desconhecido: {raw!r}")
    return static, runtime, errs


def static_check(files, static_allow):
    errs, used = [], set()
    for rel in files:
        path = ROOT / rel
        if not path.is_file():
            errs.append(f"{rel}: plugado mas ausente")
            continue
        src = path.read_text()
        try:
            tree = ast.parse(src)
        except SyntaxError as e:
            errs.append(f"{rel}: SyntaxError {e}")
            continue
        # Evidencia executavel de teste: test_* em qualquer nivel,
        # assert, ou chamada em nivel de modulo (script-style:
        # check()/print/sys.exit/main-guard). Vazio, so docstring,
        # so import ou so def/class sem chamada = cobertura zero
        # que o AST abaixo nao via (sem classe, sem test_*).
        tem_teste = any(
            isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))
            and n.name.startswith("test") for n in ast.walk(tree))
        tem_assert = any(isinstance(n, ast.Assert)
                         for n in ast.walk(tree))
        chamada_topo = any(
            isinstance(n, ast.Call)
            for stmt in tree.body
            if not isinstance(stmt, (ast.FunctionDef,
                                     ast.AsyncFunctionDef,
                                     ast.ClassDef, ast.Import,
                                     ast.ImportFrom))
            for n in ast.walk(stmt))
        if not (tem_teste or tem_assert or chamada_topo):
            errs.append(f"{rel}: plugado sem teste executavel "
                        "(vazio/so import/docstring/def)")
        # async test_* solto: ninguem chama/aguarda (script-style
        # roda o modulo e sai rc=0; unittest so coleta classes).
        for stmt in tree.body:
            if isinstance(stmt, ast.AsyncFunctionDef) and \
                    stmt.name.startswith("test"):
                errs.append(f"{rel}:{stmt.lineno} {stmt.name} async "
                            "em nivel de modulo (nunca executado)")
        for node in ast.walk(tree):
            # skip* como chamada/decorador (string de fixture nao conta)
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.attr if isinstance(fn, ast.Attribute) else \
                    fn.id if isinstance(fn, ast.Name) else ""
                if name in SKIP_NAMES:
                    seg = ast.get_source_segment(src, node) or name
                    hit = [j for j, (p, sub) in enumerate(static_allow)
                           if p == rel and sub in seg]
                    if hit:
                        used.update(hit)
                    else:
                        errs.append(f"{rel}:{node.lineno} {name} fora "
                                    f"da allowlist: {seg[:90]!r}")
                if name == "assertTrue" and node.args and isinstance(
                        node.args[0], ast.Constant) \
                        and node.args[0].value is True:
                    errs.append(f"{rel}:{node.lineno} assertTrue(True)")
            if isinstance(node, ast.Assert) and isinstance(
                    node.test, ast.Constant) and node.test.value is True:
                errs.append(f"{rel}:{node.lineno} assert True")
        herdadas = {ast.unparse(b) for n in ast.walk(tree)
                    if isinstance(n, ast.ClassDef) for b in n.bases}
        for node in ast.walk(tree):
            if not isinstance(node, ast.ClassDef):
                continue
            tests = [n for n in node.body
                     if isinstance(n, (ast.FunctionDef,
                                        ast.AsyncFunctionDef))
                     and n.name.startswith("test")]
            names = [t.name for t in tests]
            for dup in sorted({n for n in names if names.count(n) > 1}):
                errs.append(f"{rel} {node.name}.{dup} duplicado "
                            f"(sombreia o anterior)")
            bases = [ast.unparse(b) for b in node.bases]
            if any("TestCase" in b for b in bases) and not tests \
                    and node.name not in herdadas:
                errs.append(f"{rel} {node.name} TestCase sem test_*")
            for t in tests:
                # async em TestCase comum: unittest cria a
                # corrotina e descarta sem aguardar (so
                # RuntimeWarning); corpo/asserts nunca rodam e
                # o log diz Ran N/OK -- runtime_check nao ve.
                # IsolatedAsyncioTestCase aguarda: liberado.
                if isinstance(t, ast.AsyncFunctionDef) and not any(
                        "IsolatedAsyncioTestCase" in b
                        for b in bases):
                    errs.append(
                        f"{rel}:{t.lineno} {node.name}.{t.name} "
                        "async fora de IsolatedAsyncioTestCase "
                        "(corpo nunca executado)")
                body = [b for b in t.body if not (
                    isinstance(b, ast.Expr)
                    and isinstance(b.value, ast.Constant))]
                if not body or all(isinstance(b, ast.Pass)
                                   for b in body):
                    errs.append(f"{rel}:{t.lineno} {t.name} vazio/pass")
    for j, (p, sub) in enumerate(static_allow):
        if j not in used:
            errs.append(f"allowlist morta: static {p} {sub!r}")
    return errs


def runtime_check(log_text, arquivo, runtime_allow):
    errs = []
    base = pathlib.Path(arquivo).name
    skipped = re.findall(r"^(\w+) \([\w.]+\) \.\.\. skipped ",
                         log_text, re.M)
    m = re.search(r"^Ran (\d+) tests?", log_text, re.M)
    if not m:
        errs.append(f"{base}: sem linha 'Ran N' (saida nao-unittest?)")
    elif int(m.group(1)) == 0:
        errs.append(f"{base}: Ran 0 testes")
    declared = re.search(r"skipped=(\d+)", log_text)
    n_declared = int(declared.group(1)) if declared else 0
    if n_declared != len(skipped):
        errs.append(f"{base}: skipped declarado={n_declared} mas "
                    f"{len(skipped)} linhas parseadas (drift?)")
    for name in skipped:
        if f"{base}::{name}" not in runtime_allow:
            errs.append(f"{base}::{name} SKIPPED fora da allowlist "
                        f"runtime")
    return errs


def self_test():
    import tempfile
    _, runtime, errs = load_allow()
    assert not errs, errs
    # mutante runtime: skip fora da allowlist reprova, dentro passa
    log = ("test_x (m.C) ... skipped 'motivo'\n"
           "Ran 1 test in 0.0s\n\nOK (skipped=1)\n")
    assert runtime_check(log, "tests/test_mutante.py", runtime)
    log_ok = ("test_vendor_verbatim_when_available (m.C) ... "
              "skipped 'x'\nRan 1 test in 0.0s\n\nOK (skipped=1)\n")
    assert not runtime_check(log_ok, "tests/test_mt6899_iocfg.py",
                             runtime)
    assert runtime_check("Ran 0 tests in 0.0s\n\nOK\n",
                         "tests/test_mutante.py", runtime)
    # mutante estatico em tmp: skip novo + vazio + duplicado
    with tempfile.TemporaryDirectory() as td:
        mut = pathlib.Path(td) / "test_mutante.py"
        mut.write_text(
            "import unittest\n"
            "class C(unittest.TestCase):\n"
            "    @unittest.skip('x')\n"
            "    def test_a(self): self.assertTrue(True)\n"
            "    def test_b(self): pass\n"
            "    def test_b(self): self.assertEqual(1, 1)\n"
            "    async def test_c(self): self.assertFalse(True)\n"
            "class D(unittest.IsolatedAsyncioTestCase):\n"
            "    async def test_d(self): self.assertTrue(1)\n"
            "async def test_solto(): pass\n")
        global ROOT
        old, ROOT = ROOT, pathlib.Path(td)
        try:
            errs = static_check(["test_mutante.py"], [])
        finally:
            ROOT = old
    joined = "\n".join(errs)
    for needle in ("skip fora", "assertTrue(True)", "vazio/pass",
                   "duplicado", "test_c async fora",
                   "test_solto async"):
        assert needle in joined, (needle, joined)
    assert "test_d async" not in joined, joined
    # mutante arquivo vazio/import-only: sem classe nem test_* o
    # AST nao gerava erro; script-style passava rc=0 no runner.
    with tempfile.TemporaryDirectory() as td:
        (pathlib.Path(td) / "test_vazio.py").write_text("")
        (pathlib.Path(td) / "test_import.py").write_text(
            '"""doc."""\nimport unittest\n')
        (pathlib.Path(td) / "test_script.py").write_text(
            "print('ok')\n")
        old, ROOT = ROOT, pathlib.Path(td)
        try:
            errs = static_check(
                ["test_vazio.py", "test_import.py",
                 "test_script.py"], [])
        finally:
            ROOT = old
    assert sum("sem teste executavel" in e for e in errs) == 2, errs
    assert not any("test_script" in e for e in errs), errs
    print("self-test skip-silencioso OK (mutantes reprovados)")
    return 0


def main(argv):
    if "--self-test" in argv:
        return self_test()
    static_allow, runtime_allow, errs = load_allow()
    if "--runtime-log" in argv:
        log = pathlib.Path(
            argv[argv.index("--runtime-log") + 1]).read_text()
        arquivo = argv[argv.index("--arquivo") + 1]
        errs += runtime_check(log, arquivo, runtime_allow)
    else:
        files = plugged()
        errs += static_check(files, static_allow)
        if not errs:
            print(f"skip-silencioso estatico OK: {len(files)} "
                  f"arquivos, {len(static_allow)} sites allowlist")
    for e in errs:
        print(f"FAIL skip-silencioso: {e}", file=sys.stderr)
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
