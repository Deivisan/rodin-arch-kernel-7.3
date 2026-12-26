# w4-73-modem4 — comparativo baseline x candidate do modem (7.3, rodin/MT6899)

**NAO-FLASHABLE.** Lane offline de julgamento de *comparativos*
entre dois resumos sintéticos de janela do modem: nada aqui abre
canal CCCI, reseta o modem, vota power, segura wakelock, lê
partição, faz flash, reboot ou escrita em UFS. Sem push a partir
desta staging; integração é decisão do orquestrador.

## Relação com w1/w2/w3

A `w1-73-modem` julga operações/alvos (allowlist CCCI + NVRAM
sagrada), a `w2-73-modem2` julga o plano (fases, canais, skew de
firmware, exceção) e a `w3-73-modem3` julga a janela de observação
(amostragem, fontes, contadores, grafo sem ciclo). Esta lane julga
o que nenhuma das três vê: **se o candidate regrediu em relação ao
baseline — e se o veredito declarado bate com os números**:

- **Comparabilidade**: `mode=baseline_vs_candidate`,
  `same_device_profile=true` e `same_window_params=true` exatos,
  `min_samples_each` 5..360 (int exato, bool não conta) e
  `sample_count` idêntico nos dois resumos. Janela incomparável
  não gera veredito = FAIL.
- **Resumos coerentes**: exatamente `baseline` depois `candidate`,
  estado final da allowlist, contagens 0..total,
  `ready+halted <= sample_count` e estado final com rastro nas
  contagens (`ready` sem `ready_samples`, `halted` sem
  `halted_samples`, `exception` sem `exception_count` = FAIL).
- **Regressão calculada** (não declarada): delta de exceções acima
  de `max_exception_delta` (teto 4), queda da razão de prontidão
  acima de `max_ready_ratio_drop_permille` (teto 200‰, razão em
  permil inteiro), queda de posto do estado final
  (`ready>booting>off>exception>halted>unknown`) ou `halted` novo
  no candidate. `allow_final_state_regression` e
  `allow_new_halted` são `false` exatos: tolerância larga é gate
  furado = FAIL.
- **Veredito conferido**: `declared_outcome` (`pass`/`regression`)
  tem que ser igual ao calculado — regressão maquiada de pass e
  falso alarme de regressão são ambos FAIL. Regressão declarada
  honestamente **passa** no checker: ele julga a honestidade do
  comparativo, não a saúde do modem.
- **Resposta sem auto-ação**: `on_regression` só
  `report_only`/`halt_and_report`/`escalate_to_operator`,
  `on_pass` só `report_only`/`archive_metadata_only`,
  `auto_action=none`, `max_auto_resets=0` exato,
  `wake_lock=false` e `power_vote=false`. Auto-reset, rollback de
  firmware, flash do candidate ou escrita em NVRAM = FAIL.
- **Retenção**: 1..90 dias, `store=metadata_only`,
  `redaction_profile=strict`, export `json`/`text`, `include` só
  com metadado do comparativo e obrigatoriamente
  `deltas`+`verdict`; `include_raw/include_identity/
  include_location=false` exatos.

## Fail-closed

Manifesto `w4-73-modem4/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899` e `flashable/authorizes_flash/authorizes_write/
authorizes_reset/authorizes_power=false` (bool exato — `0`/`1` não
contam). Chave desconhecida/ausente em qualquer nível, chave de
conteúdo/identidade (`imei`, `imsi`, `iccid`, `cell_id`,
`location`, `operator_name`, `base64`...) em qualquer profundidade
= FAIL. CLI: 0 PASS, 1 FAIL, 2 entrada ilegível/ausente (também
fail-closed).

A matriz é política de proposta sintética, não prova de inventário
de hardware/DT do rodin nem de comportamento real do MD: resumo
real só se confirma no aparelho, fora desta lane.

## Arquivos

- `lab/swarm/w4-73-modem4/modem4_matrix.py` — comparabilidade/postos/
  tolerâncias/veredito/retenção.
- `lab/swarm/w4-73-modem4/modem4_checker.py` — checker + CLI.
- `lab/swarm/w4-73-modem4/fixtures/` — 58 fixtures (6 pass, 52 fail).
- `tests/test_swarm_w4_73_modem4.py` — fixtures, mutações críticas,
  limite exato da tolerância, CLI e fail-closed de tipos/ausências.

## Limites

Passar no checker **não autoriza** observar o aparelho, promover
candidate, rollback, reset/power/escrita/flash; só diz que o
comparativo é comparável, coerente e com veredito honesto no
papel. Execução real segue exigindo OK explícito do Deivison.
