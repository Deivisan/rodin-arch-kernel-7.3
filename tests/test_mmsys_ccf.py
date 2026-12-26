"""Lane 42: checker positivo + negativos fail-closed (memoria)."""
import importlib.util
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
PATCHES = ROOT / "patches/rodin"

spec = importlib.util.spec_from_file_location(
    "check_mmsys", ROOT / "scripts/check-rodin-mmsys-ccf.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

TEXTS = [
    (ROOT / "include/dt-bindings/clock/mt6899-mmsys-clk.h").read_text(),
    (ROOT / "drivers/clk/mediatek/clk-mt6899-mmsys.c").read_text(),
    (ROOT / "Documentation/devicetree/bindings/clock/"
     "mediatek,mt6899-mmsys-clock.yaml").read_text(),
    (ROOT / "drivers/clk/mediatek/Makefile.mt6899").read_text(),
    next(PATCHES.glob("0119*.patch")).read_text(),
    next(PATCHES.glob("0120*.patch")).read_text(),
    next(PATCHES.glob("0121*.patch")).read_text(),
]


def mutated(idx, old, new):
    texts = list(TEXTS)
    assert old in texts[idx], f"{old!r} nao achado no texto {idx}"
    texts[idx] = texts[idx].replace(old, new, 1)
    return mod.check_texts(*texts)[0]


def test_positivo():
    assert mod.check_texts(*TEXTS)[0] == 0
    rc = subprocess.run(
        [sys.executable, str(ROOT / "scripts/check-rodin-mmsys-ccf.py"),
         "--root", str(ROOT), "--patches", str(PATCHES)],
        capture_output=True, text=True)
    assert rc.returncode == 0, rc.stdout + rc.stderr


def test_id_trocado_falha():
    assert mutated(0, "CLK_OVLSYS_DISP_OVL\t\t9",
                   "CLK_OVLSYS_DISP_OVL\t\t10") != 0


def test_nr_inventado_falha():
    assert mutated(0, "#endif",
                   "#define CLK_MMSYS1_NR_CLK\t\t64\n#endif") != 0


def test_sem_defer_falha():
    assert mutated(1, "-EPROBE_DEFER", "0") != 0


def test_provider_inventado_falha():
    assert mutated(1, "return dev_err_probe",
                   "of_clk_add_hw_provider(pdev->dev.of_node, 0, 0);\n"
                   "\treturn dev_err_probe") != 0


def test_flip_binding_falha():
    assert mutated(2, 'status = "disabled"', 'status = "okay"') != 0


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
