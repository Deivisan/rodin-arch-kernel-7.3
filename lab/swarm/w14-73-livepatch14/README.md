# w14-73-livepatch14 — desenho livepatch x kexec offline

NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5 nenhum cumprido,
placar 54/190 intacto. Presenca de livepatch no 7.3/rodin nao
conferida (`null`), nenhum patch aplicado, nenhum modulo carregado.
Relacao com kexec e desenho conceitual; o desenho de kexec/kdump e
da lane `w9-73-kexec9` e nao e duplicado aqui.

```sh
python3 lab/swarm/w14-73-livepatch14/livepatch14_gen.py
python3 lab/swarm/w14-73-livepatch14/livepatch14_checker.py
python3 -B -m unittest tests.test_swarm_w14_73_livepatch14 -v
```

Detalhe em `docs/swarm/w14-73-livepatch14.md`.
