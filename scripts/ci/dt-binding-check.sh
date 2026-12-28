#!/bin/bash
# dt-binding fase A (pos-LTS 7.3) - NAO-FLASHABLE, HW=0.
# Gate fail-closed de FORMA dos bindings versionados + mutantes.
# NAO executa dt_binding_check/dtbs_check upstream: isso e a fase B
# (scripts/ci/dt-binding-upstream.sh, DT-BINDING-FASE-B.md). Verde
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
# Fase B clusters (dedupe ondas34) + ratchet compatibles: mutantes
# primeiro, checker depois; qualquer vermelho derruba o gate.
for f in scripts/ci/check-providers-binding.py \
	scripts/ci/check-conectividade-schemas.py \
	scripts/ci/check-display-schemas.py \
	scripts/ci/check-plataforma-schemas.py \
	scripts/ci/check-rodin-compatible-ratchet.py \
	scripts/check-rodin-compatibles-cruzamento.py \
	tests/test_check_rodin_compatibles_cruzamento.py \
	scripts/ci/rodin-compatible-sem-schema.tsv \
	scripts/ci/rodin-compatible-upstream-schema.tsv; do
	test -s "$f" || { echo "FAIL dt-binding fase B: ausente $f" >&2; exit 1; }
done
PYTHONDONTWRITEBYTECODE=1 python3 -B -m unittest \
	tests.test_providers_binding \
	tests.test_conectividade_schemas \
	tests.test_plataforma_schemas \
	tests.test_rodin_compatible_ratchet \
	tests.test_check_rodin_compatibles_cruzamento -v
python3 -B scripts/ci/check-providers-binding.py \
	--bindings-dir Documentation/devicetree/bindings \
	--dts-dir arch/arm64/boot/dts/mediatek
python3 -B scripts/ci/check-conectividade-schemas.py \
	--bindings-dir Documentation/devicetree/bindings \
	--dts-dir arch/arm64/boot/dts/mediatek
python3 -B scripts/ci/check-display-schemas.py
python3 -B scripts/ci/check-plataforma-schemas.py
python3 -B scripts/ci/check-rodin-compatible-ratchet.py \
	2>&1 | tee .dtbs-out/ratchet-compatibles.log
python3 -B scripts/check-rodin-compatibles-cruzamento.py
echo "dt-binding fase A+B clusters OK (mutantes vermelhos + forma + ratchet)"
