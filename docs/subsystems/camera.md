# camera — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Leitura de sensor e pipeline ISP em
hardware nao provados. Este doc so conta como celula da dimensao doc
se `scripts/check-rodin-doc-cells.py`, executado no CI, validar as
referencias abaixo contra a arvore real (regras 1-8): referencia
quebrada, ancora divergente, flip de defconfig sem atualizar este
doc ou checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-camisp`
- defconfig: `# CONFIG_VIDEO_MTK_CAMSYS is not set`
- teste: `tests/test_rodin_camera_disabled.py`
- driver: `drivers/media/platform/mediatek/mt6899-rodin-camera/rodin_camera.c`
- kconfig: `drivers/media/platform/mediatek/mt6899-rodin-camera/Kconfig`
- binding: `Documentation/devicetree/bindings/media/mediatek,mt6899-camisp.yaml`
- binding-seninf: `Documentation/devicetree/bindings/media/mediatek,seninf-core.yaml`
- dt: `arch/arm64/boot/dts/mediatek/mt6899-camera.dtsi`
- fragmento: `arch/arm64/configs/rodin-73-camera.config`
- checker: `scripts/check-rodin-camera-disabled.py`

## O que cada peca e (e o que ela NAO prova)

- DT camera: seninf-top/csi, camisp e cam-raw descritos com reg/IRQ
  vendor, todos disabled e sem clocks/power-domains/iommus (providers
  nao portados); nenhum sensor de board e descrito, logo nenhum
  sensor pode ligar.
- Bindings camisp/seninf-core: fecham os nos descritos
  (unevaluatedProperties false, status const disabled); binding nao
  e driver e nao prova captura.
- Driver rodin_camera: esqueleto fail-closed no compatible proprio
  mediatek,mt6899-rodin-camera, sem no no DTS do board; nao liga
  seninf/camisp, nao registra V4L2 e nao le sensor nenhum.
- Fragmento de config: media/camera inteiros pinned off
  (VIDEO_MTK_CAMSYS, MTK_SENINF e VIDEO_MT6899_RODIN_CAMERA not set);
  flip de qualquer um sem atualizar este doc reprova no checker.
- Checker camera-disabled: censo dos nos e dos binders permitidos;
  binder novo de bloco real de camera reprova.

## Gate para sair do parcial

Port medido de seninf + camisp com providers de clock/power/IOMMU
na arvore, sensor de board descrito e prova executada na D8 no
mesmo SHA, mais OK nomeado do Deivison para qualquer trabalho em
hardware. Ate la: disabled, HW=0, NAO-FLASHABLE.
