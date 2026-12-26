# fingerprint — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,goodix-fp`
- defconfig: `# CONFIG_TEE is not set`
- teste: `tests/test_check_fingerprint_disabled.py`

Nota: Goodix FP descrito e TEE desarmado; enroll/biometria nao autorizados.
