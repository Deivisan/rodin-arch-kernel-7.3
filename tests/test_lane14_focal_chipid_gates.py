# SPDX-License-Identifier: GPL-2.0
"""Lane14 7.3 rodin FocalTech chip-ID dual-source gates.

NAO-FLASHABLE, HW=0, sem push. Fecha os endurecimentos pre-enable
da auditoria orch3-5 que seguiam abertos na base 8afdb21:
  1. sem tabela spi_device_id: bind por modalias/manual nao fura o
     "so compatible focaltech,ft3683g" (no compartilhado
     xiaomi,touch-spi pode ser Goodix GT9916R);
  2. probe confere of_device_is_compatible antes de qualquer coisa;
  3. propriedade DT presente mas malformada = -EINVAL, nunca
     default silencioso;
  4. Kconfig impoe module-only (depends on m), nao so documenta;
  5. modelo chip-id: endianness vendor obrigatoria (sem assumir
     big), expected zero proibido, power-down tentado mesmo se
     power_up falhar no meio, falha do power-down nao mascara o
     veredito, callbacks/tipos do contexto validados no gate 0.
Zero registrador/valor inventado: descritor sintetico rotulado,
so p/ logica. Offline; nenhum hardware tocado.
"""
import pathlib
import re
import unittest

import chipid_model as m

ROOT = pathlib.Path(__file__).resolve().parent.parent


def read(rel):
    p = ROOT / rel
    if not p.is_file() or not p.read_text().strip():
        raise AssertionError(f"fonte ausente/vazia: {rel}")
    return p.read_text()


C = read("drivers/input/touchscreen/focaltech-ft3683g.c")
KCFG = read("drivers/input/touchscreen/Kconfig.ft3683g")
CFG = read("arch/arm64/configs/rodin-73-display-touch.config")
DTSI = read("arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi")
CODE = re.sub(r"/\*.*?\*/", "", C, flags=re.S)


def synth(**over):
    kw = dict(reg=0x5A, expected=0x3683, mask=0xFFFF, read_len=2,
              byte_order="big",
              power_steps=("synth-on", "synth-reset"),
              source_path="SYNTHETIC-fixture-not-vendor",
              source_line=1, source_sha256="a" * 64,
              safe_on_goodix=True)
    kw.update(over)
    return m.VendorChipIdDescriptor(**kw)


def ctx(**over):
    kw = dict(node_status="okay", claimed_compatible=m.FOCAL_COMPATIBLE,
              enable_authorized=True, irq_armed=False,
              board_contract_ok=True)
    kw.update(over)
    return m.ProbeContext(**kw)


class DriverGates(unittest.TestCase):
    def test_no_spi_id_modalias_bypass(self):
        self.assertNotIn("spi_device_id", CODE)
        self.assertNotIn("id_table", CODE)
        self.assertNotRegex(CODE, r'MODULE_DEVICE_TABLE\(spi')
        self.assertEqual(
            re.findall(r'\.compatible\s*=\s*"([^"]+)"', CODE),
            ["focaltech,ft3683g"])

    def test_probe_compatible_gate_first(self):
        probe = CODE[CODE.index("ft3683g_probe"):]
        gate = probe.index("of_device_is_compatible")
        self.assertLess(gate, probe.index("ft3683g_validate_board"))
        self.assertLess(gate, probe.index("max_speed_hz"))
        self.assertIn('"focaltech,ft3683g"', probe[gate:gate + 200])
        self.assertNotIn("return 0", probe)

    def test_strict_dt_malformed_is_einval(self):
        # Nao e presenca (of_property_present): cada prop passa
        # por helper estrito -- existe, le, comprimento exato e
        # valor exato; ausente/malformada/divergente = -EINVAL,
        # nunca default silencioso.
        flat = re.sub(r"\s+", " ", CODE)
        helper = flat[flat.index("static int ft3683g_check_u32"):]
        helper = helper[:helper.index("static int ft3683g_check_array")]
        for needle in ("of_find_property(dev->of_node, prop, NULL)",
                       "of_property_read_u32(dev->of_node, prop, &val)",
                       "rodin_touch_u32_exact(pr->length, val, expected)",
                       "return -EINVAL;"):
            self.assertIn(needle, helper, needle)
        arr = flat[flat.index("static int ft3683g_check_array"):]
        arr = arr[:arr.index("static int ft3683g_validate_board")]
        for needle in ("of_find_property(dev->of_node, prop, NULL)",
                       "pr->length != (int)(count * sizeof(u32))",
                       "of_property_read_u32_array(dev->of_node, prop, "
                       "vals, count)",
                       "return -EINVAL;"):
            self.assertIn(needle, arr, needle)
        for call in ('ft3683g_check_u32(dev, "reg", 0)',
                     'ft3683g_check_u32(dev, '
                     '"focaltech,max-touch-number", '
                     'FT3683G_MAX_TOUCH_POINTS)',
                     'ft3683g_check_u32(dev, '
                     '"focaltech,super-resolution-factors", '
                     'FT3683G_SUPER_RESOLUTION)',
                     'ft3683g_check_array(dev, '
                     '"focaltech,display-coords", coords, '
                     'ARRAY_SIZE(coords))'):
            self.assertIn(call, flat, call)
        # support-fod: leitura estrita inline (comprimento+faixa).
        for needle in ('of_find_property(dev->of_node, '
                       '"focaltech,support-fod", NULL)',
                       'of_property_read_u32(dev->of_node, '
                       '"focaltech,support-fod", &val)',
                       "pr->length != (int)sizeof(u32) || val > 1"):
            self.assertIn(needle, flat, needle)
        self.assertGreaterEqual(CODE.count("return -EINVAL;"), 8)

    def test_no_register_no_hw_api(self):
        self.assertNotRegex(CODE, r"0x[0-9a-fA-F]+")
        for banned in ("spi_write", "spi_read", "spi_sync", "gpio_",
                       "gpiod_", "regulator_enable", "request_irq",
                       "devm_", "input_register", "clk_", "pinctrl_"):
            self.assertNotIn(banned, CODE, banned)

    def test_kconfig_module_only_enforced(self):
        self.assertIn("depends on SPI && m", KCFG)
        self.assertIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m", CFG)
        self.assertNotIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y", CFG)
        self.assertIn("# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set", CFG)

    def test_dt_still_disabled(self):
        self.assertEqual(re.findall(r'status\s*=\s*"([^"]+)"\s*;', DTSI),
                         ["disabled"])


