# w6-73-boot6 — mapa de memória e orçamento de regiões do boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Sexta camada, sem repetir as anteriores:
`w1-73-boot` diz *se* pode avançar (gates G0–G5), `w2-73-boot2` diz *o que*
cada estágio entrega (handoff H0–H5), `w3-73-boot3` diz *quando* cada
transição falha (X1–X5/X0, timing), `w4-73-boot4` diz *o que fazer depois
da falha* (Y1–Y5/Y0, só parar), `w5-73-boot5` diz *se os artefatos
pertencem ao mesmo bundle* (Z1–Z5/Z0, proveniência); aqui é **onde cada
coisa caberia**: regiões canônicas com dono, intervalos sem overlap,
alinhamento, guard gap, tetos de tamanho e totais recomputados.
`prior_layers` amarra as cinco camadas anteriores e adulterar é
`E_PRIOR_LAYERS`. Nenhum gate passa hoje; este documento não propõe
escrita em partição, troca de slot nem reboot.

Por que esta camada existe: artefato coerente (w5) e handoff contratado
(w2) ainda podem **não caber** — DTB carregado por cima da janela do LK,
initramfs invadindo o carveout de framebuffer, ramoops dentro da região
segura. Overlap não aparece em hash nem em assinatura de falha; aparece
como corrupção silenciosa. Aqui geometria é erro recomputado, não opinião.

**Offsets são proposta abstrata, não o mapa do aparelho.** Valores em KiB
a partir de base zero, só para o modelo fechar; o mapa real do MT6899
segue desconhecido e reivindicá-lo na note/ref é `E_HW_CLAIM`.

## Gates, dependências e critérios

Ordem (`chain_order`, adulterar é `E_CHAIN_ORDER`):
R1 → R2 → R3 → R4 → R5 → R0. Gate só deriva `pass` com todos os critérios
satisfeitos com evidência adequada, zero bloqueios e dependências `pass`
(cascata: R1 aberto derruba R2–R5 e R0).

| gate | depende | critérios (kind mínimo) | bloqueios |
|---|---|---|---|
| R1 inventário | — | C-R1-REGION-SET, C-R1-NO-ORPHAN-REGION `static_check`; C-R1-OWNER-MAP, C-R1-UNMAPPED-DEFAULT `paper_audit` | 4 |
| R2 geometria | R1 | C-R2-NO-OVERLAP `static_check`×2; C-R2-ALIGNMENT `static_check`; C-R2-GUARD-GAP, C-R2-LAYOUT-ORDER `paper_audit` | 4 |
| R3 orçamento | R2 | C-R3-SIZE-CAPS, C-R3-TOTAL-BUDGET `static_check`; C-R3-HEADROOM `paper_audit`; C-R3-GROWTH-MARGIN `qemu` | 4 |
| R4 proteção | R3 | C-R4-RESERVED-RO, C-R4-WRITE-SURFACE `static_check`; C-R4-SECURE-CARVEOUT, C-R4-RAMOOPS-ISOLATION `paper_audit` | 4 |
| R5 auditoria | R4 | C-R5-MAP-AUDIT `bench_ro`; C-R5-OVERLAP-DRILL `qemu`; C-R5-HANDOFF `paper_audit`; C-R5-OK `human_ok` | 4 |
| R0 denylist | R1–R5 | C-R0-OVERLAP-DENYLIST, C-R0-WRITABLE-RESERVED-DENYLIST `static_check`; C-R0-UNMAPPED-CLAIM-DENYLIST `paper_audit` | 3 |

Total: 23 critérios, 23 bloqueios canônicos (`B-R*`; fora do catálogo é
erro, não opinião). No-overlap exige **duas** evidências `static_check`
independentes (neg-35) — é a propriedade que, se errada, corrompe sem
deixar assinatura distinguível (w3).

## Regiões, geometria e totais: tudo recomputado

`region_registry` é o inventário canônico em ordem de layout proposto
(`preloader_reserved, lk_window, dtb_window, kernel_window,
initramfs_window, framebuffer_carveout, ramoops_reserved,
secure_carveout`); renomear, reordenar ou duplicar é
`E_REGION_SET`/`E_REGION_DUP`. Cada região declara `mapped`,
`offset_kib`, `size_kib`, `align_kib`, `owner` e `writable_pre_kernel`,
e o checker impõe fail-closed:

- dono divergente do canônico é `E_REGION_OWNER` (neg-22) — região sem
  dono conhecido é região órfã, e órfã ninguém protege;
- mapeada exige `offset ≥ 0`, `size > 0` (`E_REGION_GEOMETRY`, inclusive
  bool no lugar de int, neg-12/13/14), `align` ∈ {4, 64, 1024, 4096} KiB
  com `offset % align = 0` (`E_REGION_ALIGN`, neg-16/24) e
  `size` ≤ teto da região (`E_REGION_SIZE_CAP`, neg-19);
- não-mapeada exige offset/size/align zerados e não-writable — resíduo de
  layout anterior em região ausente é `E_REGION_UNMAPPED_DIRTY` (neg-11);
- **overlap**: intervalos `[offset, offset+size)` de mapeadas que se
  cruzam são `E_REGION_OVERLAP` (neg-15); encostar sem folga também não
  passa: gap entre vizinhas < 64 KiB é `E_REGION_GUARD` (neg-17), porque
  crescimento de um lado não pode virar invasão do outro;
