# w3-73-qemu3 — NAO-FLASHABLE

Gate offline fail-closed do bundle de evidência QEMU `virt` do kernel
7.3: manifesto fechado com hashes + argv fechado (teto 60s, sem
`-dtb`/disco/rede) + gate de DT (rodin na virt rejeitado; DT adaptado
com nós mt6899 só `DIAGNOSTIC_ONLY`) + log com marcos em ordem.

**HW = 0%. `probe_mt6899_proven=false` sempre.** Único PASS é
`PASS_QEMU_ONLY` (exit 0); `DIAGNOSTIC_ONLY` sai 3; FAIL sai 2.
Nunca flasheia, nunca toca UFS/GPT/partição, sem push deste staging.

```sh
python3 lab/swarm/w3-73-qemu3/check_qemu3.py argv  --manifest manifest.json
python3 lab/swarm/w3-73-qemu3/check_qemu3.py check --manifest manifest.json \
    --log boot.log --elapsed 12.3
python3 -m unittest discover -s tests -p 'test_swarm_w3_73_qemu3.py' -v
```

Detalhe: `docs/swarm/w3-73-qemu3.md`.
