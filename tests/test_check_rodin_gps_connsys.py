#!/usr/bin/env python3
"""Negativos do checker GPS-connsys (lane 25 + 1927/1909) em memoria.

NAO-FLASHABLE, HW=0. Positivo le a arvore real; negativos mutam
os textos em memoria via check_texts() -- sem tempfile/copytree.
Fail-closed: arvore/checker ausente e AssertionError,
nunca verde vazio nem teste pulado.
Roda: python3 -B -m unittest tests.test_check_rodin_gps_connsys
"""
import importlib.util
import os
import pathlib
import unittest

HERE = pathlib.Path(__file__).resolve()
FILES = [
    "arch/arm64/boot/dts/mediatek/mt6899-connsys.dtsi",
    "arch/arm64/boot/dts/mediatek/mt6899-rodin.dts",
    "drivers/misc/mediatek/connectivity/mtk-connsys-mt6899.c",
    "arch/arm64/configs/rodin-73-connsys.config",
    "arch/arm64/configs/rodin_defconfig",
    "arch/arm64/configs/seed-off.config",
    "scripts/ci/mini-build.sh",
    "scripts/ci/inject_mt6899_overlay.py",
]
ESPELHOS = FILES[3:6]  # fragmento connsys + defconfig + seed
GNSS_PINS = ("# CONFIG_GNSS is not set",
             "# CONFIG_GNSS_MTK_SERIAL is not set")


def _root():
    cands = [os.environ.get("RODIN73_ROOT"), str(HERE.parents[1]),
             str(HERE.parents[4] / "73-consolidado-local" / "repo")]
    for c in cands:
        if c and (pathlib.Path(c) / FILES[0]).is_file():
            return pathlib.Path(c)
    raise AssertionError(f"arvore rodin nao achada: {cands}")


def _checker():
    cands = [_root() / "scripts/check-rodin-gps-connsys.py",
             HERE.parents[3] / "25-placar3/path-final/scripts"
             "/check-rodin-gps-connsys.py"]
    for c in cands:
        if c.is_file():
            spec = importlib.util.spec_from_file_location("gpschk", c)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            return mod
    raise AssertionError(f"checker gps nao achado: {cands}")


ROOT = _root()
CHK = _checker()
GOOD = {rel: (ROOT / rel).read_text() for rel in FILES}
DTSI, RODIN, DRIVER, FRAG, DEFCONFIG, SEED, MINI, INJECT = FILES


def mut(rel, old, new):
    assert old in GOOD[rel], (rel, old)
    txt = dict(GOOD)
    txt[rel] = GOOD[rel].replace(old, new, 1)
    return CHK.check_texts(txt)


