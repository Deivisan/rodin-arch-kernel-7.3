#!/usr/bin/env python3
"""Lane12: fonte unica defconfig x 61 fragmentos, checker lane07 PASS.

NAO-FLASHABLE, HW=0. Inclui mutacao: reverter qualquer uma das 12
divergencias (11 simbolos; THERMAL_NETLINK em 2 fragmentos) ou religar
perigoso tem que dar FAIL no checker da lane07.
"""
import pathlib, re, shutil, subprocess, sys, tempfile, unittest

HERE = pathlib.Path(__file__).resolve().parent.parent
CONFIGS = HERE / "arch/arm64/configs"
DEFCONFIG = CONFIGS / "rodin_defconfig"
CHECKER = HERE / "scripts/check_defconfig_perigoso.py"
BASE = None  # base consolidado nao vai ao repo; controles abaixo sao explicitos

# simbolo -> (valor reconciliado, fragmentos que o espelham)
RECONCILIADO = {
    "CPU_FREQ_GOV_POWERSAVE": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "CPU_FREQ_GOV_ONDEMAND": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "CPU_FREQ_GOV_CONSERVATIVE": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "THERMAL_NETLINK": ("y", ["rodin-73-cpufreq-cooling.config",
                              "rodin-73-power-failclosed.config"]),
    "MTK_THERMAL": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "GENERIC_ADC_THERMAL": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "THERMAL_STATISTICS": ("n", ["rodin-73-cpufreq-cooling.config"]),
    "I2C_MT65XX": ("m", ["rodin-73-i2c-spi.config"]),
    "SPI_MT65XX": ("m", ["rodin-73-i2c-spi.config"]),
    "IIO": ("n", ["rodin-73-scp-sensorhub.config"]),
    "INTERCONNECT": ("n", ["rodin-73-interconnect.config"]),
}
CASCATA_IIO = ["MAX9611", "MEDIATEK_MT6577_AUXADC", "TI_ADS1015",
               "XILINX_XADC", "IIO_CROS_EC_SENSORS_CORE",
               "IIO_CROS_EC_SENSORS", "IIO_ST_LSM6DSX",
               "IIO_CROS_EC_LIGHT_PROX", "SENSORS_ISL29018", "VCNL4000",
               "IIO_ST_MAGN_3AXIS", "IIO_FORMAT_KUNIT_TEST",
               "IIO_CROS_EC_BARO", "MPL3115"]

def parse(path):
    d, dup = {}, []
    for line in pathlib.Path(path).read_text().splitlines():
        m = re.match(r"CONFIG_([A-Za-z0-9_]+)=(.*)$", line)  # MT76x0U/x2U/x2E minusculos
        n = re.match(r"# CONFIG_([A-Za-z0-9_]+) is not set$", line)
        if m:
            sym, val = m.group(1), m.group(2)
        elif n:
            sym, val = n.group(1), "n"
        else:
            continue
        if sym in d:
            dup.append(sym)
        d[sym] = val
    return d, dup

def run_checker(seed, fragments):
    r = subprocess.run([sys.executable, str(CHECKER), "--seed", str(seed),
                        "--fragments", str(fragments)],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr

class Lane12(unittest.TestCase):
    def test_checker_lane07_pass_fragmentos(self):
        rc, out = run_checker(DEFCONFIG, CONFIGS)
        self.assertEqual(rc, 0, out)
        self.assertIn("PASS", out)
        self.assertIn("perigosos_on=0", out)

    def test_64_fragmentos_e_espelhos(self):
        frags = sorted(CONFIGS.glob("rodin-73-*.config"))
        self.assertEqual(len(frags), 64)
        d, dup = parse(DEFCONFIG)
        self.assertEqual(dup, [])
        espelhos = 0
        for sym, (val, names) in RECONCILIADO.items():
            self.assertEqual(d.get(sym), val, sym)
            for name in names:
                fd, fdup = parse(CONFIGS / name)
                self.assertEqual(fdup, [], name)
                self.assertEqual(fd.get(sym), val, f"{name} {sym}")
                espelhos += 1
        self.assertEqual(espelhos, 12)

    def test_cascata_iio_e_perigosos_off(self):
        d, _ = parse(DEFCONFIG)
        for sym in CASCATA_IIO:
            self.assertEqual(d.get(sym), "n", sym)
        for sym, val in d.items():
            if sym.startswith(("KEXEC", "MTD")) or sym in (
                    "MAGIC_SYSRQ", "SCSI_UFS_BSG", "NVMEM_MTK_EFUSE"):
                self.assertEqual(val, "n", sym)
        self.assertEqual(d.get("KEXEC"), "n")  # explicito lane07/12

    def test_sem_simbolo_inventado(self):
        # Contagem fechada no HEAD noite-0650: 2044 simbolos (lote noite-0753: +MTK_MT6899_SUSPEND_RODIN).
        d, dup = parse(DEFCONFIG)
        self.assertEqual(dup, [])
        self.assertEqual(len(d), 2076)  # +3 pins lote B (GPS_GATE/BATTERY_DIAG/WDT_RODIN)

    def test_mutacao_cada_divergencia_falha(self):
        for sym, (val, _names) in RECONCILIADO.items():
            with tempfile.TemporaryDirectory() as td:
                td = pathlib.Path(td)
                for f in CONFIGS.glob("rodin-73-*.config"):
                    shutil.copy(f, td / f.name)
                texto = DEFCONFIG.read_text()
                atual = (f"# CONFIG_{sym} is not set" if val == "n"
                         else f"CONFIG_{sym}={val}")
                mutado = f"CONFIG_{sym}=y" if val != "y" else \
                    f"# CONFIG_{sym} is not set"
                assert atual in texto, sym
                seed = td / "rodin_defconfig"
                seed.write_text(texto.replace(atual, mutado, 1))
                rc, out = run_checker(seed, td)
                self.assertEqual(rc, 1, f"{sym}: {out}")
                self.assertIn(sym, out)

    def test_mutacao_perigoso_falha(self):
        with tempfile.TemporaryDirectory() as td:
            seed = pathlib.Path(td) / "rodin_defconfig"
            seed.write_text(DEFCONFIG.read_text().replace(
                "# CONFIG_KEXEC is not set", "CONFIG_KEXEC=y", 1))
            rc, out = run_checker(seed, CONFIGS)
            self.assertEqual(rc, 1, out)

    def test_seed_off_espelho(self):
        d, _ = parse(DEFCONFIG)
        s, sdup = parse(CONFIGS / "seed-off.config")
        self.assertEqual(sdup, [])
        self.assertEqual(s, d)

if __name__ == "__main__":
    unittest.main(verbosity=2)
