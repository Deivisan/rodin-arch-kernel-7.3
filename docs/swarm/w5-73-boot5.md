# w5-73-boot5 — proveniência e coerência cruzada de artefatos do boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Quinta camada, sem repetir as anteriores:
`w1-73-boot` diz *se* pode avançar (gates G0–G5), `w2-73-boot2` diz *o que*
cada estágio entrega (handoff H0–H5), `w3-73-boot3` diz *quando* cada
transição falha (X1–X5/X0, timing), `w4-73-boot4` diz *o que fazer depois
da falha* (Y1–Y5/Y0, só parar); aqui é **se os artefatos pertencem ao
mesmo bundle**: inventário canônico, geração única, bindings entre pares
e fingerprint recomputados. `prior_layers` amarra as quatro camadas
anteriores e adulterar é `E_PRIOR_LAYERS`. Nenhum gate passa hoje; este
documento não propõe escrita em partição, troca de slot nem reboot.

Por que esta camada existe: o modo de falha clássico de bundle montado à
mão é a **mistura stale** — kernel novo com DTB da geração anterior,
initramfs velho, vbmeta descrevendo outra imagem. Cada artefato isolado
"parece certo" e os gates de w1/w2 não enxergam o desencontro entre eles.
Aqui desencontro é erro recomputado, não opinião.

## Gates, dependências e critérios

Ordem (`chain_order`, adulterar é `E_CHAIN_ORDER`):
Z1 → Z2 → Z3 → Z4 → Z5 → Z0. Gate só deriva `pass` com todos os critérios
satisfeitos com evidência adequada, zero bloqueios e dependências `pass`
(cascata: Z1 aberto derruba Z2–Z5 e Z0).

| gate | depende | critérios (kind mínimo) | bloqueios |
|---|---|---|---|
| Z1 inventário | — | C-Z1-ARTIFACT-SET, C-Z1-NO-ORPHAN `static_check`; C-Z1-GENERATION-SCHEME, C-Z1-ABSENT-DEFAULT `paper_audit` | 4 |
| Z2 bindings | Z1 | C-Z2-KERNEL-DTB `static_check`×2; C-Z2-KERNEL-INITRAMFS `static_check`; C-Z2-DTB-DTBO, C-Z2-CMDLINE-ROOT, C-Z2-CONFIG-DTB `paper_audit` | 5 |
| Z3 vbmeta | Z2 | C-Z3-VBMETA-DESCRIPTORS, C-Z3-HASH-DESCRIPTOR `static_check`; C-Z3-ROLLBACK-INDEX, C-Z3-KEY-REFERENCE `paper_audit` | 4 |
| Z4 reprodutibilidade | Z3 | C-Z4-INPUT-PINS `static_check`; C-Z4-REPRODUCIBLE `qemu`; C-Z4-BUILD-RECIPE, C-Z4-SBOM `paper_audit` | 4 |
| Z5 auditoria | Z4 | C-Z5-BUNDLE-AUDIT `bench_ro`; C-Z5-STALE-MIX-DRILL `qemu`; C-Z5-HANDOFF `paper_audit`; C-Z5-OK `human_ok` | 4 |
| Z0 denylist | Z1–Z5 | C-Z0-KEY-MATERIAL-DENYLIST, C-Z0-STALE-ARTIFACT-DENYLIST `static_check`; C-Z0-UNBOUND-BUNDLE-DENYLIST `paper_audit` | 3 |

Total: 24 critérios, 24 bloqueios canônicos (`B-Z*`; fora do catálogo é
erro, não opinião). Kernel↔DTB exige **duas** evidências `static_check`
independentes (neg-31) — é o binding que a mistura stale quebra primeiro.

## Inventário, geração e fingerprint: tudo recomputado

`artifact_registry` é o inventário canônico em ordem fixa
(`kernel_image, dtb, dtbo, initramfs, vbmeta, cmdline, kernel_config,
rootfs_id`); renomear, reordenar ou duplicar é
`E_ARTIFACT_SET`/`E_ARTIFACT_DUP`. Cada artefato declara `present`,
`generation` e `sha256`, e o checker impõe fail-closed:

- presente exige `generation ≥ 1` e sha256 hex de 64
  (`E_ARTIFACT_GENERATION`/`E_ARTIFACT_SHA`); `present` string/bool-int
  errado é `E_ARTIFACT_TYPE`/`E_ARTIFACT_GENERATION` (bool não é int);
- ausente exige `generation = 0` e sha vazio — resíduo de geração
  anterior em artefato ausente é `E_ARTIFACT_ABSENT_DIRTY`;
- **geração única**: presentes com gerações distintas são mistura stale,
  `E_ARTIFACT_STALE_MIX` (neg-15) — não existe bundle "quase coerente";