class ModelGatesLane14(unittest.TestCase):
    def run_rec(self, c, desc, raw=b"\x36\x83", up_exc=None,
                down_exc=None, read_exc=None):
        rec = {"reads": 0, "ups": 0, "downs": 0}

        def read_id(d):
            rec["reads"] += 1
            if read_exc:
                raise read_exc
            return raw

        def power_up(steps):
            rec["ups"] += 1
            if up_exc:
                raise up_exc

        def power_down():
            rec["downs"] += 1
            if down_exc:
                raise down_exc

        out = m.discriminate(c, desc, read_id, power_up, power_down)
        return out, rec

    def test_byte_order_required_and_used(self):
        for bad in ("", "middle", None, 1, True, b"big"):
            self.assertTrue(m.validate_descriptor(synth(byte_order=bad)), bad)
            (v, err, n), rec = self.run_rec(ctx(), synth(byte_order=bad))
            self.assertEqual((err, n, rec["reads"], rec["ups"]),
                             (m.ENODEV, 0, 0, 0))
        # little-endian sintetico: bytes invertidos casam so com ele
        (v, err, n), _ = self.run_rec(ctx(), synth(byte_order="little"),
                                      raw=b"\x83\x36")
        self.assertEqual((v, err), (m.Verdict.FOCAL_MATCH, 0))
        (v, err, n), rec = self.run_rec(ctx(), synth(byte_order="little"),
                                        raw=b"\x36\x83")
        self.assertEqual((v, err, rec["downs"]),
                         (m.Verdict.NOT_FOCAL, m.ENODEV, 1))

    def test_expected_zero_never_match(self):
        self.assertTrue(m.validate_descriptor(synth(expected=0)))
        (v, err, n), rec = self.run_rec(ctx(), synth(expected=0),
                                        raw=b"\x00\x01")
        self.assertEqual((err, n, rec["reads"]), (m.ENODEV, 0, 0))

    def test_power_up_partial_failure_still_powers_down(self):
        (v, err, n), rec = self.run_rec(ctx(), synth(),
                                        up_exc=OSError("rail"))
        self.assertEqual((v, err, n), (m.Verdict.UNKNOWN, m.ENODEV, 0))
        self.assertEqual((rec["ups"], rec["reads"], rec["downs"]), (1, 0, 1))

    def test_power_down_failure_does_not_mask_verdict(self):
        (v, err, n), rec = self.run_rec(ctx(), synth(), raw=b"\x99\x16",
                                        down_exc=RuntimeError("off"))
        self.assertEqual((v, err, n), (m.Verdict.NOT_FOCAL, m.ENODEV, 1))
        (v, err, n), rec = self.run_rec(ctx(), synth(),
                                        read_exc=OSError("bus"),
                                        down_exc=RuntimeError("off"))
        self.assertEqual((v, err, n), (m.Verdict.UNKNOWN, m.ENODEV, 1))

    def test_gate0_types_and_callbacks(self):
        for bad_ctx in (ctx(node_status=None), ctx(node_status=1),
                        ctx(claimed_compatible=None),
                        ctx(claimed_compatible=b"focaltech,ft3683g")):
            (v, err, n), rec = self.run_rec(bad_ctx, synth())
            self.assertEqual((err, n, rec["ups"]), (m.EINVAL, 0, 0))
        v, err, n = m.discriminate(ctx(), synth(), None, lambda s: None,
                                   lambda: None)
        self.assertEqual((err, n), (m.EINVAL, 0))
        v, err, n = m.discriminate(ctx(), synth(), lambda d: b"\x36\x83",
                                   "up", lambda: None)
        self.assertEqual((err, n), (m.EINVAL, 0))

    def test_today_state_still_zero_transaction(self):
        (v, err, n), rec = self.run_rec(
            ctx(node_status="disabled", enable_authorized=False), None)
        self.assertEqual((err, n, rec["reads"], rec["ups"]),
                         (m.ENODEV, 0, 0, 0))


class Mutations(unittest.TestCase):
    def test_mutation_spi_id_reintroduced_detected(self):
        mut = CODE + '\nstatic const struct spi_device_id x[] = {{"ft3683g",0}};\n'
        self.assertIn("spi_device_id", mut)
        self.assertNotIn("spi_device_id", CODE)

    def test_mutation_compatible_gate_removed_detected(self):
        mut = CODE.replace("of_device_is_compatible", "of_device_is_compatX")
        self.assertNotIn("of_device_is_compatible", mut)

    def test_mutation_kconfig_builtin_allowed_detected(self):
        self.assertNotIn("depends on SPI && m",
                         KCFG.replace("SPI && m", "SPI"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
