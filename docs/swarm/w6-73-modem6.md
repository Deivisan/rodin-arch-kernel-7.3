# w6-73-modem6 — arbitragem de propostas do modem (7.3, rodin/MT6899)

**NAO-FLASHABLE, HW=0.** Lane offline de julgamento de
*escalonamentos sintéticos* de propostas somente-leitura: nada
aqui abre canal CCCI, lê partição ou NVRAM, reseta o modem, vota
power, faz flash, reboot ou escrita em UFS. Sem push a partir
desta staging; integração é decisão do orquestrador.

## Relação com w1–w5 (eixo novo)

A `w1-73-modem` julga operações/alvos (allowlist CCCI + NVRAM
sagrada), a `w2-73-modem2` o plano (fases, canais, skew de
firmware, exceção), a `w3-73-modem3` a janela de observação
(amostragem, fontes, contadores, grafo sem ciclo), a
`w4-73-modem4` o comparativo baseline × candidate e a
`w5-73-modem5` a cadeia de custódia das evidências. Nenhuma
julga **várias propostas válidas disputando o modem ao mesmo
tempo**: cada uma, isolada, pode ser somente-leitura e ainda
assim o conjunto travar (deadlock), monopolizar, deixar uma lane
esperando para sempre (starvation) ou atropelar o cooldown de
uma exceção. Esta lane julga isso:

- **Leases por recurso**: `shared_read` coexiste com
  `shared_read` no mesmo recurso; `exclusive_read` exclui
  qualquer outro no recurso (fronteira `fim == início` não
  sobrepõe). NVRAM sagrada (`nvram_metadata`) e RF grosso
  (`ril_coarse`) só aceitam `shared_read` e janela ≤ 300 s —
  exclusivo ou janela longa sobre o sagrado é FAIL. Recurso
  fora da allowlist (`ttyC0`, `protect1`, `at_channel`...) e
  acesso `write`/`ioctl`/`rw` nem são vocabulário.
- **Concorrência calculada**: o pico simultâneo é computado dos
  intervalos (fim antes de início no mesmo instante) e tem que
  caber em `max_concurrent` (1–4); duração total ≤ 7200 s é o
  orçamento de exposição do conjunto, e tudo termina dentro do
  horizonte declarado (≤ 24 h).
- **Wait-for sem deadlock**: espera só por id conhecido, sem
  auto-espera nem duplicado, grafo acíclico com profundidade
  ≤ 4, quem espera só começa após o esperado terminar e sem
  **inversão de prioridade** (prioridade 1 é a maior; esperar
  por prioridade menor é FAIL).
- **Fairness**: política `fair_fifo` proíbe ultrapassagem
  (chegou antes, começa antes); `priority_with_aging` só permite
  ultrapassar com prioridade estritamente maior e exige
  `aging_enabled=true` exato (em FIFO, `false` exato). Espera
  `start - arrival` ≤ `max_wait_s` para todos (starvation),
  quota `max_per_lane` por lane de origem (w1–w5) e ao menos
  2 lanes distintas — arbitragem de uma lane só é monopólio.
  Preempção é só `none`: preemptar lease é reset disfarçado.
- **Cooldown pós-exceção**: nenhuma proposta começa na janela
  `[início, fim + cooldown)` de uma proposta
  `exception_metadata`, com cooldown obrigatório de 30–3600 s;
  começar exatamente em `fim + cooldown` passa.
- **Disposição sem auto-ação**: conflito/deadlock só
  `report_only`/`halt_and_report`/`escalate_to_operator`,
  `auto_action=none`, `max_auto_resets=0` exato, sem wakelock
  nem power-vote. `break_lease`/`force_start`/`accept_anyway`
  = FAIL.
- **Retenção**: 1–90 dias, `metadata_only`, redação `strict`,
  export `json`/`text`, `include` só com metadado do
  escalonamento e obrigatoriamente `schedule`+`arbitration`;
  `include_raw/include_identity/include_location=false` exatos.
  `proposal_id` é sintético (`synthetic-prop-<8 hex>`).

## Fail-closed

Manifesto `w6-73-modem6/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `synthetic=true` e `flashable/authorizes_flash/
authorizes_write/authorizes_reset/authorizes_power=false` (bool
exato — `0`/`"false"` não contam). Chave desconhecida/ausente em
qualquer nível, chave de conteúdo/identidade (`imei`, `imsi`,
`iccid`, `cell_id`, `location`, `serial`, `base64`...) em
qualquer profundidade, int com bool no lugar, lista fora do
teto (2–8 propostas / 4 esperas) = FAIL. CLI: 0 PASS, 1 FAIL,
2 entrada ilegível/ausente (também fail-closed).

A matriz é política de proposta sintética, não prova de
inventário de hardware/DT do rodin nem de comportamento real do
MD: o escalonamento prova coerência interna do conjunto, não
que as propostas descrevem o aparelho.

## Arquivos

- `lab/swarm/w6-73-modem6/modem6_matrix.py` — recursos/leases,
  políticas, fairness, cooldown e retenção.
- `lab/swarm/w6-73-modem6/modem6_checker.py` — checker + CLI,
  com pico de concorrência e grafo wait-for calculados.
- `lab/swarm/w6-73-modem6/fixtures/` — 56 fixtures
  (5 pass, 51 fail).
- `tests/test_swarm_w6_73_modem6.py` — fixtures, fronteiras de
  lease/cooldown/espera, ultrapassagem, CLI e fail-closed de
  tipos/ausências.

## Limites

Passar no checker **não autoriza** executar, observar, resetar,
escrever ou flashar nada; só diz que o escalonamento sintético é
sem conflito, sem deadlock e justo no papel. Execução real segue
exigindo OK explícito do Deivison.
