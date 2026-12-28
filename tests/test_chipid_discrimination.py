#!/usr/bin/env python3
"""orch3-04: discriminacao chip-id FT3683G fail-closed (negativos).

Le a base consolidada somente-leitura e exercita chipid_model.py.
O descritor usado nos testes do modelo e SINTETICO (rotulado): nao
descreve registrador/valor real nenhum. Arquivo ausente/vazio da
base = falha, nunca skip.

Uso: python3 test_chipid_discrimination.py [-v]
"""
import pathlib
import re
import unittest

import chipid_model as m

LANE = pathlib.Path(__file__).resolve().parent
BASE = LANE.parent

FILES = {
    "c": "drivers/input/touchscreen/focaltech-ft3683g.c",
    "h": "drivers/input/touchscreen/focaltech-ft3683g.h",
    "dtsi_focal": "arch/arm64/boot/dts/mediatek/mt6899-touch-focaltech.dtsi",
    "dtsi_goodix": "arch/arm64/boot/dts/mediatek/mt6899-touch-goodix.dtsi",
    "cfg": "arch/arm64/configs/rodin-73-display-touch.config",
}


def load(key):
    path = BASE / FILES[key]
    if not path.is_file():
        raise AssertionError(f"fonte ausente na base: {path}")
    text = path.read_text(encoding="utf-8")
    if not text.strip():
        raise AssertionError(f"fonte vazia na base: {path}")
    return text


def strip_comments(text):
    if not isinstance(text, str) or not text.strip():
        raise AssertionError("entrada vazia/nao-texto: fail-closed")
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//[^\n]*", "", text)


def compatibles_claimed(code):
    return re.findall(r'\.compatible\s*=\s*"([^"]+)"', code)


def hw_api_hits(code):
    banned = (
        r"spi_(?:write|read|sync|async|transfer|write_then_read)\b",
        r"\bgpio\w*\s*\(", r"\bgpiod_\w+\s*\(",
        r"regulator_\w+\s*\(", r"request_(?:threaded_)?irq\s*\(",
        r"devm_\w+\s*\(", r"input_\w+\s*\(",
        r"clk_\w+\s*\(", r"pinctrl_\w+\s*\(",
    )
    return [b for b in banned if re.search(b, code)]


def status_values(code):
    return re.findall(r'status\s*=\s*"([^"]+)"\s*;', code)


# --- fixtures do modelo (SINTETICAS, nao sao hardware) ----------------
SYNTH_SHA = "a" * 64


def synth_descriptor(**over):
    """Descritor sintetico p/ testar a logica. Valores inventados de
    proposito e rotulados: NUNCA copiar para driver/DT."""
    kw = dict(reg=0x5A, expected=0x3683, mask=0xFFFF, read_len=2,
              byte_order="big",
              power_steps=("synth-power-on", "synth-reset-release"),
              source_path="SYNTHETIC-fixture-not-vendor",
              source_line=1, source_sha256=SYNTH_SHA,
              safe_on_goodix=True)
    kw.update(over)
    return m.VendorChipIdDescriptor(**kw)


def ok_ctx(**over):
    kw = dict(node_status="okay", claimed_compatible=m.FOCAL_COMPATIBLE,
              enable_authorized=True, irq_armed=False,
              board_contract_ok=True)
    kw.update(over)
    return m.ProbeContext(**kw)


class Recorder:
    def __init__(self, raw=b"\x36\x83", exc=None):
        self.raw, self.exc = raw, exc
        self.reads = self.ups = self.downs = 0

    def read_id(self, desc):
        self.reads += 1
        if self.exc:
            raise self.exc
        return self.raw

    def power_up(self, steps):
        self.ups += 1

    def power_down(self):
        self.downs += 1

    def run(self, ctx, desc):
        return m.discriminate(ctx, desc, self.read_id,
                              self.power_up, self.power_down)


