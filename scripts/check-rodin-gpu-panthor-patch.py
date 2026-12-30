#!/usr/bin/env python3
"""Gate da cadeia patch Panthor MT6899 rodin (7.3, HW=0).

NAO-FLASHABLE: valida texto offline, nao autoriza flash/reboot/
slot/UFS/DL0. Nao credita celula GPU.

Furo que fecha (provado em 3c6a544): nenhum checker GPU lia
patches/rodin/*.patch. Trocar no 0003 o `.data =
&soc_data_mediatek_mt8196` da entrada mediatek,mt6899-mali por
NULL (e regenerar SHA256SUMS, fluxo legitimo de edicao) passava
rc=0 em gpu-mali-disabled, gpu-driver-build, gpu-provider-guard,
series-headers, patch-subsistema e check-patch-series. O no DTS
continuaria disabled e o defconfig Panthor=m, mas ao aplicar a
serie o Panthor casaria so o fallback generico
arm,mali-valhall-csf, sem o soc_data (asn_hash) medido como
mt8196 -- probe futuro com dado errado e credito falso offline.

Invariante cruzada pinada aqui (DTS <-> serie de patches):
  * mt6899-gpu.dtsi: compatible exato mediatek,mt6899-mali +
    arm,mali-valhall-csf e status disabled (ancora da cadeia;
    providers/defconfig sao dos checkers gpu-* existentes);
  * series: 0003 < 0022 < 0024, cada um exatamente 1x, e so
    0003/0024 tocam drivers/gpu/drm/panthor/panthor_drv.c;
  * 0003: unico diff e panthor_drv.c, unica linha adicionada e
    a entrada dt_match mt6899 com .data=&soc_data_mediatek_mt8196,
    zero remocao, justificativa asn_hash na mensagem;
  * 0022/0024: pin exato touched/added/removed como o 0003
    (0022 binding mt6899-mali+mtu3, zero remocao; 0024 guard +
    mtu3, zero remocao) -- hunk extra trocando asn_hash do
    soc_data mt8196 no 0024 reprova;
  * 0024: entrada mt6899 e linha de CONTEXTO (nao duplica o
    0003) e o comentario keep-disabled/mtk-mfg/GPUEB entra;
  * nenhuma linha adicionada dos tres traz panfrost (JM, geracao
    errada), firmware inventado (.bin/request_firmware: CSF fw
    deriva do GPU ID, modelo nao confirmado) ou status okay.

Uso: check-rodin-gpu-panthor-patch.py [--root <repo>] [--self-test]
Exit: 0 = PASS, 1 = FAIL (violacao), 2 = uso/IO.
"""
import argparse
import pathlib
import re
import sys

P0003 = "0003-drm-panthor-add-mediatek-mt6899-mali-compatible.patch"
P0022 = "0022-dt-bindings-usb-gpu-add-MT6899-mtu3-and-Mali-compati.patch"
P0024 = "0024-usb-gpu-mt6899-mtu3-compatible-panthor-MFG-guard-not.patch"
FILES = {
    "dtsi": "arch/arm64/boot/dts/mediatek/mt6899-gpu.dtsi",
    "series": "patches/rodin/series",
    "p0003": f"patches/rodin/{P0003}",
    "p0022": f"patches/rodin/{P0022}",
    "p0024": f"patches/rodin/{P0024}",
}
ENTRY = ('\t{ .compatible = "mediatek,mt6899-mali", '
         '.data = &soc_data_mediatek_mt8196, },')
