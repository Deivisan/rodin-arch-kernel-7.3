# w15-73-ima15 — IMA/EVM integridade (desenho, offline)

NAO-FLASHABLE, `NO_GO_IMA15`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo novo: IMA
(medição/appraisal/auditoria, política, templates) e EVM
(HMAC/assinatura sobre metadados, xattr `security.ima`/`security.evm`)
como taxonomia com **presença `null` honesto** (nem presente nem
ausente afirmado no rodin/MT6899), **sem medição alegada** e
**hash `null`** em toda a lane — sem lista de medições, assinatura,
valor de PCR, xattr ou chave.

- `ima15_modelo.py` — constantes e helpers fail-closed.
- `ima15_gen.py` — gera os JSON do modelo (`--check` confere).
- `ima15_checker.py` — checker fail-closed multi-doc.
- `componentes.json`, `matriz.json`, `desenho-ima.json`,
  `desenho-evm.json`, `proibicoes.json` — docs validados juntos.
- `fixtures/` — 48 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-ima15/ima15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_ima15.py -v
```
