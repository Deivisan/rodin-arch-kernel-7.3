#!/usr/bin/env python3
"""ci13 filho: executa UM arquivo de teste e emite marcador com nonce.

Nonce vem por stdin (lido antes do import; o modulo testado nao o ve).
Sem marcador exato no fim, o pai reprova: os._exit(0) no import, SystemExit
ou marcador forjado nao viram verde. async/generator reprova (nunca
awaited = verde vacuo ci8). Skip nao conta como executado.
NAO-FLASHABLE, HW=0.
"""
import importlib.util
import inspect
import io
import sys
import tempfile
import unittest
from pathlib import Path


def collect_plain(module):
    funcs = []
    for name in sorted(dir(module)):
        if not name.startswith("test_"):
            continue
        obj = getattr(module, name)
        if callable(obj) and getattr(obj, "__module__", None) == module.__name__:
            funcs.append((name, obj))
    return funcs


def main(argv):
    nonce = sys.stdin.readline().strip()
    if len(argv) != 2 or not nonce:
        print("ci13_run_one: uso/nonce invalido", file=sys.stderr)
        return 2
    path = Path(argv[1])
    spec = importlib.util.spec_from_file_location(
        f"ci13_target_{path.stem}", path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException as exc:  # import quebrado/SystemExit: sem marcador
        print(f"ci13 import FAIL {path}: {exc!r}", file=sys.stderr)
        return 3

    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    for test in _iter_tests(suite):
        method = getattr(test, test._testMethodName, None)
        if inspect.iscoroutinefunction(method) or inspect.isgeneratorfunction(method):
            print(f"ci13 async/generator proibido: {test}", file=sys.stderr)
            return 4
    plain = collect_plain(module)
    for name, func in plain:
        if inspect.iscoroutinefunction(func) or inspect.isgeneratorfunction(func):
            print(f"ci13 async/generator proibido: {name}", file=sys.stderr)
            return 4

    result = unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)
    executed = result.testsRun - len(result.skipped)
    skipped = len(result.skipped)
    failed = len(result.failures) + len(result.errors)
    for name, func in plain:
        if getattr(func, "__unittest_skip__", False):
            skipped += 1
            continue
        params = list(inspect.signature(func).parameters)
        try:
            if params == []:
                func()
            elif params == ["tmp_path"]:
                with tempfile.TemporaryDirectory() as tmp:
                    func(Path(tmp))
            else:
                print(f"ci13 fixture nao suportada {name}{params} "
                      "(reprova, nao skipa)", file=sys.stderr)
                failed += 1
                continue
        except BaseException as exc:
            print(f"ci13 plain FAIL {name}: {exc!r}", file=sys.stderr)
            failed += 1
        executed += 1
    print(f"CI13_NONCE {nonce} executed={executed} skipped={skipped} "
          f"failed={failed}", flush=True)
    if failed or executed == 0:
        return 5
    return 0


def _iter_tests(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from _iter_tests(item)
        else:
            yield item


if __name__ == "__main__":
    sys.exit(main(sys.argv))
