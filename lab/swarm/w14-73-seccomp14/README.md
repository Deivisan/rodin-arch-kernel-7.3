# w14-73-seccomp14

Seccomp (desenho de presença/filtro, auditoria log → enforcing),
kernel 7.3 rodin. NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5
fechados, placar 54/190. Presença/modo `null`; nenhum filtro alegado
aplicado. Ver `docs/swarm/w14-73-seccomp14.md`.

```sh
python3 seccomp14_gen.py && python3 seccomp14_checker.py
```
