#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0
"""Checker executavel da dimensao doc (21 subsistemas) do rodin 7.3.

Regra anti-papel: doc so conta como celula provada se este checker,
executado no CI (ci-guardas), cobrir o subsistema. Para cada um dos 21
subsistemas ele exige, fail-closed:

  1. docs/subsystems/<subsistema>.md existe, nao-vazio, sem placeholder,
     declarando NAO-FLASHABLE e HW=0;
  2. o doc referencia EXATAMENTE o compatible canonico abaixo e esse
     compatible existe de verdade num DTS/DTSI mediatek ou binding;
  3. o doc referencia EXATAMENTE a linha canonica de defconfig abaixo
     e essa linha existe verbatim em arch/arm64/configs/rodin_defconfig
     (inclusive "# CONFIG_X is not set": estado fail-closed tambem e
     artefato, e flip sem atualizar o doc reprova aqui; atribuicao
     duplicada/override do mesmo simbolo tambem reprova, pois no
     Kconfig a ultima vence e o efetivo divergiria do doc);
  4. o doc referencia EXATAMENTE o teste canonico abaixo e esse teste
     existe, nao-vazio, com assert/def test;
  5. compatible/defconfig/teste sao distintos entre subsistemas
     (sem double-count de celula);
  6. o workflow do CI invoca este checker e o teste dele em linha
     ativa (comentario YAML/shell nao conta): checker orfao de CI
     nao prova celula nenhuma;
  7. subsistema com entrada em EXTRA_REFS (sensores, camera): o doc referencia
     driver/binding/DT/fragmento/checker canonicos, cada arquivo
     existe nao-vazio na arvore E contem a ancora semantica verbatim
     (compatible/pin/simbolo) -- ref renomeada, apagada ou esvaziada
     reprova (fail-closed), nao so a string no doc;
  8. nesses docs, TODA referencia entre crases com cara de caminho
     (prefixo conhecido da arvore) tem de existir na arvore: ref
     pendurada citada na prosa tambem reprova.

Qualquer ausencia/divergencia = FAIL com rc=1. Nada aqui autoriza
flash/reboot/UFS: NAO-FLASHABLE, HW=0.
"""

import argparse
import pathlib
import re
import sys

# subsistema -> (compatible, linha exata do rodin_defconfig, teste)
EXPECTED = {
    "boot-dt": ("xiaomi,rodin", "CONFIG_ARCH_MEDIATEK=y",
                "tests/test_check_rodin_dts_integrity.py"),
    "clocks": ("mediatek,mt6899-topckgen", "CONFIG_COMMON_CLK_MT6899=y",
               "tests/test_73_clk_pinctrl_image.py"),
    "pinctrl": ("mediatek,mt6899-pinctrl", "CONFIG_PINCTRL_MT6899=y",
                "tests/test_pinctrl_mt6899.py"),
    "iommu-smi": ("mediatek,mt6899-smi-common",
                  "# CONFIG_MTK_IOMMU is not set",
                  "tests/test_73_real_iommu_smi.py"),
    "display": ("mediatek,mt6899-dsi", "CONFIG_DRM_MEDIATEK=m",
                "tests/test_check_drm_pipeline_disabled.py"),
    "gpu": ("mediatek,mt6899-mali", "CONFIG_DRM_PANTHOR=m",
            "tests/test_check_rodin_gpu_mali_disabled.py"),
    "touch": ("xiaomi,touch-spi", "CONFIG_TOUCHSCREEN_FOCALTECH_FT3683G=m",
              "tests/test_touch_node.py"),
    "audio": ("mediatek,mt6899-audiosys",
              "# CONFIG_SND_SOC_MT6899_AFE is not set",
              "tests/test_rodin_audio_afe_disabled.py"),
    "modem-ccci": ("mediatek,ccci_ccif", "# CONFIG_WWAN is not set",
                   "tests/test_73_real_modem_ext_1918.py"),
    "wifi-bt": ("mediatek,wifi", "# CONFIG_CFG80211 is not set",
                "tests/test_73_real_wireless_ext.py"),
    "gps-connsys": ("mediatek,mt6899-consys",
                    "# CONFIG_MTK_CONNSYS_MT6899 is not set",
                    "tests/test_check_rodin_gps_connsys.py"),
    "camera": ("mediatek,mt6899-camisp",
               "# CONFIG_VIDEO_MTK_CAMSYS is not set",
               "tests/test_rodin_camera_disabled.py"),
    "sensores": ("mediatek,mt6899-sensorhub",
                 "# CONFIG_MTK_SCP_MT6899 is not set",
                 "tests/test_scp_sensorhub_checker.py"),
    "termica-lvts": ("mediatek,mt6899-lvts",
                     "# CONFIG_MTK_MT6899_LVTS_THERMAL is not set",
                     "tests/test_lvts_mt6899.py"),
    "charger": ("mediatek,mt6375-chg", "CONFIG_MFD_MT6375_RODIN=m",
                "tests/test_mt6375_rodin_charger.py"),
    "usb": ("mediatek,mt6899-mtu3", "CONFIG_USB_MTU3=y",
            "tests/test_check_rodin_usb_disabled.py"),
    "ufs": ("mediatek,mt6899-ufshci", "# CONFIG_SCSI_UFS_MEDIATEK is not set",
            "tests/test_rodin_storage_guard.py"),
    "suspend": ("arm,psci-1.0", "# CONFIG_SUSPEND is not set",
                "tests/test_rodin_watchdog_rtc_suspend.py"),
    "opp-cpufreq": ("mediatek,mt6899-cpufreq-hw",
                    "CONFIG_ARM_MEDIATEK_CPUFREQ_HW=m",
                    "tests/test_cpufreq_hw_mt6899.py"),
    "nfc": ("nxp,p61", "CONFIG_NFC=m", "tests/test_rodin_nfc_ese.py"),
    "fingerprint": ("mediatek,goodix-fp", "# CONFIG_TEE is not set",
                    "tests/test_check_fingerprint_disabled.py"),
}


