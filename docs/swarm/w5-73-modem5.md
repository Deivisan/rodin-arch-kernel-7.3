# w5-73-modem5 — cadeia de custódia das evidências do modem (7.3, rodin/MT6899)

**NAO-FLASHABLE, HW=0.** Lane offline de julgamento de *bundles de
evidências sintéticas*: nada aqui abre canal CCCI, lê partição ou
NVRAM, reseta o modem, vota power, faz flash, reboot ou escrita em
UFS. Sem push a partir desta staging; integração é decisão do
orquestrador.

## Relação com w1–w4 (eixo novo)

A `w1-73-modem` julga operações/alvos (allowlist CCCI + NVRAM
sagrada), a `w2-73-modem2` o plano (fases, canais, skew de
firmware, exceção), a `w3-73-modem3` a janela de observação
(amostragem, fontes, contadores, grafo sem ciclo) e a
`w4-73-modem4` o comparativo baseline × candidate. Nenhuma julga a
**proveniência do pacote que chega para revisão**: entrada trocada,
removida, reordenada ou reaproveitada de outro bundle passaria
invisível se cada resumo, isolado, parecesse são. Esta lane julga
isso:

- **Hash-chain recomputável**: entradas `seq` contíguas desde 0,
  `prev_digest` encadeado desde o genesis (64 zeros) e
  `entry_digest = sha256("w5-73-modem5|seq|kind|source_lane|prev|payload")`
  conferido entrada a entrada. Trocar payload, remover ou
  reordenar quebra o elo ou o digest. Recalcular a cadeia inteira
  muda o head — e aí o quorum antigo aprova outro head (FAIL).
- **Origem por kind**: inventário abre (único), relatório fecha
  (único, no fim), ao menos uma entrada substantiva
  (hash/janela/comparativo/exceção), e cada kind só vem da lane que
  sabe produzi-lo (`comparison_summary` só da w4, `hash_summary`
  só da w1...). `raw_dump`, `nvram_content`, `at_transcript` e
  afins nem são kind.
- **Quorum por papel, ligado ao head**: 2–3 aprovações exigidas,
  papéis distintos sem duplicar, `modem_reviewer` e
  `nvram_guardian` obrigatórios, só `approve`, cada aprovação com
  `bound_head_digest` igual ao head e `approval_digest` recomputável.
  Papel viaja, identidade nunca.
- **Frescura e revogação**: `age_s < valid_for_s` (300 s a 24 h;
  no limite exato já expirou), skew de relógio ≤ 300 s, consulta de
  revogação obrigatória (`checked=true`, `revoked=false`), época do
  bundle igual à época de revogação conhecida (consulta velha não
  prova nada) e nenhum digest revogado pode ser head ou payload.
- **NVRAM sagrada**: `nvram_mode` só `none`/`metadata_only`,
  `sacred_write/contains_raw/contains_identity=false` exatos,
  `bundle_id` sintético (`synthetic-<8 hex>` — serial real não
  viaja). Digest viaja, dado nunca.
- **Disposição sem auto-ação**: adulteração só
  `report_only`/`halt_and_report`/`escalate_to_operator`,
  `auto_action=none`, `max_auto_resets=0` exato, sem wakelock nem
  power-vote. `accept_anyway`/`reapprove_automatically` = FAIL.
- **Retenção**: 1–90 dias, `metadata_only`, redação `strict`,
  export `json`/`text`, `include` só com metadado da custódia e
  obrigatoriamente `chain`+`quorum`.

## Fail-closed

Manifesto `w5-73-modem5/v1` com `kernel=7.3`, `device=rodin`,
`soc=mt6899`, `synthetic=true` e `flashable/authorizes_flash/
authorizes_write/authorizes_reset/authorizes_power=false` (bool
exato — `0`/`"false"` não contam). Chave desconhecida/ausente em
qualquer nível, chave de conteúdo/identidade (`imei`, `imsi`,
`iccid`, `cell_id`, `location`, `reviewer_name`, `base64`...) em
qualquer profundidade, digest maiúsculo/curto/zero, lista fora do
teto (16 entradas / 4 aprovações / 8 revogados) = FAIL. CLI:
0 PASS, 1 FAIL, 2 entrada ilegível/ausente (também fail-closed).

A matriz é política de proposta sintética, não prova de inventário
de hardware/DT do rodin nem de comportamento real do MD: a cadeia
prova integridade interna do pacote, não que os resumos descrevem
o aparelho.

## Arquivos

- `lab/swarm/w5-73-modem5/modem5_matrix.py` — kinds/origens, quorum,
  frescura/revogação, disposição e retenção.
- `lab/swarm/w5-73-modem5/modem5_checker.py` — checker + CLI,
  com `entry_digest`/`approval_digest` canônicos.
- `lab/swarm/w5-73-modem5/fixtures/` — 53 fixtures (4 pass, 49 fail).
- `tests/test_swarm_w5_73_modem5.py` — fixtures, adulteração,
  recálculo malicioso sem quorum, limite de frescura, CLI e
  fail-closed de tipos/ausências.

## Limites

Passar no checker **não autoriza** executar, observar, resetar,
escrever ou flashar nada; só diz que o bundle sintético está
íntegro, fresco, não revogado e aprovado neste head, no papel.
Execução real segue exigindo OK explícito do Deivison.
