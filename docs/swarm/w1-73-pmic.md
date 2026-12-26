# w1-73-pmic — PMIC/reguladores: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/DL0/merge/delete/
force-push/escrita em registrador PMIC/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).

## O que é e o que não é

É um validador da *descrição* PMIC do rodin para quando a extração
real chegar: chip, barramento, endereço e rails (buck/LDO) têm de
fechar aritmeticamente ou o documento é rejeitado. **Não** afirma
nenhum chip, rail, tensão ou corrente do aparelho: a matriz canônica
(`lab/swarm/w1-73-pmic/matriz.json`) é `NAO_EXTRAIDO` com todos os
campos PMIC null e sem proveniência — null honesto. Só o SoC
`MT6899` é conhecido. As fixtures `EXTRAIDO` são sintéticas de forma
(`mt0000`/`vbuck_a`), não extração nem medição. Fonte primária
(DTS/headers vendor) ainda não inventariada nesta lane — por isso
nenhum dado real entra; "desconhecido" aqui é estado declarado, não
conclusão de ausência.

## Travas do topo (fail-closed, sem exceção)

Mesmo um documento completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` e a string
`"false"` não passam), `flashable=false`, `hw_executado=0`, os 6
gates `NAO-RODADO`. Chave extra/faltando em qualquer nível, float em
qualquer lugar, bool onde vai int (e vice-versa), chave JSON
duplicada e constante `NaN`/`Infinity` são FAIL. Schema/lane/kernel/
SoC divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — chip/barramento/endereco/rails e proveniência
  todos null. Dado solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane; modelagem
  parcial/fusão/quorum é das lanes pmic posteriores).

## Forma e aritmética exata (só forma)

- Chip na forma `mtNNNN[a-z]?` (forma MTK, não é dado real).
- Barramento `spmi` (endereço/slave id 0..15) ou `i2c` (endereço
  7-bit utilizável 0x08..0x77).
- Rails: lista de 1..64, nomes `^[a-z][a-z0-9_]{0,31}$` únicos e em
  ordem canônica crescente (duplicado/desordenado é FAIL).
- Por rail: tipo `buck`|`ldo`; tensões em µV inteiros positivos
  (teto de sanidade do checker 6 V, política de forma, não dado);
  `vout_min ≤ vout_default ≤ vout_max`; grade exata
  `(vout_max−vout_min) % step == 0` e `(vout_default−vout_min) %
  step == 0`; buck e LDO só abaixam: `vout_max < vin` (boost não é
  tipo nesta lane); `imax_ua` em 1..10_000_000 (teto de sanidade);
  `always_on` bool de verdade.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — medido no 6.6, não transfere sozinho para 7.3).
`binding` é schema, nunca rail/tensão; `datasheet` (ausente) e
`hw73` (HW=0) não apresentam dado. Método tem de casar com a fonte
e `sha256` é 64 hex minúsculo.

## Fixtures e testes

27 fixtures JSON de 1 linha em `lab/swarm/w1-73-pmic/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; buck+ldo SPMI via
vendor; buck I2C via série; ldo via hw66) e 23 fail, um motivo cada
— travas do topo, gate inventado, null com dado, parcial, chip/
barramento/endereço inválidos, rail duplicado/desordenado, default
fora da faixa, passo que não fecha, buck sem queda, imax zero, tipo
boost, binding/datasheet como fonte, sha inválido, float, chave
extra, SoC errado.

Testes em `tests/test_swarm_w1_73_pmic.py`: matriz canônica,
pass/fail com trecho do motivo, contagem e órfãs, CLI (exit 0/1/2),
mutações fail-closed em memória (vazio/`"false"`/bool-int/negativo)
e JSON estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w1_73_pmic -v` ou
`lab/swarm/w1-73-pmic/run.sh` para matriz + pass.
