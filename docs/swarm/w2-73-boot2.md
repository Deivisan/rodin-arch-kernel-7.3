# w2-73-boot2 — contratos de handoff da cadeia de boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Segunda camada sobre a matriz G0–G5 da w1-73-boot:
lá os gates dizem *se* pode avançar; aqui cada estágio da cadeia tem um
contrato de entrada/saída próprio — o que ele recebe do anterior, o que
precisa entregar ao seguinte e que força de evidência fecha cada item.
Nenhum estágio passa hoje; este documento não propõe flash, reboot, troca
de slot nem escrita em UFS.

## Cadeia, dependências e critérios

Ordem da cadeia (campo `chain_order`, adulterar é `E_CHAIN_ORDER`):
H1 → H2 → H3 → H4 → H0 → H5. Estágio só deriva `pass` com todos os
critérios satisfeitos com evidência adequada, zero bloqueios e
dependências `pass` (cascata: H1 aberto derruba todos os seguintes).

| estágio | depende | critérios (kind mínimo × qtd) | bloqueios hoje |
|---|---|---|---|
| H1 imagem | — | C-H1-HEADER, C-H1-SIZE-BUDGET `static_check`; C-H1-OFFSETS `static_check`×2; C-H1-CMDLINE `paper_audit` | 4 |
| H2 LK | H1 | C-H2-LOAD-ADDR, C-H2-DTB-PTR `bench_ro`; C-H2-MEMMAP `paper_audit`; C-H2-AVB-CHAIN `static_check` | 4 |
| H3 kernel inicial | H2 | C-H3-ENTRY `static_check`, C-H3-CONSOLE `bench_ro`, C-H3-INITRAMFS-UNPACK `qemu`, C-H3-RESERVED-MEM `paper_audit` | 4 |
| H4 userspace | H3 | C-H4-ROOT-ID, C-H4-RO-MOUNT `paper_audit`; C-H4-SWITCHROOT `qemu` | 3 |
| H0 autorização | H4 | C-H0-W1-REF, C-H0-SCOPE `paper_audit`; C-H0-OK `human_ok` | 3 |
| H5 rollback/abort | H0–H4 | C-H5-ROLLBACK, C-H5-ABORT-TRIGGERS `paper_audit`; C-H5-FLIP-OK `human_ok` | 3 |

Total: 21 critérios, 21 bloqueios canônicos (`B-H*` no checker; bloqueio
fora do catálogo é erro, não opinião).

Contratos em uma linha: H1 entrega imagem com header/offsets/tamanho/
cmdline medidos; H2 prova onde o LK carrega e como entrega o DTB; H3
prova entry, console e unpack sem depender de HW; H4 identifica a raiz
e monta read-only antes de qualquer escrita; H0 amarra o escopo à matriz
da w1 e ao OK humano nomeado; H5 define rollback e gatilhos de abort
antes de qualquer flip.

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **QEMU fecha só o genérico**: unpack de initramfs e switch_root são
  `qemu` (H3/H4), mas carga LK, ponteiro de DTB e console do rodin
  exigem `bench_ro` — `qemu` ali é `E_EVIDENCE_WEAK` (fixture neg-08),
  e `qemu` fora de H3/H4 é `E_QEMU_KIND_GATE` (neg-25).
- **Kind forte só no estágio que ele prova**: `human_ok` só H0/H5
  (`E_HUMAN_KIND_GATE`), `hw_log` só H4 (`E_HW_KIND_GATE`), `bench_ro`
  só H2/H3 (`E_BENCH_KIND_GATE`, neg-26).
- **Uma prova, um contrato**: reutilizar a mesma evidência em dois
  critérios é `E_EVIDENCE_REUSE` (neg-24) — um log só não fecha a cadeia.
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`, e
  reivindicar boot de HW na note/ref é `E_HW_CLAIM` (neg-27). O OK do
  Deivison vive fora do manifesto; HW segue 0.
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita (`fastboot flash/boot/erase/set_active`,
  `dd if=`, mkfs, mtkclient, `reboot recovery`, `slot_suffix`…) é
  `E_WRITE_TOKEN`; ref com IP, caminho home ou segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo ou malformado): tipo errado — inclusive
  `"false"` string e bool onde vai int —, chave extra/ausente, schema/
  lane/target/`chain_order` divergentes, `flashable`/`authorizes` ≠
  false, sem `STOP_BEFORE_FLASH`, `hw_proof` ≠ 0, critério
  `satisfied=true` sem evidência suficiente/forte
  (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`), evidência
  desconhecida/duplicada/reutilizada, critério aberto carregando
  evidência (`E_OPEN_WITH_EVIDENCE`), dependências ou matriz
  adulteradas (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`).
- **Fail honesto** (estado real, manifesto consistente): `F_CRITERION_OPEN`
  e `F_BLOCKER_PRESENT`. É o `manifest.current.json`: `FAIL errors=0
  fails=42` = 21 critérios abertos + 21 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), que exercita a cadeia completa com
  evidência inventada. PASS = consistência interna; `flashable=false`,
  `authorizes=false`, `hw_proof=0` e `STOP_BEFORE_FLASH` valem igual.

## Uso

```sh
python3 -B lab/swarm/w2-73-boot2/boot2.py \
  lab/swarm/w2-73-boot2/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w2-73-boot2/boot2.py \
  lab/swarm/w2-73-boot2/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w2_73_boot2 -v
```

27 fixtures negativas em `lab/swarm/w2-73-boot2/fixtures/` (delta sobre o
example/current com código esperado): invariantes, schema string/bool,
claimed pass com critério aberto ou bloqueio presente, QEMU fechando LK
e fora de H3/H4, bench fora de H2/H3, human_ok fora de H0/H5 e
não-sintético, evidência desconhecida/duplicada/reutilizada/insuficiente,
matriz, deps e chain_order adulteradas, bloqueio/critério inventados, sha
inválido, token de escrita, claim de HW, chave extra. Testes ainda cobrem
cascata de dependências, ref privada, hw_log não-sintético, aberto com
evidência e RCs da CLI (0/1/2).

## Próximos passos (sem flash)

Fechar H1 offline primeiro (imagem com header/offsets/tamanho medidos e
cmdline auditada), depois sondas read-only para os 4 bloqueios de LK do
H2. H0/H5 continuam dependendo de OK humano nomeado — nenhuma evidência
desta cadeia substitui isso, e a matriz G0–G5 da w1 segue sendo a
referência de gate (C-H0-W1-REF).
