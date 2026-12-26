# w3-73-fprint3 — Fingerprint: sequenciamento fail-closed (7.3, BLOCKED, HW0)

Terceira wave do fingerprint, ângulo distinto da `w1-73-fprint`
(descrição do sensor: vendor/barramento/GPIOs/tensões/TEE). Aqui o
objeto é o **sequenciamento**: ordem power-on/power-off, pulso de
reset e espera de pronto, IRQ × wakeup × suspend, bias pinctrl
default/sleep × trigger e runtime-PM × wake — com consistência
cruzada entre as peças. Lane offline de forma. **NAO-FLASHABLE,
HW=0, `authorizes=false`, verdict BLOCKED, sem push.** Zero
flash/reboot/UFS/merge/delete/force-push/escrita no rodin, zero
ligar o sensor/suspend em HW e zero operação biométrica. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (declarar
PASS de gate aqui é FAIL do checker).

## O que é e o que não é

É um validador da *forma e da coerência interna* de uma descrição
de sequenciamento para quando a extração real chegar. **Não**
afirma timing, polaridade, trigger, bias nem ordem reais do rodin:
nenhuma fonte de sequenciamento foi extraída nesta lane, logo a
matriz canônica (`lab/swarm/w3-73-fprint3/matriz.json`) é
`NAO_EXTRAIDO` com todos os campos null e sem proveniência (null
honesto, nunca inventar pulso). As fixtures `EXTRAIDO` são
sintéticas de forma (sha repetido), não extração nem medição.
Ordens canônicas e tetos abaixo são política de sanidade do
checker, não dado do sensor: servem para rejeitar extração
incoerente (ex.: ms lido como µs, IRQ habilitada antes do pronto),
não para descrever o hardware.

## Privacidade (trava herdada da w1)

Este manifesto nunca carrega dado biométrico: em `EXTRAIDO`,
`dados_biometricos` tem de ser exatamente `NENHUM`, e os tokens
`template`, `minutiae`, `raw_image`, `imagem_dedo`,
`capture_image`, `enroll`, `ioctl`, `/dev/` e `base64` em qualquer
chave ou valor, em qualquer nível, são FAIL. PASS de forma não
autoriza captura, cadastro, autenticação nem acesso a device.

## Travas do topo (fail-closed, sem exceção)

Mesmo uma sequência completa e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante
`NaN`/`Infinity` são FAIL. Schema/lane/kernel divergentes são FAIL.

## Estados e forma

- `NAO_EXTRAIDO` — power_on/power_off/reset/irq/wakeup/pinctrl/
  runtime_pm/dados_biometricos e proveniência todos null. Dado
  solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane).
- `power_on` exatamente `[vdd_on, vio_on, reset_assert,
  reset_release, espera_pronto, irq_enable]` — trilhos sobem com
  reset afirmado, IRQ por último (IRQ antes do pronto = IRQ órfã).
  `power_off` exatamente `[irq_disable, reset_assert, vio_off,
  vdd_off]` — espelho: IRQ primeiro, trilhos descem vio→vdd.
  Passo faltando, duplicado ou reordenado é FAIL.
- Reset: polaridade ∈ {active_low, active_high}, `pulso_us`
  1..100000, `espera_pronto_us` 1..500000, espera ≥ pulso (pronto
  antes de o reset terminar é incoerente) e pulso+espera ≤ 550000.
- IRQ: trigger ∈ {rising, falling, level_high, level_low},
  `debounce_us` 0..100000.

## Consistência cruzada (o coração desta wave)

- **IRQ × wakeup × suspend contam a mesma história:**
  `wakeup.habilitado` = `irq.wake_capable`; wake habilitado exige
  `fonte=irq` e `manter_vdd_suspend=true` (sensor sem vdd não gera
  IRQ de wake — aparelho que não acorda pelo dedo); wake
  desabilitado exige `fonte` null e `manter_vdd_suspend=false`
  (manter trilho sem função é dreno, fail-closed).
- **Bias pinctrl × trigger × wake:** estados exatamente
  `default`/`sleep`; `irq_bias_default` tem de casar com o nível de
  repouso do trigger (falling/level_low → pull_up; rising/
  level_high → pull_down); `irq_bias_sleep` retém o bias se há
  wake e é `none` se não há — bias de wake que some em sleep é o
  clássico "não acorda" silencioso.
- **Runtime-PM × wake:** autosuspend exige `atraso_ms`
  100..60000 e, com wake habilitado, `manter_irq_ativo=true`
  (suspender matando a IRQ de wake); sem autosuspend, `atraso_ms`
  null e `manter_irq_ativo=true` (sempre ligado sem IRQ ativa é
  incoerente).

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`) e `hw66` (`medicao_hw66` — medido no
6.6, não transfere sozinho para 7.3). `binding` é schema, nunca
dado de placa; `datasheet` (ausente) e `hw73` (HW=0) não
apresentam dado. Método tem de casar com a fonte e `sha256` é 64
hex minúsculo.

## Fixtures e testes

37 fixtures JSON de 1 linha em `lab/swarm/w3-73-fprint3/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; wake falling +
autosuspend; sem wake rising via hw66; wake level_low nos tetos) e
33 fail, um motivo cada — travas do topo, gate inventado, null com
dado, parcial, IRQ cedo no power-on, passo faltando, power-off
invertido, polaridade inválida, pulso zero, espera<pulso, total
acima do teto, trigger inválido, debounce alto, wake sem IRQ
capaz, wake sem vdd em suspend, fonte de wake errada, bias
incoerente com trigger, bias sleep some com wake, estado pinctrl
errado, autosuspend mata IRQ de wake, atraso sem autosuspend,
atraso curto, template e caminho `/dev/` proibidos, binding/hw73
como fonte, método divergente, sha inválido, float, chave extra.

Testes em `tests/test_swarm_w3_73_fprint3.py`: matriz canônica,
pass/fail com trecho do motivo, contagem e órfãs, 1 linha por
fixture, CLI (exit 0/1/2), mutações fail-closed em memória
(incl. sem-wake com bias sleep retido e vdd mantido) e JSON
estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w3_73_fprint3 -v` ou
`lab/swarm/w3-73-fprint3/run.sh` para matriz + pass.
