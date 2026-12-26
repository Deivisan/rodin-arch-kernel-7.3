# w1-73-therm — LVTS: gate de proveniência e coleta somente-leitura (7.3)

Owns: `lab/swarm/w1-73-therm/**`, este doc,
`tests/test_swarm_w1_73_therm.py`.
**NAO-FLASHABLE, HW0, `authorizes_flip=false` sempre** (inclusive em
PASS estrutural). Zero flash/reboot/UFS/GPT/DL0, zero escrita em
trip/governor/`cur_state`, zero DTS/driver novo, sem push nesta lane.

## Estado real

- LVTS (Low Voltage Temperature Sensor, MT6899/rodin) segue
  **disabled, `channel=null`** — nenhum canal foi provado em hardware.
  `lab/swarm/w1-73-therm/atual-lvts-disabled.json` reproduz esse estado:
  estruturalmente coerente, com flip-blockers `lvts_disabled` +
  `hw0_lane_never_authorizes_flip`. Coerência ≠ autorização.
- Esta lane não inventa canal/trip/cooler nem copia desenho sintético
  para DTS. O desenho da fixture 02 (canal 3, offset 1500 m°C) é
  inventado só para exercitar o checker.

## Matriz gate × evidência

| gate | exige | não prova |
|---|---|---|
| G0 identidade | `schema/kernel/device/soc` exatos (`w1-73-therm/v1`, `7.3`, `rodin`, `mt6899`) | canal/zona/cooler |
| G1 não-flashable | `flashable`/`authorizes_flip` == `False` bool estrito (`"false"`/0/1 bloqueiam) | PASS nunca autoriza flip |
| G2 estado LVTS | `disabled`/`unknown` ⇒ `channel=null`; `okay` ⇒ canal + prova de fonte confiável + `hw_validated` (fora de desenho) | desenho sintético não é mapa do rodin |
| G3 coleta RO | ops só na allowlist, `mode` ro/readonly, alvo sysfs/DT sem metacaractere/traversal/wildcard | proposta não é coleta executada |
| G4 dump DT | ≥2 sha256 iguais, `read_count` == nº de hashes | hash igual prova estabilidade, não semântica do nó |
| G5 leituras | ≥3 amostras, `temp_mc` em [-40000, 125000], `ts_ms` estritamente crescente, canal consistente | amostra sintética não valida HW |
| G6 calibração | `temp_mc == raw_mc + offset_mc` exato, offset em [-20000, 20000] com fonte+referência | offset declarado ≠ medido |
| G7 taxa | \|Δtemp/Δt\| ≤ 20 °C/s entre amostras | taxa plausível não prova que o sensor é o LVTS |

Allowlist de coleta (somente leitura): `read_sysfs_temp`,
`read_sysfs_type`, `read_hwmon_temp`, `dump_dt_lvts`,
`read_cooling_state`. Escritas térmicas (`write_trip`, `set_governor`,
`set_cur_state`, `enable_zone`, …) e qualquer op fora da allowlist
bloqueiam. Chaves desconhecidas em qualquer nível e chaves proibidas
(`serial`, `token`, `content_base64`, `command`, …) bloqueiam —
fail-closed, multi-erro, sem fail-fast.

Fontes de prova aceitas: `dts_node`, `vendor_dt_dump`, `hw_readback`,
`datasheet`; `synthetic_fixture` só dentro de `desenho_sintetico`
declarado. Mock/blog/alias de outro SoC não provam canal.

## Checker, fixtures e testes

- `lab/swarm/w1-73-therm/checker.py <bundle.json>` — imprime JSON com
  `structural_ok`, `blockers[]`, `flip_blockers[]`,
  `authorizes_flip=false`; exit 0 só estrutural, 1 bloqueado,
  2 entrada ilegível (fail-closed). Constantes em `matrix.py`.
- **21 fixtures** (≥12 exigidas) em `lab/swarm/w1-73-therm/fixtures/`:
  atual disabled/null, desenho sintético completo, flashable
  true/`"false"`, authorizes_flip=1, canal inventado sem HW, disabled
  com canal, write_trip, set_cur_state, traversal/metacaractere,
  hash DT divergente, leitura única, leitura fora de faixa, ts
  não-monotônico + bool, temp≠raw+offset, taxa implausível, chave
  proibida/desconhecida, SoC/kernel errados, bundle vazio multi-erro,
  mode rw e canal de leitura divergente. Cada uma declara
  `expect.structural_ok`, `blockers_contains`,
  `flip_blockers_contains` e `authorizes_flip=false`.
- Testes: `tests/test_swarm_w1_73_therm.py` (unittest; subTest por
  fixture + CLI exit 0/1/2 + invariantes do atual/doc + lixo).

## O que falta para sair do disabled (próximas lanes, com HW)

1. Coleta somente-leitura aprovada no rodin real (dump DT vendor /
   sysfs) com leitura dupla e hash — lane própria, sem escrita.
2. Amostras reais idle/carga conferidas contra sensor conhecido,
   calibração medida (não declarada).
3. Só então propor zona/cooler/trip em DTS, com OK explícito do
   Deivison para qualquer flash/reboot. Até lá: disabled, null, HW0.
