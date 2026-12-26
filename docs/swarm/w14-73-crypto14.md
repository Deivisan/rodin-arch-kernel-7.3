# w14-73-crypto14 — crypto ARM64 (CE/SVE) e desenho dm-crypt/fscrypt

Kernel 7.3, rodin/MT6899. **NAO-FLASHABLE**, veredito
`NO_GO_CRYPTO14`, `prova_hw=0`, `authorizes=false` (flash/probe/write
também `false`). Lane offline de desenho; nada aqui autoriza flash,
probe, escrita ou ativação de crypto no aparelho.

## Eixo

- **Extensões CE/SVE**: taxonomia genérica ARM64 (AES/SHA1/SHA256/
  SHA512/PMULL/CRC32 das Crypto Extensions; SVE/SVE2 e SVE AES/SHA3/
  SM4 vetoriais). Presença no rodin é **`null` honesto**: sem prova
  em hardware não se afirma presente **nem ausente**.
- **Sem aceleração/benchmark alegado**: `aceleracao_alegada=false`,
  `benchmark`/`throughput`/`desempenho` sempre `null`. Caminho CE/SVE
  na matriz é candidato de desenho, não caminho provado nem mais
  rápido no aparelho.
- **Matriz algoritmo×caminho**: AES-XTS, AES-GCM, ChaCha20-Poly1305,
  SHA-256/512, SHA3 × CE/PMULL/SVE/software genérico, com uso
  candidato (dm-crypt/fscrypt/integridade). Nenhum algoritmo ou
  caminho selecionado para o rodin (`null`).
- **dm-crypt (desenho)**: chave via keyring/userspace, nunca no repo
  ou cmdline, IV plain64 como desenho, setor/alinhamento a validar,
  wipe no fechamento, sem fallback silencioso. Sem chave, sem
  dispositivo, não habilitado.
- **fscrypt (desenho)**: policy por diretório, derivação por arquivo,
  nome cifrado, chave mestra fora do repo, remoção invalida cache,
  sem plaintext silencioso. Sem chave mestra, sem diretório, não
  habilitado.
- **Chave**: tamanhos 128/256 só como candidatos de desenho, nenhum
  selecionado; nenhuma chave real (nem de exemplo) em doc, fixture
  ou texto livre — hex longo em notas reprova.

## Fail-closed

Checker multi-doc (`crypto14_checker.py`) sobre os JSON gerados por
`crypto14_gen.py` a partir de `crypto14_modelo.py`. Reprova: vazio,
`"false"` como string, bool-como-int, negativo, `authorizes!=false`,
`prova_hw!=0`, presença CE/SVE afirmada (true ou false), alegação de
aceleração/benchmark, algoritmo selecionado, dm-crypt/fscrypt
habilitado, chave não-`null`, fallback plaintext, proibição
desbloqueada/removida, campo extra/ausente e contrabando em notas.
33 fixtures negativas em `fixtures/`, todas FAIL com código esperado.

## Como rodar

```bash
python3 -B lab/swarm/w14-73-crypto14/crypto14_gen.py --check
python3 -B lab/swarm/w14-73-crypto14/crypto14_checker.py
python3 -B -m unittest tests/test_swarm_w14_73_crypto14.py -v
```

PASS aqui significa apenas desenho coerente e ainda NO_GO — não é
prova de presença de CE/SVE, de desempenho ou de crypto funcional
no rodin.
