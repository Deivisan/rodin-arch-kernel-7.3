# w15-73-keyring15 — kernel keyring (desenho, offline)

NAO-FLASHABLE, `NO_GO_KEYRING15`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo: tipos de chave,
keyrings e confiança como taxonomia com **presença e config `null`
honestos** (nem presente nem ausente afirmado no rodin/MT6899),
**sem chave, certificado, serial ou assinatura alegados** e matriz
tipo×keyring só de desenho, **sem material real**.

- `keyring15_modelo.py` — constantes e helpers fail-closed.
- `keyring15_gen.py` — gera os JSON do modelo (`--check` confere).
- `keyring15_checker.py` — checker fail-closed multi-doc.
- `tipos.json`, `matriz.json`, `desenho-ciclo.json`,
  `desenho-confianca.json`, `proibicoes.json` — docs validados juntos.
- `fixtures/` — 35 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w15-73-keyring15/keyring15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_keyring15.py -v
```
