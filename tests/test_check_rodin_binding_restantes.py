#!/usr/bin/env python3
"""Mutantes obrigatorios: cada um DEVE falhar nomeando o item.
Fixture minima em tmp (nunca varre arvore do kernel).
NAO-FLASHABLE, HW=0."""
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CHECKER = ROOT / "scripts/check-rodin-binding-restantes.py"
LISTA = ROOT / "scripts/ci/rodin-binding-restantes.tsv"
RATCHET = ROOT / "scripts/ci/rodin-compatible-sem-schema.tsv"
EXCEPTIONS = ROOT / "scripts/ci/dt-binding-exceptions.txt"
BASELINE = ROOT / "scripts/ci/dt-binding-baseline.txt"

BOM = """\
$id: http://devicetree.org/schemas/net/wireless/mediatek,mt6899-wifi-exemplo.yaml#
$schema: http://devicetree.org/meta-schemas/core.yaml#
title: exemplo minimo (fixture, nao e schema real)
properties:
  compatible:
    const: mediatek,mt6899-wifi-exemplo
  reg:
    $ref: /schemas/types.yaml#/definitions/uint32-array
  mediatek,extra:
    $ref: '#/$defs/extra'
$defs:
  extra:
    type: boolean
required: [compatible, reg]
unevaluatedProperties: false
examples:
  - |
    wifi@0 {
        compatible = "mediatek,mt6899-wifi-exemplo";
        reg = <0 0x1000>;
        status = "disabled";
    };
"""


def roda(*args):
    r = subprocess.run([sys.executable, str(CHECKER), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


class TestBindingRestantes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "mediatek,mt6899-wifi-exemplo.yaml").write_text(BOM)
        (self.dir / "compatibles.txt").write_text(
            "mediatek,mt6899-wifi-exemplo\n")

    def tearDown(self):
        self.tmp.cleanup()

    def bindings(self):
        return roda("--bindings-dir", str(self.dir),
                    "--compatibles", str(self.dir / "compatibles.txt"))

    def copia_fontes(self):
        """Copias mutaveis lista+fontes em tmp p/ mutantes cruzados."""
        destinos = {}
        for nome, origem in [("lista", LISTA), ("ratchet", RATCHET),
                             ("exceptions", EXCEPTIONS),
                             ("baseline", BASELINE)]:
            dst = self.dir / origem.name
            shutil.copy2(origem, dst)
            destinos[nome] = dst
        return destinos

    def roda_cruzado(self, f):
        return roda("--lista", str(f["lista"]), "--ratchet", str(f["ratchet"]),
                    "--exceptions", str(f["exceptions"]),
                    "--baseline", str(f["baseline"]))

    def test_bom_passa(self):
        rc, out = self.bindings()
        self.assertEqual(rc, 0, out)
        self.assertIn("RESULT PASS", out)

    def test_mutante_compatible_sem_binding_falha(self):
        (self.dir / "compatibles.txt").write_text(
            "mediatek,mt6899-wifi-exemplo\nmediatek,sem-binding-mutante\n")
        rc, out = self.bindings()
        self.assertEqual(rc, 1, out)
        self.assertIn("compatible sem binding: mediatek,sem-binding-mutante", out)

    def test_mutante_binding_sem_exemplo_falha(self):
        y = self.dir / "mediatek,mt6899-wifi-exemplo.yaml"
        y.write_text(BOM.split("examples:")[0])
        rc, out = self.bindings()
        self.assertEqual(rc, 1, out)
        self.assertIn("binding sem exemplo", out)

    def test_mutante_ref_local_quebrado_falha(self):
        y = self.dir / "mediatek,mt6899-wifi-exemplo.yaml"
        y.write_text(BOM.replace("#/$defs/extra", "#/$defs/nao-existe"))
        rc, out = self.bindings()
        self.assertEqual(rc, 1, out)
        self.assertIn("$ref quebrado #/$defs/nao-existe", out)

    def test_mutante_ref_relativo_quebrado_falha(self):
        y = self.dir / "mediatek,mt6899-wifi-exemplo.yaml"
        y.write_text(BOM.replace("/schemas/types.yaml#/definitions/uint32-array",
                                 "panel-common-mutante.yaml#"))
        rc, out = self.bindings()
        self.assertEqual(rc, 1, out)
        self.assertIn("$ref quebrado panel-common-mutante.yaml#", out)

    def test_mutante_ref_upstream_fora_allowlist_falha(self):
        y = self.dir / "mediatek,mt6899-wifi-exemplo.yaml"
        y.write_text(BOM.replace("/schemas/types.yaml",
                                 "/schemas/inventado/mutante.yaml"))
        rc, out = self.bindings()
        self.assertEqual(rc, 1, out)
        self.assertIn("fora da allowlist upstream", out)

    def test_lista_real_consistente_mas_strict_falha(self):
        rc, out = roda()  # defaults: caminhos do repo
        self.assertEqual(rc, 0, out)
        self.assertIn("sem-schema-cobertura=2", out)
        self.assertIn("excecao-fraca-restante=0", out)
        self.assertIn("baseline-dt-validate=2", out)
        self.assertIn("restantes (sem-schema+excecao-fraca+baseline)=4", out)
        rc, out = roda("--strict-restantes")
        self.assertEqual(rc, 1, out)  # restantes abertos: nao credita
        self.assertIn("strict: 4 restantes", out)

    def test_mutante_ratchet_sem_linha_na_lista_falha(self):
        f = self.copia_fontes()
        linhas = f["lista"].read_text().splitlines()
        f["lista"].write_text("\n".join(
            ln for ln in linhas
            if not ln.startswith("shared-dma-pool\t")) + "\n")
        rc, out = self.roda_cruzado(f)
        self.assertEqual(rc, 1, out)
        self.assertIn("cruzado ratchet: shared-dma-pool", out)

    def test_mutante_excecao_endurecida_sem_apagar_lista_falha(self):
        f = self.copia_fontes()
        # noite-1035: excecoes=0; mutante reintroduz excecao obsoleta
        # p/ binding ja endurecido (display) sem linha na lista.
        with f["exceptions"].open("a") as fh:
            fh.write("display/mediatek,mt6899-disp-pipeline.yaml\t"
                     "forma fraca pre-existente, dono display\t"
                     "expira:2027-01-31\n")
        rc, out = self.roda_cruzado(f)
        self.assertEqual(rc, 1, out)
        self.assertIn("cruzado exceptions: schema:display/mediatek,mt6899-disp-pipeline.yaml",
                      out)

    def test_mutante_baseline_resolvida_sem_apagar_lista_falha(self):
        f = self.copia_fontes()
        linhas = f["baseline"].read_text().splitlines()
        f["baseline"].write_text("\n".join(
            ln for ln in linhas if "mt6685@9" not in ln) + "\n")
        rc, out = self.roda_cruzado(f)
        self.assertEqual(rc, 1, out)
        self.assertIn("FAIL cruzado baseline: mediatek,mt6685 na lista baseline "
                      "mas sem violacao na baseline (resolvida? apagar dos dois)",
                      out)

    def test_mutante_lista_duplicada_falha(self):
        f = self.copia_fontes()
        texto = f["lista"].read_text()
        primeira = texto.splitlines()[1]
        f["lista"].write_text(texto + primeira + "\n")
        rc, out = self.roda_cruzado(f)
        self.assertEqual(rc, 1, out)
        self.assertIn("duplicado", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
