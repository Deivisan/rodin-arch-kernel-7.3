# w9-73-kexec9 — politica kexec/kdump offline

NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5 nenhum cumprido,
placar 54/190 intacto. Desenho offline apenas: nao carrega kernel,
nao dispara kdump, nao reboota, nao flasheia, nao toca UFS.

```sh
python3 lab/swarm/w9-73-kexec9/kexec9_gen.py
python3 lab/swarm/w9-73-kexec9/kexec9_checker.py
python3 -B -m unittest tests.test_swarm_w9_73_kexec9 -v
```

Detalhe em `docs/swarm/w9-73-kexec9.md`.
