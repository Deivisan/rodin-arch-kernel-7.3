# nfc — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `nxp,p61`
- defconfig: `CONFIG_NFC=m`
- teste: `tests/test_rodin_nfc_ese.py`

Nota: NFC generico modular com no p61; transacao NFC nao provada.
Esqueleto de driver latente em `drivers/nfc/nfc-mt6899-rodin.c`:
probe recusa sempre `-ENODEV`, chip nao identificado, no
`qcom,nq-nci` continua `disabled`, eSE nunca bindado.  Sem poll,
card emulation, firmware ou SE; celula driver so apos CI+re-auditoria.
