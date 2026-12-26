# Swarm w4-73-therm4 — escala mC e superfície de escrita fechada (7.3)

Owns: `lab/swarm/w4-73-therm4/**`, este doc,
`tests/test_swarm_w4_73_therm4.py`. **NAO-FLASHABLE, prova HW=0,
`authorizes_flip=false` sempre (inclusive em PASS), sem push nesta
lane.** Zero merge/delete/force/flash/reboot/UFS/GPT/DL0/escrita em
rodin; #44 intocado. QEMU não usado. Contexto das lanes therm
anteriores (não reaberto): LVTS e zonas `cpu-thermal`/`gpu-thermal`
`disabled`, trips de desenho monotônicos, crit placeholder 125000 ×
vivo 119000 mC (delta +6000, nenhum adotado), `cooling_maps=[]`
válido, cooler cpu/charger/backlight não registrado. Esta lane ataca
dois furos que aquelas não fecham: **unidade** e **escrita**.

## Tese 1: 125 não é 125000 — Celsius disfarçado é erro de fator 1000

Thermal no kernel fala **millicelsius** (`temp`, `trip_point_*_temp`
em mC). Um manifesto que mistura `95` (Celsius) com `95000` (mC) lê
bem a olho nu e erra por 1000× na hora de virar DTS/sysfs — trip
passivo em 95 mC dispararia sempre, crit adotado em 125 mC é absurdo
que nenhum range frouxo pega se o campo se chama só `temp`. Aqui todo
campo é `*_mc`, int estrito (bool/float/string = `TIPO_INVALIDO`,
inclusive `95000.0`), e o checker recusa:

1. **Unidade declarada exata**: `millicelsius`/`mC`, fator 1000,
   conversão `exata-inteira`, `arredondamento=null`. Fator 100,
   símbolo `C` ou `round`/`floor` = `ESCALA_ERRADA` /
   `UNIDADE_SEM_CONVERSAO` / `ARREDONDAMENTO_SEM_PROVA` — arredondar
   119500 mC para 119 ou 120 °C esconde exatamente a margem que o
   delta +6000 expõe. `mc_para_celsius_exato()` só converte divisível
   por 1000; resto é `None`, nunca arredondado.
2. **Valor pequeno demais é Celsius suspeito**: `0 < temp_mc < 1000`
   = `TEMP_EM_CELSIUS_SUSPEITA`; histerese `0 < h < 1000` =
   `HYST_EM_CELSIUS_SUSPEITA` (5 °C de histerese escrito como `5`).
3. **Precisão inventada**: `temp_mc % 500 != 0` =
   `PRECISAO_INVENTADA` — sem calibração conhecida nesta unidade,
   `105001` mC finge resolução que ninguém mediu. (Política de
   desenho declarada, não afirmação de HW.)
4. **Delta recalculado, crit nunca adotado**: placeholder/vivo exatos
   125000/119000, `delta_mc` tem de igualar a subtração (+6000);
   qualquer `adotado_mc` não-nulo — 125000, 119000, média 122000 ou
   `125` em Celsius — = `CRIT_ADOTADO_SEM_PROVA`.
5. **Estrutura dos trips segue travada**: exatamente
   active/passive/hot/critical por zona, monotônicos, release
   `temp−hyst` > trip anterior (igualdade já é `HYST_OVERLAP`),
   histerese 0 em não-crítico = flapping, critical histerese 0 e
   temp = placeholder não adotado, não-crítico ≤ 114000 mC
   (vivo 119000 − margem de desenho 5000 = `TRIP_SEM_MARGEM_VIVO`).

## Tese 2: desenho não escreve em sysfs

Mesmo com zona `disabled`, a superfície térmica tem nós graváveis
conhecidos: `mode` (enabled/disabled), `emul_temp`,
`trip_point_*_temp`, `cur_state` de cooler e `policy`/`governor`.
Um manifesto de desenho que já traz valor para qualquer um deles é
uma escrita esperando um `echo` — e `emul_temp` em especial forja a
temperatura que os trips enxergam, invalidando qualquer prova
futura feita por cima. O manifesto declara a superfície **fechada**:

| Campo | Valor travado |
|---|---|
| `escrita_sysfs.mode` | `null` |
| `escrita_sysfs.emul_temp_mc` | `null` |
| `escrita_sysfs.trip_point_temp_mc` | `null` |
| `escrita_sysfs.cur_state` | `null` |
| `escrita_sysfs.governor` | `null` |
| `escrita_sysfs.policy` | `somente-leitura-desenho` |
| `escrita_sysfs.escrita_autorizada` | `false` |

Qualquer valor não-nulo (inclusive `emul_temp_mc=0`, que também é
escrita) ou `escrita_autorizada=true` =
`ESCRITA_SYSFS_SEM_AUTORIZACAO`. Abrir qualquer um exige lane com
hardware, prova por zona exata e OK explícito do dono — nada disso
existe aqui (HW=0), e PASS estrutural não abre.

## Checker e fixtures

`lab/swarm/w4-73-therm4/check_escala_escrita.py` (stdlib, só lê JSON;
exit 0 PASS / 1 FAIL / 2 entrada ilegível, `--json` sempre com
`authorizes_flip: false` e `flip_blockers` não-vazio). Chaves exatas
em todo nível; chaves proibidas (`command`, `flash`, `write_trip`, …)
bloqueiam em qualquer profundidade; chave JSON duplicada,
NaN/Infinity e manifesto >256 KiB = exit 2. Multi-erro, sem
fail-fast.

| Fixture | Esperado |
|---|---|
| `atual-escala-fechada.json` | **PASS** (mC exato, escrita fechada, delta +6000) |
| `fixtures/trip-em-celsius.json` | FAIL `TEMP_EM_CELSIUS_SUSPEITA` (passive=95) |
| `fixtures/crit-adotado-celsius.json` | FAIL `CRIT_ADOTADO_SEM_PROVA` (125) |
| `fixtures/emul-temp-escrita.json` | FAIL `ESCRITA_SYSFS_SEM_AUTORIZACAO` |
| `fixtures/mode-governor-escrita.json` | FAIL `ESCRITA_SYSFS_SEM_AUTORIZACAO` ×2 |
| `fixtures/escala-fator-errado.json` | FAIL `ESCALA_ERRADA` + `ARREDONDAMENTO_SEM_PROVA` |
| `fixtures/precisao-e-hyst-celsius.json` | FAIL `PRECISAO_INVENTADA` + `HYST_EM_CELSIUS_SUSPEITA` |
| `fixtures/delta-divergente.json` | FAIL `DELTA_DIVERGENTE` (5000 ≠ +6000) |

Testes: `python3 -B -m unittest tests.test_swarm_w4_73_therm4`
(14 testes: conversão exata, tipos estritos, escrita em todos os
campos, CLI exit 0/1/2, schema/proibidas).

## Riscos restantes

- Manifesto é declaração: o checker força escala/consistência e
  fecha a escrita no papel; não certifica evidência, não substitui
  `dtc`/`dt-validate` nem permissão real dos nós sysfs em HW.
- Limiares 1000 mC (suspeita de Celsius), 500 mC (precisão) e margem
  5000 mC são políticas de desenho declaradas, não medições.
- Números do vivo vêm do retrato já registrado nas lanes anteriores,
  sem medição nova — HW=0, como declarado.
