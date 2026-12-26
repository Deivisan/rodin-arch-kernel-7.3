# w3-73-boot3 — transições temporais e modos de falha do boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Terceira camada, sem repetir as anteriores:
`w1-73-boot` diz *se* pode avançar (gates G0–G5), `w2-73-boot2` diz *o que*
cada estágio entrega (handoff H0–H5); aqui cada **transição** precisa de
sinal observável, orçamento de tempo, assinatura de falha distinguível da
transição vizinha e janela sem escrita. `prior_layers` amarra as duas
camadas anteriores e adulterar é `E_PRIOR_LAYERS`. Nenhuma transição passa
hoje; este documento não propõe flash, reboot, troca de slot nem escrita
em UFS.

## Transições, dependências e critérios

Ordem (`chain_order`, adulterar é `E_CHAIN_ORDER`):
X1 → X2 → X3 → X4 → X5 → X0. Transição só deriva `pass` com todos os
critérios satisfeitos com evidência adequada, zero bloqueios e
dependências `pass` (cascata: X1 aberto derruba X2–X5 e X0).

| transição | depende | critérios (kind mínimo × qtd) | teto ms | bloqueios |
|---|---|---|---|---|
| X1 preloader→LK | — | C-X1-OBSERVABLE `bench_ro`; C-X1-TIMEOUT, C-X1-FAIL-SIGNATURE `paper_audit`; C-X1-NO-WRITE-WINDOW `static_check` | 2000 | 4 |
| X2 LK→kernel | X1 | C-X2-OBSERVABLE `bench_ro`; C-X2-HANDOFF-TIME `bench_ro`×2; C-X2-WATCHDOG, C-X2-FAIL-SIGNATURE `paper_audit` | 3000 | 4 |
| X3 kernel→initramfs | X2 | C-X3-UNPACK-TIME, C-X3-PANIC-SIGNATURE `qemu`; C-X3-WATCHDOG-PET, C-X3-FAIL-SIGNATURE `paper_audit` | 5000 | 4 |
| X4 initramfs→root | X3 | C-X4-SWITCHROOT-TIME, C-X4-FAIL-SIGNATURE `qemu`; C-X4-ROOT-WAIT-TIMEOUT, C-X4-RO-WINDOW `paper_audit` | 4000 | 4 |
| X5 root→userspace | X4 | C-X5-FIRST-SERVICE `qemu`; C-X5-LOGIN-OBSERVABLE, C-X5-FAIL-SIGNATURE `paper_audit` | 8000 | 3 |
| X0 abort/rollback | X1–X5 | C-X0-ABORT-TRIGGER-TIME, C-X0-ROLLBACK-DEADLINE `paper_audit`; C-X0-OK `human_ok` | 10000 | 3 |

Total: 22 critérios, 22 bloqueios canônicos (`B-X*`; fora do catálogo é
erro, não opinião).

Por que assinatura de falha por transição: sem ela, "tela preta" não diz
se travou no preloader, no LK ou no kernel — e diagnóstico errado é o
caminho para a escrita errada. Por que janela sem escrita (X1/X4): a
transição tem de ser observável e abortável antes de qualquer ponto em
que um timeout vire corrupção; root monta read-only (X4) pelo mesmo motivo.

## Timing: teto proposto, nunca medição

`timing_ms` declara orçamento por transição + `total`. Os valores atuais
são os **tetos** (2000/3000/5000/4000/8000/10000, total 32000 ms) — proposta
de limite para discutir, **não tempo medido no rodin** (reivindicar isso
na note/ref é `E_HW_CLAIM`). O checker impõe, fail-closed:

- chave extra/ausente `E_TIMING_KEYS`; bool/string `E_TIMING_TYPE`
  (bool não é int); zero/negativo `E_TIMING_NONPOSITIVE`;
- acima do teto da transição ou do total `E_TIMING_OVER_CAP`;
- `total` ≠ soma recomputada `E_TIMING_SUM` — total declarado nunca é
  confiável, igual à matriz;