BINDING_LINE = "              - mediatek,mt6899-mali"
GUARD_COMMENT = (
    "\t/* MT6899: keep DT node disabled until mtk-mfg/GPUEB power",
    "\t * sequencing is safe (bloco W/cer4cc); asn_hash as mt8196.",
    "\t */",
)
PANTHOR_C = "drivers/gpu/drm/panthor/panthor_drv.c"
MTU3_C = "drivers/usb/mtu3/mtu3_plat.c"
MTU3_YAML = "Documentation/devicetree/bindings/usb/mediatek,mtu3.yaml"
# Pin exato (touched/added/removed) de 0022/0024, como o 0003: sem
# ele um hunk extra no 0024 trocando asn_hash do soc_data mt8196
# (0x1 -> 0xdead) passava, pois so o comentario guard era exigido.
P0022_ADDED = [BINDING_LINE, "          - mediatek,mt6899-mtu3"]
P0024_TOUCHED = [PANTHOR_C, MTU3_C]
P0024_ADDED = [*GUARD_COMMENT,
               '\t{.compatible = "mediatek,mt6899-mtu3",},']
BINDING_YAML = ("Documentation/devicetree/bindings/gpu/"
                "arm,mali-valhall-csf.yaml")
P0022_TOUCHED = [BINDING_YAML, MTU3_YAML]


def _added(text):
    return [ln[1:] for ln in text.splitlines()
            if ln.startswith("+") and not ln.startswith("+++")]


def _removed(text):
    # "-- " e o trailer format-patch, nao remocao do diff.
    body = text.split("\n-- \n", 1)[0]
    return [ln[1:] for ln in body.splitlines()
            if ln.startswith("-") and not ln.startswith("---")]


def _touched(text):
    return re.findall(r"^diff --git a/(\S+) b/\S+$", text, re.M)


