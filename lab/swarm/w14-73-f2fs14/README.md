# w14-73-f2fs14

Desenho F2FS vs rootfs RO/erofs9 (kernel 7.3, rodin/MT6899):
NAO-FLASHABLE, HW=0, `authorizes=false`, verdict `BLOCKED`.
Rootfs EROFS `ro`, overlay upper tmpfs; F2FS não é rootfs nem upper,
só candidato futuro a dados persistentes. Sem mount/format alegado,
zero escrita em UFS. Detalhe: `docs/swarm/w14-73-f2fs14.md`.

```sh
python3 -B f2fs14_gen_fixtures.py --check
sh run.sh
```