class TestGpsConnsys(unittest.TestCase):
    def test_positivo_arvore_real(self):
        self.assertEqual(CHK.check_texts(GOOD), [])

    def test_ro_gps_drift_dtsi(self):
        self.assertTrue(mut(DTSI, "ro-gps-emi-size = <0x0a0000>",
                            "ro-gps-emi-size = <0x090000>"))

    def test_ro_gps_drift_c(self):
        self.assertTrue(mut(DRIVER, ".ro_gps_size = 0x0a0000",
                            ".ro_gps_size = 0x090000"))

    def test_soma_ro_quebrada(self):
        self.assertTrue(mut(DTSI, "ro-bt-emi-size = <0x2e0000>",
                            "ro-bt-emi-size = <0x2f0000>"))

    # --- lane20: layout EMI inteiro no gate offline ---
    def test_ro_gps_zerado(self):
        self.assertTrue(mut(DTSI, "ro-gps-emi-size = <0x0a0000>",
                            "ro-gps-emi-size = <0x000000>"))

    def test_ro_gps_desalinhado(self):
        self.assertTrue(mut(DTSI, "ro-gps-emi-size = <0x0a0000>",
                            "ro-gps-emi-size = <0x0a0001>"))

    def test_emi_alignment_nao_potencia_de_dois(self):
        self.assertTrue(mut(DTSI, "emi-alignment = <0x100000>",
                            "emi-alignment = <0x180000>"))

    def test_emi_alignment_drift(self):
        self.assertTrue(mut(DTSI, "emi-alignment = <0x100000>",
                            "emi-alignment = <0x080000>"))

    def test_emi_size_drift(self):
        self.assertTrue(mut(DTSI, "emi-size = <0x0c00000>",
                            "emi-size = <0x0b00000>"))

    def test_rw_emi_size_drift(self):
        self.assertTrue(mut(DTSI, "rw-emi-size = <0x480000>",
                            "rw-emi-size = <0x470000>"))

    def test_no_gps_inventado(self):
        txt = dict(GOOD)
        txt[DTSI] = GOOD[DTSI] + '\ngps@0 { compatible = "mediatek,gps"; };\n'
        self.assertTrue(CHK.check_texts(txt))

    def test_consys_flip_rodin(self):
        self.assertTrue(mut(RODIN, "&consys {\n\tstatus = \"disabled\";",
                            "&consys {\n\tstatus = \"okay\";"))

    def test_combo_habilitado(self):
        self.assertTrue(mut(FRAG, "# CONFIG_MTK_COMBO is not set",
                            "CONFIG_MTK_COMBO=m"))

    def test_probe_sem_recusa(self):
        self.assertTrue(mut(DRIVER, "return -EOPNOTSUPP;",
                            "return 0;"))

    def test_firmware_call(self):
        txt = dict(GOOD)
        txt[DRIVER] = GOOD[DRIVER] + "\nrequest_firmware();\n"
        self.assertTrue(CHK.check_texts(txt))

    def test_gnss_habilitado_defconfig(self):
        self.assertTrue(mut(DEFCONFIG, "# CONFIG_GNSS is not set",
                            "CONFIG_GNSS=y"))

    def test_gnss_mtk_serial_modulo_defconfig(self):
        self.assertTrue(mut(DEFCONFIG,
                            "# CONFIG_GNSS_MTK_SERIAL is not set",
                            "CONFIG_GNSS_MTK_SERIAL=m"))

    def test_gnss_sem_pin_fragmento(self):
        self.assertTrue(mut(FRAG, "# CONFIG_GNSS is not set\n", ""))

    def test_arquivo_ausente(self):
        txt = dict(GOOD)
        del txt[DTSI]
        self.assertTrue(CHK.check_texts(txt))

    # --- lane1927/1909: GNSS estrangeiro off nos 3 espelhos ---
    def test_gnss_pins_off_3_espelhos(self):
        for rel in ESPELHOS:
            for pin in GNSS_PINS:
                with self.subTest(rel=rel, pin=pin):
                    self.assertEqual(GOOD[rel].splitlines().count(pin), 1)

    def test_gnss_flip_cada_espelho(self):
        for rel in ESPELHOS:
            with self.subTest(rel=rel):
                self.assertTrue(mut(rel, GNSS_PINS[0], "CONFIG_GNSS=y"))
                self.assertTrue(mut(rel, GNSS_PINS[1],
                                    "CONFIG_GNSS_MTK_SERIAL=m"))

    def test_gnss_estrangeiro_generico(self):
        for rel in ESPELHOS:
            with self.subTest(rel=rel):
                txt = dict(GOOD)
                txt[rel] = GOOD[rel] + "\nCONFIG_GNSS_UBX_SERIAL=m\n"
                self.assertTrue(CHK.check_texts(txt))
                txt[rel] = GOOD[rel] + "\nCONFIG_GNSS_FUTURO_X9=y \n"
                self.assertTrue(CHK.check_texts(txt))

    def test_gnss_pin_removido_ou_duplicado(self):
        for rel in ESPELHOS:
            with self.subTest(rel=rel):
                self.assertTrue(mut(rel, GNSS_PINS[0] + "\n", ""))
                txt = dict(GOOD)
                txt[rel] = GOOD[rel] + GNSS_PINS[0] + "\n"
                self.assertTrue(CHK.check_texts(txt))

    def test_gnss_espelho_ausente(self):
        for rel in ESPELHOS:
            with self.subTest(rel=rel):
                txt = dict(GOOD)
                del txt[rel]
                self.assertTrue(CHK.check_texts(txt))

    def test_gnss_vizinho_nao_e_familia(self):
        # GNSSX e outro simbolo: nao pode dar falso positivo.
        txt = dict(GOOD)
        txt[FRAG] = GOOD[FRAG] + "\nCONFIG_GNSSX=y\n"
        self.assertEqual(CHK.check_texts(txt), [])


    # --- lanes-2105/03: build compile-only nao volta a latente ---
    def test_build_objeto_removido(self):
        for obj in ("drivers/misc/mediatek/connectivity/"
                    "mtk-connsys-mt6899.o",
                    "drivers/gnss/rodin-connsys-nmea.o"):
            with self.subTest(obj=obj):
                self.assertTrue(mut(MINI, "\t" + obj + "\n", ""))

    def test_build_objeto_duplicado(self):
        obj = "\tdrivers/gnss/rodin-connsys-nmea.o\n"
        self.assertTrue(mut(MINI, obj, obj + obj))

    def test_build_cp_removido(self):
        for src in ("for f in drivers/misc/mediatek/connectivity/"
                    "mtk-connsys-mt6899.c \\\n",
                    "for f in drivers/gnss/rodin-connsys-nmea.c \\\n"):
            with self.subTest(src=src):
                self.assertTrue(mut(MINI, src, ""))

    def test_build_inject_removido(self):
        for needle in ('"MTK_CONNSYS_MT6899"',
                       '"RODIN_CONNSYS_NMEA"',
                       "obj-y += connectivity/",
                       "obj-y += gnss/"):
            with self.subTest(needle=needle):
                txt = dict(GOOD)
                txt[INJECT] = GOOD[INJECT].replace(needle, "X")
                self.assertTrue(CHK.check_texts(txt))

    def test_build_pin_flipado(self):
        for sym in ("MTK_CONNSYS_MT6899", "RODIN_CONNSYS_NMEA"):
            with self.subTest(sym=sym):
                self.assertTrue(mut(
                    DEFCONFIG, f"# CONFIG_{sym} is not set",
                    f"CONFIG_{sym}=m"))

    def test_build_negativo_so_em_comentario(self):
        # guarda removida mas needles preservados em comentario
        # nao provam negativo pos-Image: tem que reprovar
        import re as _re
        txt = dict(GOOD)
        mini = _re.sub(
            r"for sym in mtk_connsys_mt6899_probe "
            r"rodin_nmea_parse \\\n\t\t"
            r"rodin_connsys_ownership_check; do\n"
            r"(?:.*\n)*?done\n", "", GOOD[MINI], count=1)
        mini = _re.sub(
            r"for ko in mtk-connsys-mt6899\.ko "
            r"rodin-connsys-nmea\.ko; do\n(?:.*\n)*?done\n",
            "", mini, count=1)
        assert mini != GOOD[MINI]
        txt[MINI] = mini + ("# mtk_connsys_mt6899_probe "
                            "rodin_nmea_parse "
                            "mtk-connsys-mt6899.ko "
                            "rodin-connsys-nmea.ko\n")
        self.assertTrue(CHK.check_texts(txt))

    def test_build_negativo_removido(self):
        for needle in ("mtk_connsys_mt6899_probe",
                       "rodin_nmea_parse",
                       "rodin_connsys_ownership_check",
                       "mtk-connsys-mt6899.ko",
                       "rodin-connsys-nmea.ko"):
            with self.subTest(needle=needle):
                txt = dict(GOOD)
                txt[MINI] = GOOD[MINI].replace(needle, "X")
                self.assertTrue(CHK.check_texts(txt))

    def test_build_latent_reintroduzido(self):
        for sym in ("MTK_CONNSYS_MT6899", "RODIN_CONNSYS_NMEA"):
            with self.subTest(sym=sym):
                txt = dict(GOOD)
                txt[MINI] = GOOD[MINI] + f'\t"{sym}|x|y|z.c"\n'
                self.assertTrue(CHK.check_texts(txt))

    def test_build_strict_e_assert_removidos(self):
        for needle in ("# CONFIG_MTK_CONNSYS_MT6899 is not set",
                       "# CONFIG_RODIN_CONNSYS_NMEA is not set",
                       'test -s "$OUT/$obj"',
                       'readelf -h "$OUT/$obj"'):
            with self.subTest(needle=needle):
                txt = dict(GOOD)
                txt[MINI] = GOOD[MINI].replace(needle, "X")
                self.assertTrue(CHK.check_texts(txt))


if __name__ == "__main__":
    unittest.main()