def check(texts, panthor_touching):
    """texts: {chave: conteudo}; panthor_touching: [patch, ...] da
    series que tocam panthor_drv.c, em ordem. Retorna violacoes."""
    bad = []
    for key in FILES:
        if not texts.get(key, "").strip():
            bad.append(f"{FILES[key]}: ausente/vazio")
    if bad:
        return bad

    dtsi = re.sub(r"/\*.*?\*/|//[^\n]*", "", texts["dtsi"], flags=re.S)
    # Fail-closed: o compatible/status tem que estar DENTRO do unico
    # bloco gpu: gpu@...{...}. Contar ocorrencias no arquivo inteiro
    # deixava passar um segundo no gpu sem status (default = okay,
    # probe Panthor sem mtk-mfg/GPUEB) ou o status="disabled" movido
    # para um no irmao com o no gpu sem status.
    heads = list(re.finditer(r"(?m)^\s*gpu:\s*gpu@[0-9a-fA-F]+\s*\{",
                             dtsi))
    if len(heads) != 1:
        bad.append(f"dtsi: esperado exatamente 1 bloco gpu:, "
                   f"veio {len(heads)}")
        block, outside = "", dtsi
    else:
        depth, end = 0, None
        for i in range(heads[0].end() - 1, len(dtsi)):
            depth += {"{": 1, "}": -1}.get(dtsi[i], 0)
            if depth == 0:
                end = i
                break
        if end is None:
            bad.append("dtsi: bloco gpu: sem fechamento")
            block, outside = "", dtsi
        else:
            block = dtsi[heads[0].start():end + 1]
            outside = dtsi[:heads[0].start()] + dtsi[end + 1:]
    if block.count('compatible = "mediatek,mt6899-mali", '
                   '"arm,mali-valhall-csf";') != 1:
        bad.append("dtsi: compatible mt6899+valhall-csf exato 1x "
                   "dentro do bloco gpu: sumiu/duplicou")
    if block.count('status = "disabled";') != 1 or '"okay"' in dtsi:
        bad.append("dtsi: no gpu nao esta disabled unico dentro "
                   "do bloco (sem status = okay por default)")
    if re.search(r"\bcompatible\s*=|\bstatus\s*=", outside):
        bad.append("dtsi: compatible/status fora do bloco gpu: "
                   "(segundo no ou status deslocado)")

    series = [ln.strip() for ln in texts["series"].splitlines()
              if ln.strip() and not ln.lstrip().startswith("#")]
    pos = {}
    for name in (P0003, P0022, P0024):
        if series.count(name) != 1:
            bad.append(f"series: {name} aparece {series.count(name)}x")
        else:
            pos[name] = series.index(name)
    if len(pos) == 3 and not pos[P0003] < pos[P0022] < pos[P0024]:
        bad.append("series: ordem 0003<0022<0024 quebrada")
    if list(panthor_touching) != [P0003, P0024]:
        bad.append("series: patches tocando panthor_drv.c esperado "
                   f"[{P0003}, {P0024}], veio {list(panthor_touching)}")

    p3 = texts["p0003"]
    if _touched(p3) != [PANTHOR_C]:
        bad.append(f"0003: diff esperado so {PANTHOR_C}, "
                   f"veio {_touched(p3)}")
    if _added(p3) != [ENTRY]:
        bad.append("0003: unica linha adicionada deve ser a entrada "
                   "mt6899 com .data=&soc_data_mediatek_mt8196 "
                   f"(asn_hash mt8196), veio {_added(p3)}")
    if _removed(p3):
        bad.append(f"0003: remocao nao esperada {_removed(p3)}")
    if "asn_hash" not in p3.split("---", 1)[0]:
        bad.append("0003: mensagem sem justificativa asn_hash "
                   "(reuso de soc_data mt8196 sem prova registrada)")

    p22 = texts["p0022"]
    if _touched(p22) != P0022_TOUCHED:
        bad.append(f"0022: diff esperado {P0022_TOUCHED}, "
                   f"veio {_touched(p22)}")
    if _added(p22) != P0022_ADDED:
        bad.append("0022: linhas adicionadas fora do pin exato "
                   f"{P0022_ADDED}, veio {_added(p22)}")
    if _removed(p22):
        bad.append(f"0022: remocao nao esperada {_removed(p22)}")
    if BINDING_YAML not in _touched(p22):
        bad.append(f"0022: diff nao toca {BINDING_YAML}")
    if _added(p22).count(BINDING_LINE) != 1:
        bad.append("0022: binding upstream sem `- mediatek,mt6899-mali` "
                   "exatamente 1x (DTS reprovaria no binding check)")
    if not any("mediatek,mt8196-mali" in ln
               for ln in p22.splitlines() if ln.startswith(" ")):
        bad.append("0022: contexto mt8196 do enum sumiu")

    p24 = texts["p0024"]
    if _touched(p24) != P0024_TOUCHED:
        bad.append(f"0024: diff esperado {P0024_TOUCHED}, "
                   f"veio {_touched(p24)}")
    if _added(p24) != P0024_ADDED:
        bad.append("0024: linhas adicionadas fora do pin exato "
                   "(guard + mtu3), veio "
                   f"{_added(p24)}")
    if _removed(p24):
        bad.append(f"0024: remocao nao esperada {_removed(p24)}")
    if PANTHOR_C not in _touched(p24):
        bad.append(f"0024: diff nao toca {PANTHOR_C}")
    context = [ln[1:] for ln in p24.splitlines()
               if ln.startswith(" ")]
    if context.count(ENTRY) != 1:
        bad.append("0024: entrada mt6899 deve ser contexto exato 1x "
                   "(criada no 0003; sumir/trocar .data aqui quebra "
                   "o apply da serie)")
    for line in GUARD_COMMENT:
        if line not in _added(p24):
            bad.append(f"0024: comentario guard sumiu: {line.strip()}")
    if any("mt6899-mali" in ln for ln in _added(p24) + _removed(p24)):
        bad.append("0024: adiciona/remove entrada mt6899 (duplica "
                   "ou desfaz o 0003)")

    for key in ("p0003", "p0022", "p0024"):
        for ln in _added(texts[key]):
            low = ln.lower()
            if "panfrost" in low:
                bad.append(f"{key}: Panfrost adicionado (JM != CSF)")
            if ".bin" in low or "request_firmware" in low:
                bad.append(f"{key}: firmware inventado adicionado "
                           "(CSF fw deriva do GPU ID nao confirmado)")
            if 'status = "okay"' in ln or "status=\"okay\"" in ln:
                bad.append(f"{key}: flip status okay adicionado")
    return bad


