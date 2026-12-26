# w4-73-boot4 — recuperação e diagnóstico offline do boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Quarta camada, sem repetir as anteriores:
`w1-73-boot` diz *se* pode avançar (gates G0–G5), `w2-73-boot2` diz *o que*
cada estágio entrega (handoff H0–H5), `w3-73-boot3` diz *quando* cada
transição falha (X1–X5/X0, timing); aqui é **o que fazer depois da falha
sem escrever nada**: classificar, preservar evidência, decidir retry,
entrar em safe-state e escalar — ou parar. `prior_layers` amarra as três
camadas anteriores e adulterar é `E_PRIOR_LAYERS`. Nenhum gate passa hoje;
este documento não propõe flash, reboot, troca de slot, retry em hardware
nem escrita em UFS.

## Gates, dependências e critérios

Ordem (`chain_order`, adulterar é `E_CHAIN_ORDER`):
Y1 → Y2 → Y3 → Y4 → Y5 → Y0. Gate só deriva `pass` com todos os critérios
satisfeitos com evidência adequada, zero bloqueios e dependências `pass`
(cascata: Y1 aberto derruba Y2–Y5 e Y0).

| gate | depende | critérios (kind mínimo) | bloqueios |
|---|---|---|---|
| Y1 classificar | — | C-Y1-SIGNATURE-MAP, C-Y1-UNKNOWN-DEFAULT-STOP, C-Y1-STAGE-ATTRIBUTION `paper_audit`; C-Y1-UNAMBIGUOUS `static_check` | 4 |
| Y2 preservar | Y1 | C-Y2-RO-CAPTURE `bench_ro`; C-Y2-HASH-CHAIN `static_check`; C-Y2-REDACTION, C-Y2-RETENTION `paper_audit` | 4 |
| Y3 retry | Y2 | C-Y3-TRANSIENT-ONLY, C-Y3-DETERMINISTIC-NO-RETRY `paper_audit`; C-Y3-BUDGET `static_check`; C-Y3-BACKOFF-MODEL `qemu` | 4 |
| Y4 safe-state | Y3 | C-Y4-NO-WRITE `static_check`; C-Y4-WATCHDOG, C-Y4-POWER-STATE `paper_audit`; C-Y4-EXIT-CONDITION `qemu` | 4 |
| Y5 escalar | Y4 | C-Y5-HANDOFF-PACKET, C-Y5-TIMEBOX `paper_audit`; C-Y5-NO-AUTO-ESCALATION `static_check`; C-Y5-OK `human_ok` | 4 |
| Y0 denylist | Y1–Y5 | C-Y0-WRITE-DENYLIST, C-Y0-SLOT-DENYLIST `static_check`; C-Y0-RETRY-DENYLIST `paper_audit` | 3 |

Total: 23 critérios, 23 bloqueios canônicos (`B-Y*`; fora do catálogo é
erro, não opinião).

Por que preservar antes de retry (Y2 antes de Y3): retry sem evidência
preservada destrói justamente o sinal que distinguiria falha transitória
de determinística — e a segunda tentativa vira chute. Por que Y0 por
último e dependendo de todos: a denylist só vale auditada contra o fluxo
inteiro, não como lista solta.

## Tabela de decisão: só parar

`decision_table` é canônica e recomputada (`E_DECISION_TABLE`): as cinco
assinaturas de transição de w3 (`SIG-PRELOADER-TIMEOUT` X1 …
`SIG-USERSPACE-FAIL` X5) mapeiam para `STOP_AND_PRESERVE`;
`SIG-UNKNOWN` mapeia para `STOP_AND_ESCALATE`. A allowlist de ações tem
**só essas duas** — qualquer outra (`RETRY`, flash, reboot…) é
`E_ACTION_FORBIDDEN` (neg-09), assinatura duplicada é `E_DECISION_DUP`.
Não existe ação de retry nesta lane: retry é orçamento modelado (abaixo),
nunca comando.

## Retry: orçamento offline, hoje zero

`retry_policy` declara o modelo, não uma autorização. Hoje
(`manifest.current.json`) `max_attempts=0`, `backoff_ms=[]`,
`total_backoff_ms=0`: retry nenhum. O teto do modelo (example sintético:
3 tentativas, backoff 1000/2000/4000 ms, total 7000 ms) é imposto
fail-closed:

- `deterministic_retry`/`unknown_retry` ≠ false é
  `E_RETRY_DETERMINISTIC`/`E_RETRY_UNKNOWN` — falha determinística e
  assinatura desconhecida **nunca** retentam;
