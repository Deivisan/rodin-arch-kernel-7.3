#!/usr/bin/env python3
"""Lane7 GPU Panthor + camera: probe guards fail-closed (HW=0).

NAO-FLASHABLE. Holes closed here, all in probe description checks
(nothing is acquired, mapped or enabled by either skeleton):

GPU skeleton (rodin_mt6899_gpu.c):
  * probe never verified the compatible: a manual bind
    (driver_override/bind) could run it on the real Panthor node
    mediatek,mt6899-mali, which the skeleton must never bind;
  * reg validation read the first 4 cells only: a second range
    appended to reg passed as the binding range;
  * a provider phandle pointing at a disabled provider node
    counted as present, clearing the deferral for a provider
    that cannot serve.

Camera skeleton (rodin_camera.c):
  * phys/clocks/*-supply counted as described by property length
    alone: clocks = <0> or a dangling phandle cleared the
    missing-provider mask and the log blamed only the ISP;
  * assigned-clocks*/operating-points-v2/mboxes/interconnects/
    memory-region/firmware-name were not arming properties, so
    describing them was not refused as binding drift.

Mutants: removing any guard token in memory must FAIL the same
check that passes on the real sources.
"""
import pathlib
import re
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
GPU = "drivers/gpu/rodin-mt6899-gpu/rodin_mt6899_gpu.c"
CAM = ("drivers/media/platform/mediatek/mt6899-rodin-camera/"
       "rodin_camera.c")
ARMING = ("assigned-clocks", "assigned-clock-rates",
          "assigned-clock-parents", "operating-points-v2",
          "mboxes", "interconnects", "memory-region",
          "firmware-name")


def strip_comments(text):
    return re.sub(r"/\*.*?\*/|//[^\n]*", "", text, flags=re.S)


def check(gpu, cam):
    """Return list of violations for the two skeleton sources."""
    bad = []
    g = strip_comments(gpu)
    c = strip_comments(cam)
    probe = g[g.find("rodin_mt6899_gpu_probe("):]
    compat = probe.find(
        'of_device_is_compatible(np,\n\t\t\t\t\t'
        '"mediatek,mt6899-mali-gpu-skeleton")')
    if compat < 0:
        compat = probe.find("of_device_is_compatible")
    if compat < 0 or "mediatek,mt6899-mali-gpu-skeleton" not in probe:
        bad.append("gpu probe: sem recusa de compatible != skeleton "
                   "(bind manual no no Panthor real)")
    resolve = probe.find("rodin_mt6899_gpu_provider_resolves(np,")
    if 0 <= resolve < compat:
        bad.append("gpu probe: compatible checado depois dos providers")
    if "of_get_property(np, \"reg\", &len)" not in g or \
            "len != (int)sizeof(cells)" not in g:
        bad.append("gpu reg: comprimento exato nao exigido "
                   "(range extra passa)")
    helper = g[g.find("rodin_mt6899_gpu_provider_resolves("):
               g.find("rodin_mt6899_gpu_reg_valid(")]
    if "of_device_is_available(provider)" not in helper:
        bad.append("gpu provider: phandle p/ provider disabled "
                   "conta como presente")
    described = c[c.find("rodin_camera_prop_described("):
                  c.find("rodin_camera_name_is_supply(")]
    if "of_parse_phandle(node, name, 0)" not in described or \
            "of_device_is_available(provider)" not in described or \
            "of_node_put(provider)" not in described:
        bad.append("camera provider: descrito por tamanho, sem "
                   "resolver phandle habilitado (<0> passa)")
    supply = c[c.find("rodin_camera_has_supply("):
               c.find("rodin_camera_arming_props")]
    if "rodin_camera_prop_described(node, prop->name)" not in supply:
        bad.append("camera supply: *-supply sem resolver phandle")
    for prop in ARMING:
        if f'"{prop}"' not in c:
            bad.append(f"camera arming: {prop} nao recusado")
    return bad


class Lane7GpuCameraProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gpu = (ROOT / GPU).read_text()
        cls.cam = (ROOT / CAM).read_text()

    def test_fontes_reais_passam(self):
        self.assertEqual(check(self.gpu, self.cam), [])

    def test_mutantes_falham(self):
        mutants = [
            ("gpu-compat", self.gpu.replace(
                "of_device_is_compatible", "of_device_is_available"),
             self.cam),
            ("gpu-reg-len", self.gpu.replace(
                "len != (int)sizeof(cells)", "len < 0"), self.cam),
            ("gpu-provider-avail", self.gpu.replace(
                "of_device_is_available(provider)", "true"),
             self.cam),
            ("cam-phandle", self.gpu, self.cam.replace(
                "of_parse_phandle(node, name, 0)", "NULL")),
            ("cam-supply", self.gpu, self.cam.replace(
                "rodin_camera_prop_described(node, prop->name)",
                "true")),
        ]
        for prop in ARMING:
            mutants.append((f"cam-arming-{prop}", self.gpu,
                            self.cam.replace(f'"{prop}",', "")))
        for name, gpu, cam in mutants:
            with self.subTest(mutant=name):
                self.assertNotEqual(
                    check(gpu, cam), [],
                    f"mutante {name} passou (fail-open)")


if __name__ == "__main__":
    unittest.main()
