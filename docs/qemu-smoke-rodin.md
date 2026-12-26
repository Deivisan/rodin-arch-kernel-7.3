# QEMU smoke rodin 7.3 (lane K) — NAO-FLASHABLE

`scripts/qemu-smoke-rodin.sh <Image> <dtb> [initramfs]` — teto rígido de
60s (`QEMU_SMOKE_TIMEOUT` inteiro 1..60, default 45), fail-closed, sem
`|| true`. Roda só em `qemu-system-aarch64 -machine virt`, sem rede/disco,
nunca toca hardware, UFS ou flash.

## Veredito

PASS só com: magic arm64 da Image (`ARM\x64` @56), magic DTB
(`d00dfeed`), `Linux version` no log serial e marcador tardio antes de
qualquer panic (`Run /init`, `Freeing unused kernel`, ou panic VFS sem
rootfs — fim esperado sem initramfs, prova boot até o VFS). Com
initramfs informado, só `Run /init` prova PASS. Abort em `gic_of_init`
é FAIL mesmo com marcador depois no log. `QEMU_SMOKE_LOG` é removido
antes da rodada (log stale nunca vira PASS). Panic precoce, log vazio,
timeout sem marcador, arquivo ausente/vazio/magic errado, timeout
>60/0/negativo/texto, memória fora de 256..4096 MB e QEMU ausente são
FAIL com rc≠0.

## Uso

```sh
scripts/qemu-smoke-rodin.sh arch/arm64/boot/Image \
  arch/arm64/boot/dts/mediatek/mt6899-rodin.dtb
scripts/qemu-smoke-rodin.sh --virt arch/arm64/boot/Image  # prova a Image, nao o DTB rodin
scripts/qemu-smoke-rodin.sh --self-test   # 23 negativos + 2 positivos stub, sem QEMU
python3 -m unittest tests.test_qemu_smoke_rodin -v  # stub de QEMU
```

Nota: `.github/workflows/qemu-smoke.yml` roda `bash -n` + `--self-test`
fail-closed (script ausente = FAIL); com Image+DTB no CI, chamar o modo
`--virt` p/ provar a Image. HW continua 0%; smoke em `virt` não prova
MT6899 real nem o DTB rodin (GIC/console MT6899 não existem na `virt` —
ver `docs/real/73-qemu-smoke-local.md`).
