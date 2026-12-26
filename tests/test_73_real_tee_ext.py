"""Lane1892: TEE/OPTEE/fingerprint estrangeiro fail-closed.

NAO-FLASHABLE, HW=0, zero enroll. Base tinha TEE=y+OPTEE=y e o
checker chamava isso de "inert"; clientes estrangeiros com
default-y/m invisivel (TEE_DMABUF_HEAPS, TRUSTED_KEYS_TEE,
AMDTEE, QCOM_PAS_TEE) nem apareciam no defconfig. Pin exato nos
3 espelhos + checker ligado no mini-build (job Image) ou FAIL.
Substring legitimo: NETFILTER_XT_TARGET_TEE=y (iptables) fica.
"""
import importlib.util
import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parent.parent
CFG = ROOT / "arch/arm64/configs"
spec = importlib.util.spec_from_file_location(
    "chk_fp", ROOT / "scripts/check_fingerprint_disabled.py")
chk = importlib.util.module_from_spec(spec)
spec.loader.exec_module(chk)


def texts():
    return {f.name: f.read_text() for f in sorted(CFG.iterdir())
            if f.is_file()}


class TeeExt(unittest.TestCase):
    def test_base_pins_exatos_e_checker_ligado(self):
        self.assertEqual(chk.check_tee_config_texts(texts()), [])
        mini = (ROOT / "scripts/ci/mini-build.sh").read_text()
        self.assertIn("check_fingerprint_disabled.py", mini)
        # substring trap nao pode ser pinado por engano
        self.assertIn("CONFIG_NETFILTER_XT_TARGET_TEE=y",
                      texts()["rodin_defconfig"])

    def test_mutacoes_reprovam(self):
        muts = []
        for sym in chk.TEE_OFF:  # religa cada um no defconfig
            t = texts()
            t["rodin_defconfig"] = t["rodin_defconfig"].replace(
                f"# CONFIG_{sym} is not set", f"CONFIG_{sym}=y")
            muts.append((f"religa {sym}", t))
        t = texts()  # remove pin (default invisivel volta)
        t["seed-off.config"] = t["seed-off.config"].replace(
            "# CONFIG_TEE_DMABUF_HEAPS is not set\n", "")
        muts.append(("remove pin seed", t))
        t = texts()  # pin falso em comentario / substring
        t["rodin_defconfig"] = t["rodin_defconfig"].replace(
            "# CONFIG_TEE is not set",
            "# ver CONFIG_TEE is not set aqui")
        muts.append(("pin em comentario", t))
        t = texts()  # duplicado last-wins
        t["rodin-73-power-failclosed.config"] += "CONFIG_OPTEE=m\n"
        muts.append(("fragmento religa OPTEE", t))
        t = texts()  # outro fragmento qualquer
        t["rodin-73-usb.config"] += "CONFIG_QCOMTEE=y\n"
        muts.append(("outro fragmento QCOMTEE", t))
        t = texts()  # malformado escapa de regex =y simples
        t["rodin_defconfig"] += "CONFIG_ARM_FFA_TRANSPORT =y\n"
        muts.append(("malformado FFA", t))
        t = texts()
        t["rodin_defconfig"] += "CONFIG_FINGERPRINT_GOODIX=y\n"
        muts.append(("fingerprint generico", t))
        t = texts()
        del t["rodin-73-power-failclosed.config"]
        muts.append(("fragmento ausente", t))
        for name, t in muts:
            with self.subTest(name=name):
                self.assertNotEqual(chk.check_tee_config_texts(t), [])


if __name__ == "__main__":
    unittest.main()
