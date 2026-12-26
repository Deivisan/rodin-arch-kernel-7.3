# w15-73-uffd15 — userfaultfd desenho, presenca null, sem fault alegado (offline)

NAO-FLASHABLE, `NO_GO_UFFD15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Matriz userfaultfd (core/fd,
registro opt-in, missing/wp/minor, resolucao copy/zeropage/continue)
e desenho de ciclo — **presenca null, nenhum fault alegado**
(config, sysctl, parametros, contadores e latencia todos `null`;
fd nao criado, regiao nao registrada, handler nao ativo).

- `uffd15_modelo.py` — constantes e `pode_registrar_fault` fail-closed.
- `uffd15_checker.py` — checker fail-closed multi-doc.
- `matriz.json`, `desenho-fault.json`, `parametros.json`,
  `proibicoes.json` — documentos validados em conjunto.
- `fixtures/` — mutacoes adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-uffd15/uffd15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_uffd15.py -v
```