- **ordem de layout**: offsets estritamente crescentes na ordem canônica,
  senão `E_REGION_ORDER` (neg-18) — layout fora de ordem é onde o olho
  humano deixa de enxergar o overlap;
- **superfície de escrita**: só `kernel_window`, `initramfs_window` e
  `framebuffer_carveout` podem declarar `writable_pre_kernel`; reservada,
  secure, ramoops e janelas de carga (lk/dtb) writable é
  `E_REGION_WRITABLE` (neg-23);
- `region_totals` (`mapped_count`, `total_kib`, `span_kib`) é recomputado
  dos intervalos; declarado divergente é `E_REGION_TOTALS` (neg-20/21) e
  soma acima do teto abstrato do modelo (524288 KiB) é
  `E_REGION_TOTAL_CAP`. Trocar um tamanho sem atualizar os totais denuncia
  a troca; atualizar os dois sem respeitar overlap/guard, não.

Hoje (`manifest.current.json`) nenhuma região está mapeada: totais
zerados — o estado honesto é "mapa nenhum", não "mapa presumido". O
layout sintético do example soma 260096 KiB em span de 267264 KiB, com
guard ≥ 1024 KiB entre vizinhas.

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **Kind forte só onde prova**: `bench_ro` só R5 (leitura RO do mapa em
  bancada, `E_BENCH_KIND_GATE`), `qemu` só R3/R5 (modelo de margem de
  crescimento e drill de overlap offline; emulação não prova o mapa do
  aparelho, `E_QEMU_KIND_GATE`), `human_ok`/`hw_log` só R5
  (`E_HUMAN_KIND_GATE`/`E_HW_KIND_GATE`).
- **Uma prova, um contrato**: reutilizar evidência é `E_EVIDENCE_REUSE`;
  duplicar ref é `E_DUP_EVIDENCE_REF`.
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`; claim de
  mapa real do aparelho na note/ref é `E_HW_CLAIM`.
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita é `E_WRITE_TOKEN`; ref com IP, caminho home ou
  segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo/malformado): tipo errado — inclusive
  `"1"`/`"false"` string e bool onde vai int —, chave extra/ausente,
  schema/lane/target/`chain_order`/`prior_layers` divergentes, `flashable`/
  `authorizes` ≠ false, sem `STOP_BEFORE_FLASH`, `hw_proof` ≠ 0,
  regiões/geometria/totais fora das regras acima, critério
  `satisfied=true` sem evidência suficiente/forte
  (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`), evidência
  desconhecida/duplicada/reutilizada, critério aberto com evidência
  (`E_OPEN_WITH_EVIDENCE`), dependências/matriz adulteradas
  (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`, inclusive bloqueio presente com claimed pass).
- **Fail honesto** (estado real consistente): `F_CRITERION_OPEN` +
  `F_BLOCKER_PRESENT`. É o `manifest.current.json`:
  `FAIL errors=0 fails=46` = 23 critérios abertos + 23 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), layout abstrato inventado com 24
  evidências. PASS = consistência interna; `flashable=false`,
  `authorizes=false`, `hw_proof=0` e `STOP_BEFORE_FLASH` valem igual.

## Uso

```sh
python3 -B lab/swarm/w6-73-boot6/boot6_checker.py \
  lab/swarm/w6-73-boot6/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w6-73-boot6/boot6_checker.py \
  lab/swarm/w6-73-boot6/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w6_73_boot6 -v
```

Módulos prefixados únicos: `boot6_catalog.py` (gates, bloqueios, regiões,
donos e tetos) e `boot6_checker.py` (checker + CLI, stdlib).

48 fixtures negativas em `lab/swarm/w6-73-boot6/fixtures/` (delta sobre
example/current com código esperado): invariantes, schema string/bool,
prior/chain adulterados, região renomeada/mapeada-tamanho-zero/
não-mapeada-suja/offset bool/negativo/`mapped` string, overlap,
alinhamento, guard-gap zero, ordem invertida, teto de tamanho, totais e
span adulterados, dono errado, secure writable, align não permitido,
chaves extras, claimed pass aberto, qemu/bench/human/hw fora do gate,
evidência desconhecida/duplicada/reutilizada/insuficiente/fraca,
matriz/deps adulterados, bloqueio/critério inventados, sha inválido,
token de escrita, ref privada, human não-sintético, claim de mapa real,
satisfied sem evidência, aberto com evidência. Testes ainda cobrem
cascata R1→todos, mapa vazio do current, geometria/totais do example,
overlap/guard/totais/reservada-writable isolados, unicidade das 24
evidências, módulos prefixados e RCs da CLI (0/1/2).

## Próximos passos (sem escrita)

Levantar de fonte primária (DTS/headers vendor) quais regiões reservadas
existem de fato e quem é o dono de cada uma (R1/R4) antes de qualquer
offset real entrar no registro; tetos de tamanho de R3 precisam dos
tamanhos medidos dos artefatos de w5, não de chute. `mapped` continua
false para todas até R1–R2 fecharem no papel — totais de mapa nenhum são
zerados de propósito.