- `evidence_preserved_before_retry` ≠ true é `E_RETRY_PRESERVE`;
- `max_attempts` bool/string `E_RETRY_TYPE` (bool não é int), fora de
  0–3 `E_RETRY_CAP`; chave extra/ausente `E_RETRY_KEYS`;
- `len(backoff_ms) ≠ max_attempts` `E_RETRY_BACKOFF_LEN`; zero/negativo
  `E_RETRY_BACKOFF_NONPOSITIVE`; espera > 8000 ms `E_RETRY_BACKOFF_CAP`;
  não estritamente crescente `E_RETRY_BACKOFF_ORDER`;
- `total_backoff_ms` ≠ soma recomputada `E_RETRY_SUM`, > 15000 ms
  `E_RETRY_TOTAL_CAP` — total declarado nunca é confiável, igual à matriz.

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **Kind forte só onde prova**: `bench_ro` só Y2 (preservação read-only,
  `E_BENCH_KIND_GATE`), `qemu` só Y3/Y4 (modelo offline de backoff/saída;
  emulação não classifica preloader/LK nem preserva evidência do aparelho,
  `E_QEMU_KIND_GATE`), `human_ok`/`hw_log` só Y5
  (`E_HUMAN_KIND_GATE`/`E_HW_KIND_GATE`).
- **Uma prova, um contrato**: reutilizar evidência é `E_EVIDENCE_REUSE`;
  duplicar ref é `E_DUP_EVIDENCE_REF`.
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`; claim de
  HW/recuperação na note/ref é `E_HW_CLAIM`.
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita (`fastboot flash/boot/erase/set_active`,
  `dd if=`, mkfs, mtkclient, `reboot recovery`, `slot_suffix`…) é
  `E_WRITE_TOKEN`; ref com IP, caminho home ou segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo/malformado): tipo errado — inclusive `"1"`
  string e bool onde vai int —, chave extra/ausente, schema/lane/target/
  `chain_order`/`prior_layers` divergentes, `flashable`/`authorizes` ≠
  false, sem `STOP_BEFORE_FLASH`, `hw_proof` ≠ 0, tabela de decisão ou
  retry fora das regras acima, critério `satisfied=true` sem evidência
  suficiente/forte (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`), evidência
  desconhecida/duplicada/reutilizada, critério aberto com evidência
  (`E_OPEN_WITH_EVIDENCE`), dependências/matriz adulteradas
  (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`, inclusive bloqueio presente com claimed pass).
- **Fail honesto** (estado real consistente): `F_CRITERION_OPEN` +
  `F_BLOCKER_PRESENT`. É o `manifest.current.json`:
  `FAIL errors=0 fails=46` = 23 critérios abertos + 23 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), 23 evidências inventadas. PASS =
  consistência interna; `flashable=false`, `authorizes=false`,
  `hw_proof=0`, `STOP_BEFORE_FLASH` e retry-zero no current valem igual.

## Uso

```sh
python3 -B lab/swarm/w4-73-boot4/boot4.py \
  lab/swarm/w4-73-boot4/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w4-73-boot4/boot4.py \
  lab/swarm/w4-73-boot4/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w4_73_boot4 -v
```

48 fixtures negativas em `lab/swarm/w4-73-boot4/fixtures/` (delta sobre
example/current com código esperado): invariantes, schema string/bool,
prior/chain adulterados, ação proibida/decisão não-canônica/assinatura
duplicada/tabela vazia, retry determinístico/desconhecido/sem-preservar/
teto/bool, backoff qtd/ordem/teto/zero/soma/total/bool, claimed pass
aberto/com bloqueio, qemu/bench/human/hw fora do gate, evidência
desconhecida/duplicada/reutilizada/fraca, matriz/deps adulterados,
bloqueio/critério inventados, sha inválido, token de escrita, ref
privada, human não-sintético, claim de HW, chave extra, satisfied sem
evidência, aberto com evidência. Testes ainda cobrem cascata Y1→todos,
retry-zero do current, tabela só-parar, unicidade das 23 evidências e
RCs da CLI (0/1/2).

## Próximos passos (sem flash)

Fechar no papel o mapa assinatura→estágio a partir das assinaturas de w3
(Y1) e o formato do pacote de handoff de escalação (Y5) antes de qualquer
sonda; watchdog/power-state do safe-state (Y4) precisam de fonte
primária, não de chute. `max_attempts` continua 0 até Y1–Y2 fecharem —
orçamento de retry não substitui classificação nem preservação.
