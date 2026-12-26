# w1-73-boot — matriz gate × evidência do boot 7.3

Lane densa 7.3 (rodin/MT6899), **NÃO-FLASHABLE, HW0, `authorizes=false`,
`STOP_BEFORE_FLASH`**. Fundação da onda 1 no repo 7.3: define os gates
G0–G5, os critérios de cada um, a força mínima de evidência que fecha cada
critério e um checker fail-closed que recomputa a matriz em vez de confiar
nela. Herda o estado das lanes boot anteriores (boot8/boot10): G0–G5 FAIL,
método de carga LK desconhecido, série 0105–0118 só recibo / 0119–0122
blocked. Nenhum gate passa; este documento não propõe flash, reboot nem
escrita em UFS.

## Gates, dependências e critérios

Ordem topológica de derivação: G1 → G3 → G2 → G0 → G4 → G5. Gate só deriva
`pass` com todos os critérios satisfeitos com evidência adequada, zero
bloqueios e dependências `pass` (cascata: G1 aberto derruba todos).

| gate | depende | critérios (kind mínimo × qtd) | bloqueios hoje |
|---|---|---|---|
| G0 autorização | G2 | C-G0-OK `human_ok`, C-G0-WINDOW `human_ok`, C-G0-SCOPE `paper_audit` | 2 |
| G1 série/build | — | C-G1-SERIES `paper_audit`, C-G1-APPLY `static_check`, C-G1-BUILD `static_check`×2, C-G1-CHECKPATCH `static_check` | 3 |
| G2 imagem+LK | G1, G3 | C-G2-IMAGE, C-G2-INITRAMFS, C-G2-AVB `static_check`; C-G2-LK-LOAD `bench_ro` | 7 (5 de LK) |
| G3 DT referência | G1 | C-G3-DTB `static_check`, C-G3-DIFF `paper_audit`, C-G3-HANDOFF `bench_ro` | 2 |
| G4 bancada | G0, G2, G3 | C-G4-SERIAL, C-G4-BENCH, C-G4-REHEARSAL `bench_ro` | 3 |
| G5 flips | G0–G4 | C-G5-BLOCK-PLAN `paper_audit`, C-G5-FLIP-OK `human_ok`, C-G5-ROLLBACK `paper_audit` | 2 |

Total: 20 critérios, 19 bloqueios canônicos (`B-G*` no checker; bloqueio
fora do catálogo é erro, não opinião).

## Escada de força da evidência

`doc` 1 < `paper_audit` 2 < `static_check` 3 < `qemu` 4 < `bench_ro` 5 <
`hw_log` 6 < `human_ok` 7.

- **QEMU abaixo de bancada de propósito**: emulação sem DTB rodin não prova
  carga LK nem handoff de DT — `qemu` em critério `bench_ro` é
  `E_EVIDENCE_WEAK` (fixture neg-08).
- **`human_ok` só em G0/G5** (`E_HUMAN_KIND_GATE`) e **`hw_log` só em G4**
  (`E_HW_KIND_GATE`): OK humano não fecha build, log de HW não fecha DT.
- **Esta lane nunca registra OK humano nem log de HW reais**: presença
  não-sintética é `E_HUMAN_OK_UNVERIFIED`/`E_HW_LOG_UNVERIFIED`. O OK do
  Deivison vive fora do manifesto; HW segue 0.
- Evidência fora de `doc` exige `sha256` hex de 64; `doc` não carrega sha.
  Ref com token de escrita (`fastboot flash/boot/erase`, `dd if=`, mkfs,
  mtkclient, `reboot recovery`…) é `E_WRITE_TOKEN`; ref com IP, caminho
  home ou segredo é `E_PRIVATE`.

## Fail-closed: erro ≠ fail honesto

- **Erro** (manifesto mentindo ou malformado): tipo errado — inclusive
  `"false"` string e bool onde vai int —, chave extra/ausente, schema/lane/
  target divergentes, `flashable`/`authorizes` ≠ false, sem
  `STOP_BEFORE_FLASH`, `hw_proof` ≠ 0, critério `satisfied=true` sem
  evidência suficiente/forte (`E_EVIDENCE_COUNT`/`E_EVIDENCE_WEAK`),
  evidência desconhecida/duplicada, dependências ou matriz adulteradas
  (`E_DEPS`/`E_MATRIX`, recomputadas), `claimed` ≠ derivado
  (`E_CLAIMED_MISMATCH`).
- **Fail honesto** (estado real, manifesto consistente): `F_CRITERION_OPEN`
  e `F_BLOCKER_PRESENT`. É o `manifest.current.json`: `FAIL errors=0
  fails=39` = 20 critérios abertos + 19 bloqueios.
- **PASS** só no `manifest.example.json` sintético
  (`SYNTHETIC_NOT_AUTHORIZATION`), que exercita o caminho completo com
  evidência inventada. PASS = consistência interna; `flashable=false`,
  `authorizes=false`, `hw_proof=0` e `STOP_BEFORE_FLASH` valem igual.

## Uso

```sh
python3 -B lab/swarm/w1-73-boot/boot.py \
  lab/swarm/w1-73-boot/manifest.current.json   # FAIL rc=1 (estado real)
python3 -B lab/swarm/w1-73-boot/boot.py \
  lab/swarm/w1-73-boot/manifest.example.json   # PASS rc=0 (sintético)
python3 -B -m unittest tests.test_swarm_w1_73_boot -v
```

22 fixtures negativas em `lab/swarm/w1-73-boot/fixtures/` (delta sobre o
example com código esperado): invariantes, schema string/bool, claimed
pass com critério aberto ou bloqueio presente, QEMU fechando LK, human_ok
fora de G0/G5, evidência desconhecida/duplicada/insuficiente, matriz e
deps adulteradas, bloqueio/critério inventados, sha inválido, token de
escrita, human_ok não-sintético, chave extra. Testes ainda cobrem cascata
de dependências, ref privada, hw_log não-sintético e RCs da CLI (0/1/2).

## Próximos passos (sem flash)

Fechar G1/G3 offline primeiro (série com hash, apply/build/checkpatch,
DTB compilado e diff auditado), depois sondas read-only para os 5 bloqueios
de LK do G2. G0/G5 continuam dependendo de OK humano nomeado — nenhuma
evidência desta matriz substitui isso.