class BaseInvariants(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = {k: load(k) for k in FILES}
        cls.c = strip_comments(cls.raw["c"])
        cls.dtsi_f = strip_comments(cls.raw["dtsi_focal"])
        cls.dtsi_g = strip_comments(cls.raw["dtsi_goodix"])

    def test_only_focal_compatible_never_xiaomi(self):
        # Match table so focal: xiaomi,touch-spi (compartilhado,
        # pode ser Goodix) nunca e reivindicado p/ bind. A unica
        # mencao permitida e a rejeicao explicita no probe:
        # rodin_touch_claim_check(FT3683G, shared, goodix, focal)
        # reprova shared+vendor e shared-only (ver dual.h).
        self.assertEqual(compatibles_claimed(self.c), ["focaltech,ft3683g"])
        self.assertNotRegex(
            self.c, r'\.compatible\s*=\s*"xiaomi,touch-spi"')
        self.assertNotIn("xiaomi,touch-spi", strip_comments(self.raw["h"]))
        flat = re.sub(r"\s+", " ", self.c)
        claim = ('rodin_touch_claim_check(RODIN_TOUCH_FOCALTECH_FT3683G, '
                 'of_device_is_compatible(np, "xiaomi,touch-spi"), '
                 'of_device_is_compatible(np, "goodix,gt9916r"), '
                 'of_device_is_compatible(np, "focaltech,ft3683g"))')
        self.assertEqual(flat.count(claim), 1, claim)
        self.assertEqual(flat.count('"xiaomi,touch-spi"'), 1)
        # Rejeicao antes de validar board/hardware qualquer.
        probe = flat[flat.index("ft3683g_probe"):]
        self.assertLess(probe.index("rodin_touch_claim_check"),
                        probe.index("ft3683g_validate_board"))
        self.assertIn("if (ret) return ret;",
                      probe[probe.index("rodin_touch_claim_check"):])

    def test_probe_fail_closed_enodev_no_success_path(self):
        self.assertIn("return -ENODEV;", self.c)
        probe = self.c[self.c.index("ft3683g_probe"):]
        self.assertNotIn("return 0", probe)

    def test_no_hardware_api_no_hex_register(self):
        self.assertEqual(hw_api_hits(self.c), [])
        self.assertNotRegex(self.c, r"0x[0-9a-fA-F]+")
        self.assertNotRegex(strip_comments(self.raw["h"]), r"0x[0-9a-fA-F]+")

    def test_chip_id_gap_documented_not_invented(self):
        for needle in ("NOT known", "chip-ID", "register map", "Goodix"):
            self.assertIn(needle, self.raw["h"])

    def test_dt_disabled_nao_flashable(self):
        self.assertEqual(status_values(self.dtsi_f), ["disabled"])
        self.assertTrue(status_values(self.dtsi_g))
        self.assertEqual(set(status_values(self.dtsi_g)), {"disabled"})
        self.assertIn("NAO-FLASHABLE", self.raw["dtsi_focal"])
        # Fragmento focal nao adiciona compatible (nao muda binding).
        self.assertNotRegex(self.dtsi_f, r"compatible\s*=")

    def test_config_module_only_vendor_off(self):
        self.assertIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m", self.raw["cfg"])
        self.assertNotIn("CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=y", self.raw["cfg"])
        self.assertIn("# CONFIG_TOUCHSCREEN_FOCALTECH_TOUCH is not set",
                      self.raw["cfg"])


class ModelGates(unittest.TestCase):
    """Cada gate: -ENODEV/-EINVAL com ZERO transacao e zero power."""

    def assert_blocked(self, ctx, desc, errno=m.ENODEV):
        r = Recorder()
        verdict, err, n = r.run(ctx, desc)
        self.assertEqual((err, n), (errno, 0))
        self.assertEqual((r.reads, r.ups, r.downs), (0, 0, 0))
        self.assertIsNot(verdict, m.Verdict.FOCAL_MATCH)

    def test_today_disabled_no_authorization(self):
        # Estado atual da arvore: disabled, sem OK, sem descritor.
        self.assert_blocked(ok_ctx(node_status="disabled",
                                   enable_authorized=False), None)
        self.assert_blocked(ok_ctx(node_status="disabled"), synth_descriptor())
        self.assert_blocked(ok_ctx(enable_authorized=False), synth_descriptor())

    def test_claiming_xiaomi_touch_spi_blocked(self):
        self.assert_blocked(ok_ctx(claimed_compatible="xiaomi,touch-spi"),
                            synth_descriptor())
        self.assert_blocked(ok_ctx(claimed_compatible=""), synth_descriptor())
        self.assert_blocked(ok_ctx(claimed_compatible=None),
                            synth_descriptor(), m.EINVAL)

    def test_board_contract_and_irq_gates(self):
        self.assert_blocked(ok_ctx(board_contract_ok=False),
                            synth_descriptor(), m.EINVAL)
        self.assert_blocked(ok_ctx(irq_armed=True), synth_descriptor())

    def test_context_type_confusion(self):
        self.assert_blocked(ok_ctx(enable_authorized=1), synth_descriptor(),
                            m.EINVAL)
        self.assert_blocked(ok_ctx(irq_armed="false"), synth_descriptor(),
                            m.EINVAL)
        self.assert_blocked("not-a-ctx", synth_descriptor(), m.EINVAL)
        self.assert_blocked(None, synth_descriptor(), m.EINVAL)

    def test_no_descriptor_zero_transaction(self):
        # O bloqueador real de hoje: sem fonte vendor, nem tenta ler.
        self.assert_blocked(ok_ctx(), None)
        self.assert_blocked(ok_ctx(), "descriptor-string")
        self.assert_blocked(ok_ctx(), {"reg": 1})


class DescriptorNegatives(unittest.TestCase):
    def assert_invalid(self, desc):
        self.assertTrue(m.validate_descriptor(desc), desc)
        r = Recorder()
        verdict, err, n = r.run(ok_ctx(), desc)
        self.assertEqual((err, n, r.reads, r.ups), (m.ENODEV, 0, 0, 0))

    def test_provenance_required(self):
        self.assert_invalid(synth_descriptor(source_path=""))
        self.assert_invalid(synth_descriptor(source_path="   "))
        self.assert_invalid(synth_descriptor(source_path=None))
        self.assert_invalid(synth_descriptor(source_line=0))
        self.assert_invalid(synth_descriptor(source_line=-3))
        self.assert_invalid(synth_descriptor(source_sha256=""))
        self.assert_invalid(synth_descriptor(source_sha256="xyz"))
        self.assert_invalid(synth_descriptor(source_sha256="A" * 64))
        self.assert_invalid(synth_descriptor(source_sha256="a" * 63))

    def test_safe_on_goodix_must_be_proven_true(self):
        self.assert_invalid(synth_descriptor(safe_on_goodix=False))
        self.assert_invalid(synth_descriptor(safe_on_goodix=1))
        self.assert_invalid(synth_descriptor(safe_on_goodix="yes"))

    def test_numeric_negatives(self):
        self.assert_invalid(synth_descriptor(reg=-1))
        self.assert_invalid(synth_descriptor(reg=True))     # bool != int
        self.assert_invalid(synth_descriptor(reg="0x5A"))
        self.assert_invalid(synth_descriptor(mask=0))
        self.assert_invalid(synth_descriptor(mask=0x1FFFF))  # > leitura
        self.assert_invalid(synth_descriptor(expected=-1))
        self.assert_invalid(synth_descriptor(expected=0x10000))
        # expected com bits fora da mask: comparacao impossivel
        self.assert_invalid(synth_descriptor(mask=0xFF00, expected=0x3683))
        self.assert_invalid(synth_descriptor(read_len=0))
        self.assert_invalid(synth_descriptor(read_len=9))
        self.assert_invalid(synth_descriptor(read_len=2.0))

    def test_power_steps_required(self):
        self.assert_invalid(synth_descriptor(power_steps=()))
        self.assert_invalid(synth_descriptor(power_steps=None))
        self.assert_invalid(synth_descriptor(power_steps=("ok", "")))
        self.assert_invalid(synth_descriptor(power_steps="synth"))


class ReadNegatives(unittest.TestCase):
    """Leitura ruim: exatamente 1 transacao, power-down, -ENODEV."""

    def assert_read_fails(self, raw=None, exc=None, verdict=m.Verdict.UNKNOWN):
        r = Recorder(raw=raw, exc=exc)
        v, err, n = r.run(ok_ctx(), synth_descriptor())
        self.assertEqual((v, err, n), (verdict, m.ENODEV, 1))
        self.assertEqual((r.reads, r.ups, r.downs), (1, 1, 1))

    def test_match_is_only_success(self):
        r = Recorder(raw=b"\x36\x83")
        v, err, n = r.run(ok_ctx(), synth_descriptor())
        self.assertEqual((v, err, n), (m.Verdict.FOCAL_MATCH, 0, 1))
        self.assertEqual((r.reads, r.ups, r.downs), (1, 1, 0))

    def test_masked_match_ignores_unmasked_bits(self):
        desc = synth_descriptor(mask=0xFF00, expected=0x3600)
        r = Recorder(raw=b"\x36\xff")
        v, err, _ = r.run(ok_ctx(), desc)
        self.assertEqual((v, err), (m.Verdict.FOCAL_MATCH, 0))

    def test_mismatch_is_not_focal(self):
        self.assert_read_fails(raw=b"\x99\x16", verdict=m.Verdict.NOT_FOCAL)
        self.assert_read_fails(raw=b"\x36\x84", verdict=m.Verdict.NOT_FOCAL)

    def test_zero_and_ff_prove_nothing(self):
        self.assert_read_fails(raw=b"\x00\x00")   # assinatura da storm
        self.assert_read_fails(raw=b"\xff\xff")   # bus flutuando

    def test_short_long_and_wrong_type(self):
        self.assert_read_fails(raw=b"\x36")
        self.assert_read_fails(raw=b"")
        self.assert_read_fails(raw=b"\x36\x83\x00")
        self.assert_read_fails(raw=None)
        self.assert_read_fails(raw="3683")
        self.assert_read_fails(raw=0x3683)
        self.assert_read_fails(raw=True)

    def test_bus_error_exception_no_retry(self):
        self.assert_read_fails(exc=OSError("spi timeout"))
        self.assert_read_fails(exc=RuntimeError("bus error"))


class NegativeMutations(unittest.TestCase):
    """Detectores pegam mutacoes perigosas na base."""

    @classmethod
    def setUpClass(cls):
        cls.c = strip_comments(load("c"))
        cls.dtsi_f = strip_comments(load("dtsi_focal"))

    def test_mutation_claim_xiaomi_detected(self):
        mut = self.c.replace('"focaltech,ft3683g"', '"xiaomi,touch-spi"')
        self.assertNotEqual(compatibles_claimed(mut), ["focaltech,ft3683g"])

    def test_mutation_status_okay_detected(self):
        mut = self.dtsi_f.replace('"disabled"', '"okay"')
        self.assertEqual(status_values(mut), ["okay"])

    def test_mutation_probe_success_detected(self):
        mut = self.c.replace("return -ENODEV;", "return 0;")
        self.assertNotIn("return -ENODEV;", mut)

    def test_mutation_hex_register_and_hw_api_detected(self):
        self.assertRegex(self.c + "\n#define REG_ID 0xA3\n", r"0x[0-9a-fA-F]+")
        for snippet in ("spi_write_then_read(s, tx, 1, rx, 2);",
                        "request_threaded_irq(9, NULL, h, 0, n, d);",
                        "gpiod_set_value(g, 1);",
                        "regulator_enable(r);"):
            self.assertTrue(hw_api_hits(self.c + snippet), snippet)

    def test_empty_and_wrong_type_fail_closed(self):
        for bad in ("", "   ", None, 0, False, b"bytes"):
            with self.assertRaises(AssertionError):
                strip_comments(bad)


if __name__ == "__main__":
    unittest.main(verbosity=2)
