# w15-73-swap15 — desenho de presença de swap 7.3 (offline)

NAO-FLASHABLE, `NO_GO_SWAP15`, `prova_hw=0`,
`authorizes_flash/probe/write=false`. Nenhum hardware tocado, nenhum
flash/reboot, nenhuma escrita em UFS/GPT/partição, nenhum push nesta
lane (staging local).

Eixo: **matriz de presença/topologia de swap desenhada, presença no
rodin `null`** — distinto da lane `w9-73-zram9` (dimensionamento e
algoritmo de compressão de zram), que aqui é só referência cruzada,
sem duplicar tamanho, fração, ratio ou algoritmo.

- `matriz-presenca.json` — 6 topologias desenhadas (sem swap, zram só
  referência, swapfile, partição, híbridos) e 5 superfícies de
  configuração (fstab, systemd swap unit, cmdline, sysctl swappiness,
  proc_swaps); presença/atividade/caminho/prioridade/valor no rodin
  são `null` em todas as linhas. `false` também falha: afirmaria
  ausência sem prova; só `null` é desconhecido.
- `cadeia-ativacao.json` — 7 etapas desenhadas em ordem (detecção →
  validação → autorização humana → preparação → ativação →
  verificação → reversão), nenhuma executada, gates bloqueados.
  Nenhum swapon executado nem alegado (`swapon_alegado=false`).
- `proibicoes.json` — 12 proibições bloqueadas (swapon/swapoff/mkswap,
  criar swapfile/partição, editar fstab/systemd unit, set swappiness,
  afirmar presença/atividade/prioridade, duplicar a zram9).
- `swap15_modelo.py` / `swap15_checker.py` — módulos prefixados,
  checker fail-closed multi-doc (chaves exatas, bools estritos,
  null estrito, ordem/conjunto exatos, cross-checks, anti-contrabando
  em notas). rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
- `fixtures/` — 36 fixtures negativas, todas FAIL com código esperado.

```bash
python3 -B lab/swarm/w15-73-swap15/swap15_checker.py
python3 -B -m unittest tests/test_swarm_w15_73_swap15.py -v
```
