#!/usr/bin/env python3
"""Lane 48 probe: checker sobre main pinado 22abc02 via gh api raw
(leitura; nenhum codigo do repo executado) + shape/binding/harness
do staging. Saida JSON; rc0 sse ok. Sem push/flash/reboot/UFS."""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import check_touch_node as c  # noqa: E402

REPO = "Deivisan/rodin-arch-kernel-7.3"
DTS = "arch/arm64/boot/dts/mediatek/"
MAIN_FILES = {
    "goodix": DTS + "mt6899-touch-goodix.dtsi",
    "focaltech": DTS + "mt6899-touch-focaltech.dtsi",
    "rodin": DTS + "mt6899-rodin.dts",
    "driver": "drivers/input/touchscreen/focaltech-ft3683g.c",
}
HERE = Path(__file__).parent


def fetch(path):
    p = subprocess.run(
        ["gh", "api", "-H", "Accept: application/vnd.github.raw",
         f"repos/{REPO}/contents/{path}?ref={c.MAIN}"],
        capture_output=True, timeout=60)
    if p.returncode != 0:
        raise RuntimeError(f"fetch {path} rc={p.returncode}: "
                           f"{p.stderr.decode(errors='replace')[:200]}")
    return p.stdout


def main():
    texts, sources = {}, {}
    for key, path in MAIN_FILES.items():
        raw = fetch(path)
        texts[key] = raw.decode("utf-8", errors="replace")
        sources[path] = hashlib.sha256(raw).hexdigest()
    texts["shape"] = (HERE / "mt6899-touch-focaltech-node.dtsi").read_text()
    texts["binding"] = (HERE.parents[1] / "Documentation/devicetree/"
                        "bindings/input/touchscreen/"
                        "focaltech,ft3683g.yaml").read_text()
    texts["harness"] = (HERE / "harness.dts").read_text()
    out = c.check(texts)
    out["sources_sha256"] = sources
    print(json.dumps(out, indent=2, sort_keys=True))
    print(f"lane48 ok={out['ok']} errors={len(out['errors'])}",
          file=sys.stderr)
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
