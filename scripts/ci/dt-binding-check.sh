#!/bin/bash
# dt-binding fase A (pos-LTS 7.3) - NAO-FLASHABLE, HW=0.
# Gate fail-closed de FORMA dos bindings versionados + mutantes.
# NAO executa dt_binding_check/dtbs_check upstream: a arvore mini nao
# recebe Documentation/ no overlay e o dtschema ainda nao esta pinado
# com hash testado (fase B: scripts/ci/DT-BINDING-FASE-A.md). Verde
# aqui prova forma/conjunto/excecoes, nao valida DTB contra schema.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"
for f in scripts/ci/check-binding-shape.py \
	scripts/ci/dt-binding-expected.txt \
	scripts/ci/dt-binding-exceptions.txt \
	tests/test_dt_binding_shape.py; do
	test -s "$f" || { echo "FAIL dt-binding: ausente $f" >&2; exit 1; }
done
test -d Documentation/devicetree/bindings || {
	echo "FAIL dt-binding: Documentation/devicetree/bindings ausente" >&2
	exit 1
}
python3 -c 'import yaml' || {
	echo "FAIL dt-binding: PyYAML ausente (instalar python3-yaml)" >&2
	exit 1
}
mkdir -p .dtbs-out
# Mutantes primeiro: se o gate nao morde, nem o verde real vale.
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
	tests.test_dt_binding_shape -v
python3 -B scripts/ci/check-binding-shape.py \
	--bindings-dir Documentation/devicetree/bindings \
	--expected scripts/ci/dt-binding-expected.txt \
	--exceptions scripts/ci/dt-binding-exceptions.txt \
	--dts-dir arch/arm64/boot/dts/mediatek \
	--coverage-out .dtbs-out/cobertura.txt
test -s .dtbs-out/cobertura.txt
echo "dt-binding fase A OK (mutantes vermelhos pelo motivo certo + forma)"