- `bundle_fingerprint` é recomputado (sha256 sobre `id=sha` dos presentes
  em ordem canônica; vazio se nenhum presente): declarado divergente é
  `E_BUNDLE_FINGERPRINT` (neg-16/17). Trocar um sha sem atualizar o
  fingerprint denuncia a troca; atualizar os dois sem os bindings, não.

`binding_table` declara 8 pares canônicos (kernel↔dtb, kernel↔initramfs,
dtb↔dtbo, kernel↔vbmeta, initramfs↔vbmeta, cmdline↔rootfs_id,
kernel↔kernel_config, dtb↔cmdline). Status só deriva `bound` com os dois
presentes, mesma geração e sha válido; declarado divergente é
`E_BINDING_STATUS`, par inventado `E_BINDING_TABLE`, status fora de
{bound, unbound} `E_BINDING_STATUS_VALUE`. Hoje
(`manifest.current.json`) nenhum artefato está presente: 8 bindings
`unbound`, fingerprint vazio — o estado honesto é "bundle nenhum", não
"bundle presumido".

Z3 trata de vbmeta só como **descritor auditável** (hash descriptor,
rollback index, referência de chave): material de chave nunca entra no
manifesto — Z0 denylista isso e ref com segredo é `E_PRIVATE`.

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **Kind forte só onde prova**: `bench_ro` só Z5 (leitura RO do bundle em
  bancada, `E_BENCH_KIND_GATE`), `qemu` só Z4/Z5 (rebuild reproduzível e
  drill de mistura stale offline; emulação não prova binding com o LK,
  `E_QEMU_KIND_GATE`), `human_ok`/`hw_log` só Z5
  (`E_HUMAN_KIND_GATE`/`E_HW_KIND_GATE`).
- **Uma prova, um contrato**: reutilizar evidência é `E_EVIDENCE_REUSE`;
  duplicar ref é `E_DUP_EVIDENCE_REF`.
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`; claim de
  bundle validado no aparelho na note/ref é `E_HW_CLAIM`.
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita é `E_WRITE_TOKEN`; ref com IP, caminho home ou
  segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo/malformado): tipo errado — inclusive
  `"1"`/`"false"` string e bool onde vai int —, chave extra/ausente,
  schema/lane/target/`chain_order`/`prior_layers` divergentes,
  `flashable`/`authorizes` ≠ false, sem `STOP_BEFORE_FLASH`, `hw_proof`
  ≠ 0, inventário/bindings/fingerprint fora das regras acima, critério
  `satisfied=true` sem evidência suficiente/forte
  (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`), evidência
  desconhecida/duplicada/reutilizada, critério aberto com evidência
  (`E_OPEN_WITH_EVIDENCE`), dependências/matriz adulteradas
  (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`, inclusive bloqueio presente com claimed pass).
- **Fail honesto** (estado real consistente): `F_CRITERION_OPEN` +
  `F_BLOCKER_PRESENT`. É o `manifest.current.json`:
  `FAIL errors=0 fails=48` = 24 critérios abertos + 24 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), bundle inventado de geração 1 com 25
  evidências. PASS = consistência interna; `flashable=false`,
  `authorizes=false`, `hw_proof=0` e `STOP_BEFORE_FLASH` valem igual.

## Uso

```sh
python3 -B lab/swarm/w5-73-boot5/boot5_checker.py \
  lab/swarm/w5-73-boot5/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w5-73-boot5/boot5_checker.py \
  lab/swarm/w5-73-boot5/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w5_73_boot5 -v
```

Módulos prefixados únicos: `boot5_catalog.py` (gates, bloqueios,
inventário, bindings) e `boot5_checker.py` (checker + CLI, stdlib).

45 fixtures negativas em `lab/swarm/w5-73-boot5/fixtures/` (delta sobre
example/current com código esperado): invariantes, schema string/bool,
prior/chain adulterados, artefato renomeado/presente-sem-sha/
ausente-sujo/geração bool/negativa/`present` string, mistura stale,
fingerprint adulterado/inventado, binding status/par/valor/chave,
claimed pass aberto, qemu/bench/human/hw fora do gate, evidência
desconhecida/duplicada/reutilizada/insuficiente/fraca, matriz/deps
adulterados, bloqueio/critério inventados, sha inválido, token de
escrita, ref privada, human não-sintético, claim de HW, chave extra,
satisfied sem evidência, aberto com evidência, bloqueio com claimed
pass. Testes ainda cobrem cascata Z1→todos, bundle vazio do current,
geração única + fingerprint do example, mistura stale derrubando
bindings, unicidade das 25 evidências, módulos prefixados e RCs da CLI
(0/1/2).

## Próximos passos (sem escrita)

Definir offline o esquema de geração (quem incrementa, quando um artefato
"muda de geração") e a receita de build pinada de Z4 antes de qualquer
artefato real entrar no inventário; descritores vbmeta de Z3 precisam de
fonte primária do formato, não de chute. `present` continua false para
todos até Z1–Z2 fecharem no papel — fingerprint de bundle nenhum é vazio
de propósito.
