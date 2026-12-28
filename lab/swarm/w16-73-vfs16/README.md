# w16-73-vfs16 — desenho VFS offline (presenca null, sem mount)

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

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
