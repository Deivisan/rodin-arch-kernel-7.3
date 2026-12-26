"""APU/NPU estrangeiro residual fail-closed (NAO-FLASHABLE, HW=0).

Regressao: CONFIG_RPMSG_QCOM_GLINK_RPM=y + CONFIG_RPMSG_VIRTIO=y
selecionavam RPMSG invisivel (sem linha CONFIG_RPMSG) e armavam
CONFIG_CROS_EC_RPMSG=m, sem pin de DRM_ACCEL/Ethos-U/Rocket/QAIC;
o checker APU passava e o mini-build nem o chamava.
"""
import pathlib
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
OFF = ["CONFIG_MTK_APUSYS_SUPPORT", "CONFIG_MTK_APUSYS_MDLA_SUPPORT",
       "CONFIG_MTK_APUSYS_VPU", "CONFIG_REMOTEPROC", "CONFIG_DRM_ACCEL",
       "CONFIG_DRM_ACCEL_ARM_ETHOSU", "CONFIG_DRM_ACCEL_QAIC",
       "CONFIG_DRM_ACCEL_ROCKET", "CONFIG_RPMSG", "CONFIG_RPMSG_QCOM_GLINK",
       "CONFIG_RPMSG_QCOM_GLINK_RPM", "CONFIG_RPMSG_VIRTIO",
       "CONFIG_CROS_EC_RPMSG"]


class TestApuEstrangeiro(unittest.TestCase):
    def test_pins_espelhados_ancorados(self):
        for rel in ("arch/arm64/configs/rodin_defconfig",
                    "arch/arm64/configs/rodin-73-apu.config"):
            text = (ROOT / rel).read_text()
            for sym in OFF:
                self.assertRegex(text, rf"(?m)^# {sym} is not set$", rel)
                self.assertNotRegex(text, rf"(?m)^{sym}=[ym]$", rel)

    def test_checker_chamado_no_mini_build_e_passa(self):
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check-rodin-apu-iommu-power.py", mini)
        r = subprocess.run(
            [sys.executable,
             str(ROOT / "scripts/check-rodin-apu-iommu-power.py"), str(ROOT)],
            capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
