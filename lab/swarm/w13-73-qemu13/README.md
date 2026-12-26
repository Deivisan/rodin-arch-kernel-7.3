# w13-73-qemu13 — workflow honesto minimo por desenho

NAO-FLASHABLE, HW=0, `authorizes=false`. Spec fechada
(`fixtures/good.json`) -> workflow minimo deterministico gerado
(1 job, 3 steps, trigger manual, `contents: read`, QEMU `virt`/TCG
com teto de 60s, sha antes, grep da sentinela antes do echo).
Nao executa QEMU; nao audita YAML alheio (isso e a w8).

```sh
python3 qemu13_check.py check  --spec fixtures/good.json
python3 qemu13_check.py render --spec fixtures/good.json
python3 -m unittest discover -s ../../../tests \
    -p 'test_swarm_w13_73_qemu13.py' -v
```

22 fixtures negativas em `fixtures/neg-*.json`, veredito+codigo
esperado em `fixtures/manifest.json`. Detalhe: `docs/swarm/w13-73-qemu13.md`.
