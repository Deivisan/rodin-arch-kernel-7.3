# w2-73-modem2 — plano do modem: fases, canais, firmware, excecao (7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de *planos*: nada aqui
abre canal CCCI, reseta o modem, le particao, faz flash, reboot ou
escrita em UFS. Sem push a partir desta staging; integracao e
decisao do orquestrador.

## Relacao com a w1

A `w1-73-modem` julga operacoes/alvos (allowlist CCCI + NVRAM
sagrada, hash com leitura dupla). Esta lane julga o plano inteiro
em volta disso — o que a w1 nao ve:

- **Sequencia de fases** `inventory < probe < hash < report`: todas
  obrigatorias, sem voltar, sem pular, sem passo duplicado e sem
  acao fora da sua fase (`hash_firmware` em `inventory` = FAIL).
  Acoes `reset_md`, `power_cycle`, `send_at`, `restart_rild`,
  `flash_firmware`, `write_nvram` sao proibidas em qualquer fase.
- **Inventario de canais CCCI**: canal conhecido, sem duplicar,
  com transporte/direcao/acesso da matriz. `ttyC0/1` e `ccci_ioctl`
  so aceitam estado/metadado e direcao `none` — trafego `tx`
  (comando AT disfarcado) e acesso `rw`/`ioctl` sao FAIL.
- **Coerencia de firmware do MD**: par `md1img`+`md1dsp`
  obrigatorio, versao `x.y.z`, sha256 valido e **skew** proibido
  (major.minor do par devem casar; patch pode divergir). Particao
  sagrada (`nvram`, `protect1`...) declarada como firmware = FAIL.
- **Politica de excecao**: em excecao do MD, so
  `halt_and_report`/`collect_metadata_and_halt`, com
  `max_auto_resets` **0 exato** (nem `false`, nem `1` "so uma vez")
  e coleta so de metadado/codigo — `core_dump`, `memory_dump`,
  `raw_logs`, `nvram_content` sao FAIL.

## Fail-closed

Manifesto `w2-73-modem2/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899` e `flashable/authorizes_flash/authorizes_write/
authorizes_reset=false` (bool exato — `0` nao conta). Chave
desconhecida/ausente em qualquer nivel, chave de
conteudo/identidade (`imei`, `imsi`, `iccid`, `base64`...) em
qualquer profundidade, lista vazia ou acima do teto
(16 fases / 16 canais / 8 firmwares) = FAIL. CLI: 0 PASS, 1 FAIL,
2 entrada ilegivel/ausente (tambem fail-closed).

A matriz e politica de proposta sintetica, nao prova de inventario
de hardware/DT do rodin: canal/versao reais so se confirmam no
aparelho, fora desta lane.

## Arquivos

- `lab/swarm/w2-73-modem2/matrix.py` — fases/canais/firmware/politica.
- `lab/swarm/w2-73-modem2/checker.py` — checker + CLI.
- `lab/swarm/w2-73-modem2/fixtures/` — 32 fixtures (4 pass, 28 fail).
- `tests/test_swarm_w2_73_modem2.py` — fixtures, mutacoes criticas,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** executar o plano no aparelho;
so diz que ele e somente-leitura, ordenado e sem auto-reset no
papel. Execucao real, qualquer reset/escrita/flash seguem exigindo
OK explicito do Deivison.
