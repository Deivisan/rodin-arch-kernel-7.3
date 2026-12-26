# w1-73-fprint — Fingerprint: checker fail-closed (7.3, BLOCKED, HW0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/merge/delete/
force-push/escrita no rodin e zero operação biométrica. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).

## O que é e o que não é

É um validador da *descrição* do sensor de impressão digital do
rodin para quando a extração real chegar: vendor/compatible,
barramento, GPIOs, IRQ, alimentação, TEE/MiTEE e proveniência têm
de fechar ou o documento é rejeitado. **Não** afirma vendor,
compatible, reg, GPIO, tensão nem UUID reais: no material
consultado o fingerprint aparece só como overlay vendor fora do
boot mínimo, sem o `.dtsi` correspondente — logo a matriz canônica
(`lab/swarm/w1-73-fprint/matriz.json`) é `NAO_EXTRAIDO` com todos
os campos do sensor null e sem proveniência (null honesto, nunca
inventar reg). As fixtures `EXTRAIDO` são sintéticas de forma
(modelo `*-sintetico`, controlador `gpio-sintetico`, sha repetido),
não extração nem medição.

## Privacidade (trava própria desta lane)

Este manifesto nunca carrega dado biométrico: em `EXTRAIDO`,
`dados_biometricos` tem de ser exatamente `NENHUM`, e os tokens
`template`, `minutiae`, `raw_image`, `imagem_dedo`,
`capture_image`, `enroll`, `ioctl`, `/dev/` e `base64` em qualquer
chave ou valor, em qualquer nível, são FAIL. PASS de forma não
autoriza captura, cadastro, autenticação nem acesso a device.

## Travas do topo (fail-closed, sem exceção)

Mesmo um documento completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível, float em qualquer lugar,
bool onde vai int, chave JSON duplicada e constante
`NaN`/`Infinity` são FAIL. Schema/lane/kernel divergentes são FAIL.

## Estados e forma

- `NAO_EXTRAIDO` — vendor/compatible/barramento/spi/i2c/gpios/
  irq_trigger/alimentacao/tee/dados_biometricos e proveniência
  todos null. Dado solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL nesta lane), exceto o
  sub-objeto do barramento não usado, que tem de ser null.
- Vendor só da allowlist de forma (`goodix`, `egis`, `silead`,
  `focaltech` — não afirma qual equipa o rodin) e o prefixo do
  `compatible` (`vendor,modelo`) tem de casar com o vendor.
- Barramento SPI xor I2C: SPI exige `cs` 0..3, `mode` 0..3 e
  `max_freq_hz` 100 kHz..20 MHz; I2C exige endereço 0x08..0x77
  (faixas reservadas do barramento rejeitadas). Tetos são política
  de sanidade do checker, não dado do sensor.
- GPIOs irq/reset/power: controlador `^[a-z][a-z0-9_-]*$`, linha
  0..511, os três pares (controlador, linha) distintos.
  `irq_trigger` ∈ {rising, falling, level_high, level_low}.
- Alimentação em µV inteiros, trilhos 1,65..3,6 V e
  `vio_uv ≤ vdd_uv`.
- TEE: `requerido=true` exige `mitee_estado=EXTRAIDO` e `ta_uuid`
  UUID minúsculo canônico (sem TEE extraído, sem sensor);
  `requerido=false` exige `NAO_APLICAVEL` e `ta_uuid` null.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`) e `hw66` (`medicao_hw66` — medido no
6.6, não transfere sozinho para 7.3). `binding` é schema, nunca
dado de placa; `datasheet` (ausente) e `hw73` (HW=0) não
apresentam dado. Método tem de casar com a fonte e `sha256` é 64
hex minúsculo.

## Fixtures e testes

28 fixtures JSON de 1 linha em `lab/swarm/w1-73-fprint/fixtures/`
(≥12 exigidas): 4 pass de forma (null honesto; SPI+TEE; I2C sem
TEE via hw66; SPI falling no teto de frequência) e 24 fail, um
motivo cada — travas do topo, gate inventado, null com dado,
parcial, vendor fora da allowlist, prefixo divergente, SPI+I2C
juntos, frequência alta, endereço I2C reservado, GPIO duplicado,
trigger inválido, vio>vdd, TEE sem MiTEE, UUID inválido, template
e caminho `/dev/` proibidos, binding/hw73 como fonte, sha
inválido, float, chave extra.

Testes em `tests/test_swarm_w1_73_fprint.py`: matriz canônica,
pass/fail com trecho do motivo, contagem e órfãs, CLI (exit
0/1/2), mutações fail-closed em memória e JSON estrito. Rodar da
raiz da árvore: `python3 -m unittest tests.test_swarm_w1_73_fprint -v`
ou `lab/swarm/w1-73-fprint/run.sh` para matriz + pass.
