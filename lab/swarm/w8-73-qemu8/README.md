# w8-73-qemu8 — auditoria do workflow de smoke QEMU

**NAO-FLASHABLE. HW=0. `authorizes=false` em todo veredito.**
Nao executa QEMU, nao prova boot, nao prova probe mt6899.

O smoke atual do CI e falso: kernel no dispositivo nulo, rc mascarado
com `|| true` e echo de sucesso incondicional. `qemu8_audit.py` le o
YAML/shell do workflow e rejeita (fail-closed) esse padrao e variantes;
`qemu8_check.py` e a CLI (rc 0 honesto / rc 3 rejeitado).

```sh
python3 lab/swarm/w8-73-qemu8/qemu8_check.py .github/workflows/qemu-smoke.yml --json
python3 lab/swarm/w8-73-qemu8/qemu8_check.py --fixtures lab/swarm/w8-73-qemu8/fixtures
python3 -m unittest discover -s tests -p 'test_swarm_w8_73_qemu8.py' -v
```

Fixtures sinteticas (3 boas, 25 negativas) em `fixtures/` com
`manifest.json`. Detalhe e contrato: `docs/swarm/w8-73-qemu8.md`.
