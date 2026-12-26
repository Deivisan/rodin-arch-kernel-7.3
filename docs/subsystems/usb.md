# usb — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-mtu3`
- defconfig: `CONFIG_USB_MTU3=y`
- teste: `tests/test_check_rodin_usb_disabled.py`

Nota: MTU3 armado no defconfig com no disabled; enumeracao USB nao provada.
