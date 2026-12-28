# w14-73-livepatch14 — desenho livepatch x kexec offline

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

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
