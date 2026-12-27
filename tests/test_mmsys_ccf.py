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


# Lane 04 clk-providers-g2: mutantes que passavam no checker
# de conjunto ordenado/presenca (provado contra a main).
def test_swap_id_dsc_engine_falha():
    # 21<->29 mantem o conjunto [3,21,29,53] do mmsys1.
    texts = list(TEXTS)
    texts[0] = (texts[0]
                .replace("CLK_MMSYS1_DISP_DSC\t\t21",
                          "CLK_MMSYS1_DISP_DSC\t\t29")
                .replace("CLK_MMSYS1_DSI_ENGINE\t\t29",
                          "CLK_MMSYS1_DSI_ENGINE\t\t21"))
    assert texts[0] != TEXTS[0]
    assert mod.check_texts(*texts)[0] != 0


def test_define_duplicado_falha():
    # dict last-wins: 99 antes do 21 escapava.
    assert mutated(0, "#define CLK_MMSYS1_DISP_DSC",
                   "#define CLK_MMSYS1_DISP_DSC\t\t99\n"
                   "#define CLK_MMSYS1_DISP_DSC") != 0


def test_macro_no_array_errado_falha():
    # DSC extra no array do mmsys0: presenca no driver ok.
    assert mutated(1, "mt6899_mmsys0_ids[] = {\n\tCLK_MMSYS0_DISP_MUTEX,",
                   "mt6899_mmsys0_ids[] = {\n\tCLK_MMSYS0_DISP_MUTEX,\n"
                   "\tCLK_MMSYS1_DISP_DSC,") != 0


def test_swap_ofmatch_data_falha():
    texts = list(TEXTS)
    texts[1] = (texts[1]
                .replace(".data = &mt6899_mmsys0_data",
                         ".data = &mt6899_mmsys1_data", 1)
                .replace(".data = &mt6899_mmsys1_data },\n"
                         "\t{ .compatible = "
                         "\"mediatek,mt6899-ovlsys_config\"",
                         ".data = &mt6899_mmsys0_data },\n"
                         "\t{ .compatible = "
                         "\"mediatek,mt6899-ovlsys_config\"", 1))
    assert texts[1] != TEXTS[1]
    assert mod.check_texts(*texts)[0] != 0


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print(f"PASS {name}")