- abort lento demais `E_TIMING_ABORT_LONG`: `X0×2 < soma(X1..X5)`, senão
  o rollback não é saída de emergência, é outro boot.

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **QEMU não prova preloader/LK**: `qemu` só X3–X5 (`E_QEMU_KIND_GATE`,
  neg-08); sinal de X1/X2 exige `bench_ro` (sonda read-only), e
  `bench_ro` fora de X1/X2 é `E_BENCH_KIND_GATE` (neg-09). Tempo de
  handoff LK→kernel exige **duas** evidências `bench_ro` independentes
  (neg-14) — uma leitura só não separa jitter de travamento.
- **Kind forte só onde prova**: `human_ok` só X0 (`E_HUMAN_KIND_GATE`),
  `hw_log` só X5 (`E_HW_KIND_GATE`, neg-38).
- **Uma prova, um contrato**: reutilizar evidência é `E_EVIDENCE_REUSE`
  (neg-13); duplicar ref é `E_DUP_EVIDENCE_REF` (neg-12).
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`
  (neg-31/32); claim de HW/tempo medido é `E_HW_CLAIM` (neg-33).
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita (`fastboot flash/boot/erase/set_active`,
  `dd if=`, mkfs, mtkclient, `reboot recovery`, `slot_suffix`…) é
  `E_WRITE_TOKEN`; ref com IP, caminho home ou segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo/malformado): tipo errado — inclusive
  `"1"` string e bool onde vai int —, chave extra/ausente, schema/lane/
  target/`chain_order`/`prior_layers` divergentes, `flashable`/
  `authorizes` ≠ false, sem `STOP_BEFORE_FLASH`, `hw_proof` ≠ 0, timing
  fora das regras acima, critério `satisfied=true` sem evidência
  suficiente/forte (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`), evidência
  desconhecida/duplicada/reutilizada, critério aberto com evidência
  (`E_OPEN_WITH_EVIDENCE`), dependências/matriz adulteradas
  (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`, inclusive bloqueio presente com claimed pass).
- **Fail honesto** (estado real consistente): `F_CRITERION_OPEN` +
  `F_BLOCKER_PRESENT`. É o `manifest.current.json`:
  `FAIL errors=0 fails=44` = 22 critérios abertos + 22 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), 23 evidências inventadas (handoff ×2).
  PASS = consistência interna; `flashable=false`, `authorizes=false`,
  `hw_proof=0` e `STOP_BEFORE_FLASH` valem igual.

## Uso

```sh
python3 -B lab/swarm/w3-73-boot3/boot3.py \
  lab/swarm/w3-73-boot3/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w3-73-boot3/boot3.py \
  lab/swarm/w3-73-boot3/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w3_73_boot3 -v
```

38 fixtures negativas em `lab/swarm/w3-73-boot3/fixtures/` (delta sobre
example/current com código esperado): invariantes, schema string/bool,
claimed pass aberto/com bloqueio, qemu no preloader, bench/human/hw fora
da transição, evidência desconhecida/duplicada/reutilizada/insuficiente/
fraca, matriz/deps/chain/prior adulterados, timing soma/teto/bool/zero/
abort-longo/chave-extra, bloqueio/critério inventados, sha inválido,
token de escrita, ref privada, human/hw não-sintéticos, claim de HW,
chave extra, satisfied sem evidência, aberto com evidência. Testes ainda
cobrem cascata X1→todos, unicidade das 23 evidências e RCs da CLI (0/1/2).

## Próximos passos (sem flash)

Definir offline o sinal observável e a assinatura de falha de X1/X2
(papel, a partir do que w1/w2 já catalogaram) antes de qualquer sonda;
watchdog do LK (X2) e pet no kernel (X3) precisam de fonte primária, não
de chute. X0 continua dependendo de OK humano nomeado fora do manifesto
— nenhum orçamento de tempo substitui isso.
