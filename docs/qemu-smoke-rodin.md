# QEMU smoke rodin 7.3 (lane K) — NAO-FLASHABLE

`scripts/qemu-smoke-rodin.sh <Image> <dtb> [initramfs]` — teto rígido de
60s (`QEMU_SMOKE_TIMEOUT` inteiro 1..60, default 45), fail-closed, sem
`|| true`. Roda só em `qemu-system-aarch64 -machine virt`, sem rede/disco,
nunca toca hardware, UFS ou flash.

## Veredito

PASS só com: magic arm64 da Image (`ARM\x64` @56), magic DTB
(`d00dfeed`), `Linux version` no log serial e marcador tardio
(`Run /init`, `Freeing unused kernel`, ou panic VFS sem rootfs — fim
esperado sem initramfs, prova boot até o VFS). Panic precoce, log vazio,
timeout sem marcador, arquivo ausente/vazio/magic errado, timeout
>60/0/negativo/texto e QEMU ausente são FAIL com rc≠0.

## Uso

```sh
scripts/qemu-smoke-rodin.sh arch/arm64/boot/Image \
  arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb
scripts/qemu-smoke-rodin.sh --self-test   # 10 negativos, sem QEMU
python3 -m unittest tests.test_qemu_smoke_rodin -v  # stub de QEMU
```

Nota: o workflow `.github/workflows/qemu-smoke.yml` atual passa sempre
(`timeout 60 qemu ... /dev/null || true; echo OK`) — trocar pela chamada
a este script quando houver Image+DTB no CI (lane de CI/defconfig).
HW continua 0%; smoke em `virt` não prova MT6899 real.
