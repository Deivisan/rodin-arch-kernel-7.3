# w16-73-vfs16 — desenho VFS offline (presenca null, sem mount)

NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5 nenhum cumprido,
placar 54/190 intacto. Presenca de suporte VFS/pseudo-fs no
7.3/rodin nao conferida (`null`); nenhum mount, remount, bind ou
pivot realizado ou alegado. VFS nao e filesystem concreto nem
persistencia; rootfs (`w9-73-erofs9`), overlay
(`w14-73-overlayfs14`), dados (`w14-73-f2fs14`) e namespaces
(`w15-73-namespaces15`) sao referenciados, nao duplicados.

```sh
python3 -B lab/swarm/w16-73-vfs16/vfs16_gen.py --check
python3 -B lab/swarm/w16-73-vfs16/vfs16_checker.py
python3 -B -m unittest tests.test_swarm_w16_73_vfs16 -v
```

Detalhe em `docs/swarm/w16-73-vfs16.md`.