# Refs reais alem das 3 canonicas (label, caminho, ancora verbatim no
# arquivo). Ancora delimitada (aspas/fim-de-linha/atribuicao): rename
# de token (ex.: compatible -v2) nao passa como substring da ancora
# antiga. Sensores primeiro, camera depois: ambos eram template de
# 13 linhas validando so compatible/defconfig/teste, sem provar
# driver/binding/DT/checker. Outro subsistema entra aqui com as
# refs dele + doc completo; sem entrada, vale so a regra 1-6
# (nao fingir cobertura que nao existe).
EXTRA_REFS = {
    "sensores": (
        ("driver", "drivers/iio/sensors/rodin-mt6899-sensors.c",
         '"mediatek,mt6899-rodin-sensors"'),
        ("driver-scp", "drivers/remoteproc/mtk_scp_mt6899.c",
         '"mediatek,mt6899-scp"'),
        ("binding",
         "Documentation/devicetree/bindings/iio/mediatek,mt6899-sensorhub.yaml",
         "const: mediatek,mt6899-sensorhub\n"),
        ("dt", "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi",
         'compatible = "mediatek,mt6899-sensorhub"'),
        ("dt-sensores", "arch/arm64/boot/dts/mediatek/mt6899-sensors.dtsi",
         '"awinic,aw21024_led"'),
        ("fragmento", "arch/arm64/configs/rodin-73-scp-sensorhub.config",
         "# CONFIG_RODIN_MT6899_SENSORS is not set\n"),
        ("checker", "scripts/check-rodin-scp-sensorhub.py",
         'DTSI = "arch/arm64/boot/dts/mediatek/mt6899-scp-sensorhub.dtsi"'),
    ),
    "camera": (
        ("driver",
         "drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera.c",
         '#define RODIN_CAMERA_COMPAT "mediatek,mt6899-rodin-camera"'),
        ("kconfig",
         "drivers/media/platform/mediatek/mt6899-rodin-camera/Kconfig",
         "config VIDEO_MT6899_RODIN_CAMERA\n"),
        ("binding",
         "Documentation/devicetree/bindings/media/mediatek,mt6899-camisp.yaml",
         "const: mediatek,mt6899-camisp\n"),
        ("binding-seninf",
         "Documentation/devicetree/bindings/media/mediatek,seninf-core.yaml",
         "const: mediatek,seninf-core\n"),
        ("dt", "arch/arm64/boot/dts/mediatek/mt6899-camera.dtsi",
         'compatible = "mediatek,mt6899-camisp";'),
        ("fragmento", "arch/arm64/configs/rodin-73-camera.config",
         "# CONFIG_VIDEO_MT6899_RODIN_CAMERA is not set\n"),
        ("checker", "scripts/check-rodin-camera-disabled.py",
         'SKELETON = ("drivers/media/platform/mediatek/"'),
    ),
}
# Prefixos que, entre crases num doc com EXTRA_REFS, sao caminho da
# arvore e nao prosa/simbolo: tem de existir (regra 8).
PATH_PREFIXES = ("arch/", "drivers/", "Documentation/", "scripts/",
                 "tests/", "docs/", "patches/", "include/")