def load(root):
    texts = {k: (root / rel).read_text() for k, rel in FILES.items()}
    series = [ln.strip() for ln in texts["series"].splitlines()
              if ln.strip() and not ln.lstrip().startswith("#")]
    touching = []
    for name in series:
        text = (root / "patches/rodin" / name).read_text()
        if PANTHOR_C in _touched(text):
            touching.append(name)
    return texts, touching


def self_test(texts, touching):
    """Mutantes em memoria: cada um tem que FAIL."""
    results = [("baseline", not check(texts, touching))]
    mutants = []

    def mut(name, key, old, new):
        t = dict(texts)
        t[key] = t[key].replace(old, new, 1)
        mutants.append((name, t, touching))

    # A linha adicionada do 0003 e a ocorrencia com prefixo '+'.
    t = dict(texts)
    t["p0003"] = t["p0003"].replace(
        "+" + ENTRY, "+" + ENTRY.replace(
            "&soc_data_mediatek_mt8196", "NULL"), 1)
    mutants.append(("mutante-0003-entry-null", t, touching))
    mut("mutante-0022-sem-binding", "p0022",
        "+" + BINDING_LINE + "\n", "")
    mut("mutante-0024-duplica-entry", "p0024",
        " " + ENTRY, "+" + ENTRY)
    # Hunk extra no 0024 trocando asn_hash do soc_data mt8196:
    # sem o pin exato passava (guard presente, entry contexto).
    mut("mutante-0024-hunk-asn-hash", "p0024",
        "diff --git a/drivers/usb/mtu3/mtu3_plat.c",
        "@@ -1880,7 +1880,7 @@ soc_data_mediatek_mt8196\n"
        "-\\t.asn_hash = 0x1,\n+\\t.asn_hash = 0xdead,\n"
        "diff --git a/drivers/usb/mtu3/mtu3_plat.c")
    mut("mutante-0022-linha-extra", "p0022",
        "+" + BINDING_LINE + "\n",
        "+" + BINDING_LINE + "\n+              - mediatek,mt9999-mali\n")
    mut("mutante-0024-sem-guard", "p0024",
        "+" + GUARD_COMMENT[0] + "\n", "")
    mut("mutante-dtsi-compatible", "dtsi",
        'compatible = "mediatek,mt6899-mali", '
        '"arm,mali-valhall-csf";',
        'compatible = "mediatek,mt6899-mali-g720", '
        '"arm,mali-valhall-csf";')
    mutants.append(("mutante-patch-extra-panthor", dict(texts),
                    touching + ["9999-extra.patch"]))
    t = dict(texts)
    t["dtsi"] = texts["dtsi"] + (
        '\ngpu2: gpu@13000000 {\n\tcompatible = '
        '"mediatek,mt6899-mali", "arm,mali-valhall-csf";\n};\n')
    mutants.append(("mutante-dtsi-segundo-no-sem-status", t, touching))
    t = dict(texts)
    t["dtsi"] = texts["dtsi"].replace(
        '\tstatus = "disabled";\n', "", 1) + \
        '\nirmao { status = "disabled"; };\n'
    mutants.append(("mutante-dtsi-status-deslocado", t, touching))
    for name, t, touch in mutants:
        if t == texts and touch == touching:
            results.append((name, False))
        else:
            results.append((name, bool(check(t, touch))))
    return results


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=".")
    ap.add_argument("--self-test", action="store_true")
    args = ap.parse_args(argv)
    root = pathlib.Path(args.root)
    try:
        texts, touching = load(root)
    except OSError as exc:
        print(f"FAIL io: {exc}")
        return 2
    if args.self_test:
        ok = True
        for name, passed in self_test(texts, touching):
            print(f"{'PASS' if passed else 'FAIL'} {name}")
            ok = ok and passed
        return 0 if ok else 1
    bad = check(texts, touching)
    for item in bad:
        print(f"FAIL gpu-panthor-patch: {item}")
    if bad:
        return 1
    print("PASS gpu-panthor-patch: cadeia 0003/0022/0024 + DTS "
          "disabled, soc_data mt8196 pinado (NAO-FLASHABLE, HW=0)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
