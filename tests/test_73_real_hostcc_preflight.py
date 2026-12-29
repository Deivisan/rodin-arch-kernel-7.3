#!/usr/bin/env python3
"""Matriz toolchain host (lane6 metodologia2): HOSTCC/HOSTCXX gcc/g++
+ -fuse-ld=bfd aceitos; clang/clang++/cc/c++/lld no host rejeitados.

Executa scripts/ci/hostcc-preflight.sh de verdade (subprocess), sem
mock: rejeicoes via --matriz-only e um aceite completo com prova de
link executavel + -shared. Entra no glob test_73_real_* do
run-lane-tests.sh (sem orfao). NAO-FLASHABLE, HW=0.
"""
import os
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "ci" / "hostcc-preflight.sh"


def roda(env_extra, matriz_only=True):
    env = {k: v for k, v in os.environ.items()
           if k not in ("HOSTCC", "HOSTCXX", "HOSTLDFLAGS")}
    env.update(env_extra)
    args = ["bash", str(SCRIPT)]
    if matriz_only:
        args.append("--matriz-only")
    return subprocess.run(args, capture_output=True, text=True,
                          env=env, timeout=120)


class TestHostccPreflight(unittest.TestCase):
    def test_script_existe_e_mini_build_chama(self):
        self.assertTrue(SCRIPT.is_file(), "hostcc-preflight.sh ausente")
        mini = (ROOT / "scripts" / "ci" / "mini-build.sh").read_text(
            encoding="utf-8")
        self.assertIn("hostcc-preflight.sh", mini,
                      "mini-build nao chama o preflight (orfao)")

    def test_matriz_aceita_gcc_gpp_bfd(self):
        r = roda({})
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("PASS hostcc-preflight", r.stdout)
        r = roda({"HOSTCC": "gcc", "HOSTCXX": "g++",
                  "HOSTLDFLAGS": "-fuse-ld=bfd"})
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_rejeita_clang_host(self):
        for env in ({"HOSTCC": "clang"}, {"HOSTCC": "clang-18"},
                    {"HOSTCXX": "clang++"}, {"HOSTCXX": "clang++-18"},
                    {"HOSTCC": "/usr/bin/clang"},
                    {"HOSTCC": "cc"}, {"HOSTCXX": "c++"}):
            with self.subTest(env=env):
                r = roda(env)
                self.assertNotEqual(r.returncode, 0,
                                    f"aceitou host proibido: {env}")
                self.assertIn("FAIL hostcc-preflight", r.stderr)

    def test_rejeita_ld_nao_bfd_e_args_embutidos(self):
        for env in ({"HOSTLDFLAGS": "-fuse-ld=lld"},
                    {"HOSTLDFLAGS": "-fuse-ld=gold"},
                    {"HOSTLDFLAGS": ""},
                    {"HOSTLDFLAGS": "-fuse-ld=bfd -s"},
                    {"HOSTCC": "gcc -m64"},
                    {"HOSTCC": "tcc"}):
            with self.subTest(env=env):
                r = roda(env)
                self.assertNotEqual(r.returncode, 0,
                                    f"aceitou fora da matriz: {env}")

    def test_prova_real_link_executavel_e_shared(self):
        # fail-closed (skip-silencioso reprova): toolchain ausente = FAIL
        self.assertTrue(shutil.which("gcc") and shutil.which("g++")
                        and (shutil.which("ld.bfd") or shutil.which("ld")),
                        "gcc/g++/ld.bfd ausentes neste runner")
        r = roda({}, matriz_only=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("executavel + -shared/crtbeginS", r.stdout)


if __name__ == "__main__":
    unittest.main()