PLACEHOLDER = re.compile(r"\b(TODO|TBD|FIXME|XXX|placeholder)\b", re.I)


def read_text(path):
    return path.read_text(encoding="utf-8", errors="strict")


def has_active_needle(text, needle):
    """True se needle aparece fora de comentario YAML/shell.

    Substring crua aceitava invocacao comentada ("# python3 ..." ou
    "true # python3 ...") como wiring de CI: checker orfao passava
    como invocado. Cortar cada linha no primeiro "#" de comentario
    (inicio da linha ou precedido de espaco) cobre os 4 arquivos de
    wiring; nenhum needle legitimo contem "#".
    """
    for line in text.splitlines():
        code = re.split(r"(?:^|\s)#", line, maxsplit=1)[0]
        if needle in code:
            return True
    return False


def compatible_sources(root):
    """Texto concatenado dos DTS/DTSI mediatek + bindings (fonte real)."""
    chunks = []
    dts_dir = root / "arch/arm64/boot/dts/mediatek"
    if dts_dir.is_dir():
        for p in sorted(dts_dir.iterdir()):
            if p.suffix in (".dts", ".dtsi") and p.is_file():
                chunks.append(read_text(p))
    bindings = root / "Documentation/devicetree/bindings"
    if bindings.is_dir():
        for p in sorted(bindings.rglob("*.yaml")):
            chunks.append(read_text(p))
    return "\n".join(chunks)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parent.parent),
                    help="raiz da arvore (default: pai de scripts/)")
    args = ap.parse_args()
    root = pathlib.Path(args.root)
    errors = []

    if len(EXPECTED) != 21:
        errors.append(f"EXPECTED tem {len(EXPECTED)} subsistemas, esperado 21")
    for idx, label in ((0, "compatible"), (1, "defconfig"), (2, "teste")):
        values = [v[idx] for v in EXPECTED.values()]
        if len(set(values)) != len(values):
            errors.append(f"{label} repetido entre subsistemas (double-count)")

    for name, refs in EXTRA_REFS.items():
        if name not in EXPECTED:
            errors.append(f"EXTRA_REFS p/ subsistema desconhecido: {name}")
        labels = [r[0] for r in refs]
        paths = [r[1] for r in refs]
        if len(set(labels)) != len(labels) or len(set(paths)) != len(paths):
            errors.append(f"{name}: EXTRA_REFS com label/caminho repetido")
        if len(refs) < 5:
            errors.append(f"{name}: EXTRA_REFS raso ({len(refs)} refs, min 5)")

    # CI wiring: checker orfao nao conta. Pos-split ci-* (4bef822):
    # checker roda no ci-guardas; o teste dele entra pela lista
    # explicita do run-lane-tests.sh, invocado pelos 2 shards.
    wiring = (
        (".github/workflows/ci-guardas.yml",
         "python3 scripts/check-rodin-doc-cells.py"),
        ("scripts/ci/run-lane-tests.sh",
         "tests/test_rodin_doc_cells.py"),
        (".github/workflows/ci-testes-a.yml",
         "bash scripts/ci/run-lane-tests.sh 1/2"),
        (".github/workflows/ci-testes-b.yml",
         "bash scripts/ci/run-lane-tests.sh 2/2"),
    )
    for rel, needle in wiring:
        path = root / rel
        if not path.is_file():
            errors.append(f"ausente: {rel}")
        elif not has_active_needle(read_text(path), needle):
            errors.append(f"CI nao invoca {needle!r} em {rel} "
                          "(checker orfao)")

    defconfig = root / "arch/arm64/configs/rodin_defconfig"
    if not defconfig.is_file():
        errors.append("ausente: arch/arm64/configs/rodin_defconfig")
        defconfig_lines = []
    else:
        # Sem strip: kconfig ancora em ^CONFIG_ e ignora linha
        # indentada/com espaco final; strip creditava pin que o
        # kconfig nao le (doc provava config efetivo inexistente).
        defconfig_lines = read_text(defconfig).splitlines()

    try:
        dt_text = compatible_sources(root)
    except (OSError, UnicodeDecodeError) as exc:
        errors.append(f"leitura DTS/bindings falhou: {exc}")
        dt_text = ""
    if not dt_text:
        errors.append("nenhum DTS/DTSI/binding lido (compatible sem fonte)")

    passed = 0
    for name, (compatible, cfg_line, test_rel) in EXPECTED.items():
        doc = root / "docs/subsystems" / f"{name}.md"
        before = len(errors)
        if not doc.is_file():
            errors.append(f"{name}: doc ausente docs/subsystems/{name}.md")
            continue
        try:
            text = read_text(doc)
        except (OSError, UnicodeDecodeError) as exc:
            errors.append(f"{name}: doc ilegivel: {exc}")
            continue
        if len(text.strip()) < 200:
            errors.append(f"{name}: doc curto demais ({len(text.strip())} chars)")
        if PLACEHOLDER.search(text):
            errors.append(f"{name}: doc contem placeholder")
        for marker in ("NAO-FLASHABLE", "HW=0"):
            if marker not in text:
                errors.append(f"{name}: doc sem {marker}")
        for label, ref in (("compatible", compatible),
                           ("defconfig", cfg_line),
                           ("teste", test_rel)):
            if f"{label}: `{ref}`" not in text:
                errors.append(f"{name}: doc nao referencia {label}: `{ref}`")
        # const: delimitado: substring aceitava rename -v2 do
        # binding (const: X-v2 contem "const: X") como prova de X.
        if f'"{compatible}"' not in dt_text and not re.search(
                rf"const: {re.escape(compatible)}(?![A-Za-z0-9_,.\-])",
                dt_text):
            errors.append(f"{name}: compatible {compatible!r} nao existe em DTS/binding")
        if cfg_line not in defconfig_lines:
            errors.append(f"{name}: linha {cfg_line!r} nao existe no rodin_defconfig")
        else:
            # Presenca nao basta: override posterior do mesmo simbolo
            # (ultima atribuicao vence no Kconfig) fliparia o efetivo
            # mantendo a linha canonica na arvore. Exigir unicidade.
            symbol = re.search(r"CONFIG_[A-Z0-9_]+", cfg_line).group(0)
            assignments = [
                ln for ln in defconfig_lines
                if re.fullmatch(rf"(?:# )?{symbol}(?:=.*| is not set)", ln)
            ]
            if len(assignments) != 1:
                errors.append(
                    f"{name}: simbolo {symbol} com {len(assignments)} "
                    f"atribuicoes no rodin_defconfig {assignments!r} "
                    "(override/duplicado diverge do doc)")
        test_path = root / test_rel
        if not test_path.is_file():
            errors.append(f"{name}: teste ausente {test_rel}")
        else:
            body = read_text(test_path)
            if len(body.strip()) < 200 or not re.search(r"def test|assert", body):
                errors.append(f"{name}: teste {test_rel} vazio/sem assert")
        for label, rel, anchor in EXTRA_REFS.get(name, ()):
            if f"{label}: `{rel}`" not in text:
                errors.append(f"{name}: doc nao referencia {label}: `{rel}`")
                continue
            ref_path = root / rel
            if not ref_path.is_file():
                errors.append(f"{name}: {label} ausente {rel} (ref quebrada)")
                continue
            try:
                body = read_text(ref_path)
            except (OSError, UnicodeDecodeError) as exc:
                errors.append(f"{name}: {label} ilegivel {rel}: {exc}")
                continue
            if len(body.strip()) < 50:
                errors.append(f"{name}: {label} vazio/curto demais {rel}")
            elif anchor not in body:
                errors.append(f"{name}: {label} {rel} sem ancora {anchor!r} "
                              "(ref divergiu da arvore)")
        if name in EXTRA_REFS:
            for ref in sorted(set(re.findall(r"`([^`\n]+)`", text))):
                if ref.startswith(PATH_PREFIXES) and " " not in ref:
                    if not (root / ref).is_file():
                        errors.append(f"{name}: ref pendurada no doc: {ref}")
        if len(errors) == before:
            passed += 1
            print(f"PASS doc {name}: {compatible} | {cfg_line} | {test_rel}")

    if errors:
        for err in errors:
            print(f"FAIL doc-cells: {err}", file=sys.stderr)
        print(f"doc cells: {passed}/21 FAIL", file=sys.stderr)
        return 1
    print(f"doc cells: {passed}/21 PASS (checker executado, NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
