# w3-73-modem3 — janela de observacao do modem (7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de *janelas de
observacao* somente-leitura: nada aqui abre canal CCCI, reseta o
modem, vota power, segura wakelock, le particao, faz flash, reboot
ou escrita em UFS. Sem push a partir desta staging; integracao e
decisao do orquestrador.

## Relacao com w1/w2

A `w1-73-modem` julga operacoes/alvos (allowlist CCCI + NVRAM
sagrada) e a `w2-73-modem2` julga o plano (fases, canais, skew de
firmware, excecao). Esta lane julga o que nenhuma das duas ve: **como
observar o MD ao longo do tempo sem perturbar o aparelho**:

- **Janela/amostragem**: `duration_s` 10..3600, `interval_s` 1..60
  (int exato, bool nao conta), duracao multipla do intervalo e
  `max_samples = duration/interval` (teto 360). Polling agressivo ou
  janela longa = carga/wakelock disfarcado = FAIL.
- **Fontes de metadado**: allowlist com kind/access por fonte
  (`md_state` obrigatoria). RF/SIM so `coarse_only` via
  `ril_metadata` — estado grosso sim, identidade de assinante nunca.
  `ttyC*`/`ccci_ioctl` nem sao fonte aqui.
- **Contadores**: nome/unidade da matriz, `monotonic=true` e
  `reset_on_read=false` exatos — ler contador nao pode mutar o MD.
  Contador de comando AT/NVRAM/reset forcado = FAIL.
- **Grafo de transicoes observadas**: estados
  `unknown/off/booting/ready/exception/halted`, arestas da matriz,
  sem self-loop, sem duplicar e **sem ciclo** (janela unica; ciclo
  declarado e loop de restart disfarcado). `halted` e sumidouro e
  `exception` so vai para `halted`: sair para `booting`/`ready` e
  auto-restart = FAIL. Gatilhos `auto_reset`, `timer_restart`,
  `watchdog_kick`, `at_command`, `power_cycle` proibidos.
- **Limiar**: `max_exceptions` 0..16, ao estourar so
  `halt_and_report`/`collect_metadata_and_halt`, com
  `max_auto_resets=0` exato, `wake_lock=false` e `power_vote=false`.
- **Relatorio**: `json`/`text`, `timestamp_mode=relative_seconds`
  (relogio de parede nao), `include` so com metadado da observacao e
  obrigatoriamente `states`+`counters`; `raw_logs`, dump, `cell_id`,
  localizacao e identidade = FAIL.

## Fail-closed

Manifesto `w3-73-modem3/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899` e `flashable/authorizes_flash/authorizes_write/
authorizes_reset/authorizes_power=false` (bool exato — `0`/`1` nao
contam). Chave desconhecida/ausente em qualquer nivel, chave de
conteudo/identidade (`imei`, `imsi`, `iccid`, `cell_id`, `location`,
`base64`...) em qualquer profundidade, lista vazia ou acima do teto
(8 fontes / 8 contadores / 12 transicoes) = FAIL. CLI: 0 PASS,
1 FAIL, 2 entrada ilegivel/ausente (tambem fail-closed).

A matriz e politica de proposta sintetica, nao prova de inventario
de hardware/DT do rodin: fonte/contador reais so se confirmam no
aparelho, fora desta lane.

## Arquivos

- `lab/swarm/w3-73-modem3/matrix.py` — janela/fontes/contadores/grafo.
- `lab/swarm/w3-73-modem3/checker.py` — checker + CLI.
- `lab/swarm/w3-73-modem3/fixtures/` — 42 fixtures (4 pass, 38 fail).
- `tests/test_swarm_w3_73_modem3.py` — fixtures, mutacoes criticas,
  CLI e fail-closed de tipos/ausencias.

## Limites

Passar no checker **nao autoriza** observar o aparelho nem executar
o manifesto; so diz que a janela e limitada, somente-leitura e sem
auto-restart no papel. Execucao real, qualquer reset/power/escrita/
flash seguem exigindo OK explicito do Deivison.
