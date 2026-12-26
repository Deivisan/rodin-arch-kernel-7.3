# audio — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Este doc so conta como celula da
dimensao doc se `scripts/check-rodin-doc-cells.py`, executado no CI
(job mini), validar as tres referencias abaixo contra a arvore real.
Referencia quebrada, flip de defconfig sem atualizar este doc ou
checker fora do CI reprovam o run.

- compatible: `mediatek,mt6899-audiosys`
- defconfig: `# CONFIG_SND_SOC_MT6899_AFE is not set`
- teste: `tests/test_rodin_audio_afe_disabled.py`

Nota: AFE MT6899 desarmado; playback DL0/FS19xx proibido sem OK nomeado.
