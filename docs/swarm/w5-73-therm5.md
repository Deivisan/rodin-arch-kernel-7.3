# Swarm w5-73-therm5 — `thermal_zoneN` não é identidade (7.3)

Owns: `lab/swarm/w5-73-therm5/**`, este doc,
`tests/test_swarm_w5_73_therm5.py`. **NAO-FLASHABLE, prova HW=0,
cooling-maps=0, `authorizes=false` e `authorizes_flip=false`
sempre (inclusive em PASS), sem push nesta lane.** Zero
flash/reboot/UFS/GPT/DL0, zero escrita sysfs (trip/governor/
`cur_state`/`mode`/`emul_temp`), zero DTS/driver novo, nenhum
cooler ou trip inventado.

## Eixo novo (não reabre w1–w4)

Lidos `docs/swarm/w1-73-therm.md`, `w3-73-therm3.md` e
`w4-73-therm4.md` (não há doc therm de w2 no repo): w1 cobriu
proveniência LVTS/coleta somente-leitura/calibração, w3 a
reconciliação crit offline×vivo e o gate de flip, w4 a escala
mC e a superfície de escrita fechada. Nenhuma tratou **identidade
de enumeração** — é o furo desta lane.

No subsistema thermal, `thermal_zoneN` e `cooling_deviceN` são
**índices atribuídos na ordem de registro** (probe/DT/driver),
não nomes estáveis: habilitar um sensor, mudar ordem de probe,
reenumerar após suspend ou trocar kernel pode renumerar tudo.
Um manifesto/script que grava "zona 0 = cpu" ou faz bind de
cooling-map por índice passa em revisão, funciona no boot em que
foi escrito e depois **aponta silenciosamente para outra zona**
— o pior modo de falha térmico, porque nada erra: só a zona
errada é lida/throttlada. A identidade defensável é o `type`
canônico (`cpu-thermal`, `gpu-thermal`), conferido no momento
do uso; o índice é, no máximo, um snapshot efêmero datado pela
coleta que o produziu — e aqui nem coleta houve (HW=0).

## Regras travadas pelo checker

| Regra | Valor exigido | Violação |
|---|---|---|
| Envelope | schema/kernel/device/soc/lane exatos, `nao_flashable=true`, `flashable`/`authorizes`/`authorizes_flip` false bool estrito, `hw_prova=0` int estrito | `IDENTIDADE_INVALIDA`/`AUTORIZACAO_INVALIDA`/`TIPO_INVALIDO`/`HW_PROVA_NAO_ZERO` |
| Cooling | `cooling_maps=[]`, count coerente (0), `coolers_registrados_offline=[]` | `COOLING_MAP_NAO_AUTORIZADO`/`COOLING_COUNT_DIVERGENTE`/`COOLER_SEM_PROVA` |
| Identidade | `chave="type"`, `indice_e_identidade=false`, `bind_por_indice=false`, `alias_permitido=false`, `snapshot_efemero=true` | `BIND_POR_INDICE`/`ALIAS_NAO_PERMITIDO`/`SNAPSHOT_NAO_EFEMERO` |
| Zonas | exatamente `cpu-thermal`+`gpu-thermal`, `status="disabled"`, `bind="type"` | `ZONA_AUSENTE`/`TYPE_DUPLICADO`/`ZONA_DESCONHECIDA`/`ZONA_OKAY_SEM_PROVA` |
| Type canônico | minúsculas/hífen exatos; `cpu_thermal`, caixa alta ou `thermal_zone0` não são alias aceito | `TYPE_NAO_CANONICO`/`BIND_POR_INDICE` |
| Índice snapshot | int estrito (bool/float/string falham), 0–63, sem duplicar entre zonas, `indice_estavel=false` | `TIPO_INVALIDO`/`INDICE_FORA_DE_FAIXA`/`INDICE_SNAPSHOT_DUPLICADO`/`INDICE_NAO_ESTAVEL` |
| Snapshot | `origem="offline-desenho"`, ordem de registro **não** garantida, reenumeração possível, snapshot não é prova HW | `ORDEM_NAO_GARANTIDA`/`REENUMERACAO_NEGADA`/`SNAPSHOT_NAO_E_PROVA_HW` |
| Decisão | `flip`/`enable`/`authorizes`/`authorizes_flip` todos false bool estrito | `AUTORIZACAO_INVALIDA` |

Chaves exatas em todo nível; chaves proibidas (`command`,
`flash`, `write_trip`, `cur_state`, `sysfs_path`, …) e conteúdo
proibido (URL, caminho absoluto, traversal, IP, metacaractere)
bloqueiam em qualquer profundidade. Chave JSON duplicada,
NaN/Infinity e manifesto >256 KiB = exit 2. Multi-erro, sem
fail-fast; lixo aninhado não explode. `flip_blockers` sempre
não-vazio, começando por `hw0_lane_never_authorizes_flip`.

## Checker, fixtures e testes

- `lab/swarm/w5-73-therm5/therm5_checker.py` (stdlib, só lê JSON;
  constantes em `therm5_matrix.py` — módulos únicos prefixados
  `therm5_`). Exit 0 PASS estrutural / 1 FAIL / 2 ilegível;
  saída JSON sempre com `authorizes: false`.
- `atual-identidade-por-type.json`: PASS — zonas disabled, bind
  por `type`, índices 0/1 declarados efêmeros, cooling-maps=0.
  PASS é coerência de desenho, não prova de HW nem autorização.
- **20 fixtures negativas** em `lab/swarm/w5-73-therm5/fixtures/`
  (≥12 exigidas): bind por índice (global e por zona), índice
  "estável", type duplicado/alias, zona inventada/ausente, índice
  duplicado/bool/negativo, cooler inventado, cooling-map presente,
  count divergente, `authorizes=true`, `flashable="false"`, zona
  `okay`, chave proibida, ordem garantida, `hw_prova=1`, snapshot
  vendido como prova HW.
- Testes: `python3 -B -m unittest tests.test_swarm_w5_73_therm5`
  (fixtures, mutações, CLI exit 0/1/2, invariantes do doc/lane).

## O que falta (lane com HW, fora daqui)

1. Coleta somente-leitura aprovada no rodin real listando `type`
   de cada zona/cooler no momento da coleta — índice só como
   contexto efêmero daquela coleta, nunca persistido como bind.
2. Repetir em boots/ordens distintas para provar (ou não) a
   estabilidade dos `type`s; divergência de `type` = parar.
3. Só então, com cooler registrado de verdade e OK explícito do
   Deivison, discutir cooling-map — referenciado por `type`,
   jamais por `thermal_zoneN`/`cooling_deviceN`. Até lá:
   disabled, cooling-maps=0, HW=0, `authorizes=false`.

## Riscos restantes

- Checker força consistência do manifesto; não certifica que os
  `type`s declarados existirão assim no HW — isso exige coleta.
- Teto de índice 63 é sanidade de desenho, não afirmação de HW.
- Não substitui `dtc`/`dt-validate` nem os gates w1/w3/w4.
