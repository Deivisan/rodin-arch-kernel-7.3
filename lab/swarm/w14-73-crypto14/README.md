# w14-73-crypto14 — crypto ARM64 CE/SVE + dm-crypt/fscrypt (desenho, offline)

NAO-FLASHABLE, `NO_GO_CRYPTO14`, `prova_hw=0`, `authorizes=false`
(e `authorizes_flash/probe/write=false`). Eixo novo: extensões
Crypto Extensions/SVE como taxonomia com **presença `null` honesto**
(nem presente nem ausente afirmado no rodin/MT6899), **sem alegação
de aceleração/benchmark**, matriz algoritmo×caminho só de desenho e
dm-crypt/fscrypt só como desenho, **sem chave real**.

- `crypto14_modelo.py` — constantes e helpers fail-closed.
- `crypto14_gen.py` — gera os JSON do modelo (`--check` confere).
- `crypto14_checker.py` — checker fail-closed multi-doc.
- `extensoes.json`, `matriz.json`, `desenho-dmcrypt.json`,
  `desenho-fscrypt.json`, `proibicoes.json` — docs validados juntos.
- `fixtures/` — 33 mutações adversariais, todas devem FAIL.

```bash
python3 -B lab/swarm/w14-73-crypto14/crypto14_checker.py
python3 -B -m unittest tests/test_swarm_w14_73_crypto14.py -v
```
