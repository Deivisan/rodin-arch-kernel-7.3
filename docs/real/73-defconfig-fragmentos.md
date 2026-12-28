# Registro de fragmentos defconfig rodin 7.3

NAO-FLASHABLE, HW=0. Fonte unica e `rodin_defconfig` (espelho
`seed-off.config`); fragmento e espelho/proposta, merge nunca
decide. Todo `arch/arm64/configs/rodin-73-*.config` tem que
estar aqui e vice-versa: fragmento fora do registro e orfao
(sem dono/checker conhecido) e reprova em
`scripts/check-rodin-defconfig-caca2.py`. Fragmento sem simbolo
so com marca comment-only e motivo no proprio arquivo.
Pin duplicado entre fragmentos: baseline 184 simbolos (medido em
1c08693, 64 fragmentos) concordantes; duplicar pin novo reprova.
Os 10 ultimos (SOUND/SND/SND_SOC + 3 SND_SOC_*_RODIN e WATCHDOG/
MEDIATEK_WATCHDOG/WATCHDOG_NOWAYOUT/WATCHDOG_HANDLE_BOOT_ENABLED,
todos off e iguais ao defconfig/seed) sao exigidos nos fragmentos
audio-machine-gate/watchdog-mt6899 pelos checkers donos
(check-rodin-audio-machine-gate.py PINS,
check-rodin-watchdog-rtc-suspend.py WATCHDOG_PINS): deduplicar
quebraria o gate dono, por isso baseline exata com esta prova.

- rodin-73-alsa-ext.config
- rodin-73-apmixedsys.config
- rodin-73-apu.config
- rodin-73-camera.config
- rodin-73-charger-battery.config
- rodin-73-charger-onda5.config
- rodin-73-clk-ext.config
- rodin-73-connsys-driver.config
- rodin-73-connsys.config
- rodin-73-cpufreq-cooling.config
- rodin-73-display-touch.config
- rodin-73-dma.config
- rodin-73-dvb-tuner.config
- rodin-73-fingerprint.config
- rodin-73-firmware.config
- rodin-73-gps-nmea.config
- rodin-73-hall-sensor.config
- rodin-73-hw-ccf-voter.config comment-only (syscon, sem provider)
- rodin-73-hwmon-ext.config
- rodin-73-hwspinlock.config
- rodin-73-i2c-spi.config
- rodin-73-input-ext.config
- rodin-73-input-haptics.config
- rodin-73-interconnect.config
- rodin-73-iommu-ext.config
- rodin-73-led.config
- rodin-73-lvts.config
- rodin-73-media-ext.config
- rodin-73-media-rc-cec.config
- rodin-73-memory.config
- rodin-73-modem-ccci-skeleton.config
- rodin-73-modem-failclosed.config
- rodin-73-net-rmnet.config
- rodin-73-objetos-orfaos.config
- rodin-73-opp-cpufreq.config
- rodin-73-pcie-host.config
- rodin-73-pcie.config
- rodin-73-pinctrl-gpio.config
- rodin-73-power-failclosed.config
- rodin-73-power-fonte-unica.config
- rodin-73-ramoops.config
- rodin-73-reserved-memory.config
- rodin-73-scp-driver.config
- rodin-73-scp-sensorhub.config
- rodin-73-scpsys.config
- rodin-73-security-keys.config
- rodin-73-sndcodec-ext.config
- rodin-73-sound-codec.config
- rodin-73-touch-goodix.config
- rodin-73-tranche-test.config
- rodin-73-usb.config
- rodin-73-vcodec.config
- rodin-73-wifi-bt.config
- rodin-73-audio-mt6368-aw882xx.config
- rodin-73-gpu-panthor.config
- rodin-73-touch-dual.config
- rodin-73-ufs-mt6899.config
- rodin-73-cmdq-gce.config
- rodin-73-devfreq-dvfsrc.config
- rodin-73-emi-mpu.config
- rodin-73-tee-genzone.config
- rodin-73-audio-machine-gate.config
- rodin-73-gps-gate.config
- rodin-73-watchdog-mt6899.config
