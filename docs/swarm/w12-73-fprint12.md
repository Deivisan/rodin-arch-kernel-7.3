# w12-73-fprint12 — Fingerprint: desenho de fronteiras Goodix SPI+TEE (7.3, BLOCKED, HW0)

Décima segunda wave do fingerprint, eixo novo frente às anteriores:
`w1-73-fprint` descreveu o sensor (vendor/barramento/GPIOs/tensões/TEE),
`w3-73-fprint3` o sequenciamento (power/reset/IRQ×wake/pinctrl/PM) e
`w7-73-fprint7` a sessão TEE (máquina/canal/quadro/anti-replay/lockout).
Aqui o objeto é o **desenho de fronteiras e confiança** do Goodix
SPI+TEE: matriz de capacidades por camada, fronteiras kernel↔userspace
↔TEE↔SPI, contrato ABI, gate de cadastro, atualização do TA, auditoria
e kill-switch, com consistência cruzada. Lane offline de forma.
**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED, sem push.**
Zero flash/reboot/UFS/merge/delete/force-push/escrita no rodin e zero
operação biométrica. Gates apply/checkpatch/dtc/dtbs_check/QEMU/HW:
`NAO-RODADO` (declarar PASS de gate aqui é FAIL do checker).

## Cadastro: desenho apenas, só com OK explícito — nesta lane, nunca

Cadastro de dedo só com OK explícito do dono do aparelho, que **não**
foi dado. O desenho descreve o gate, nunca o abre:
`cadastro_gate.desenho_apenas=true`, `requer_ok_explicito=true`,
`autorizado=false`, `ok_explicito_registrado=false`,
`presenca_fisica_requerida=true`,
`apagamento_requer_ok_explicito=true` e `comando_na_abi=false` são as
travas — qualquer uma invertida é FAIL mesmo com todo o resto
consistente. A superfície ABI não tem comando de cadastro: o gate vive
no serviço de política, nunca como comando direto chamável pela HAL.

## O que é e o que não é

Validador da *forma e da coerência interna* de um desenho de
integração para quando a extração real chegar. Família `goodix` e
transporte `spi` são o contexto dado da lane (SPI+TEE), não extração
nova; nenhuma capacidade, timeout, versão ou limite real do rodin é
afirmado — a matriz canônica (`lab/swarm/w12-73-fprint12/matriz.json`)
é `NAO_EXTRAIDO` com todos os campos null e sem proveniência (null
honesto). Fixtures `EXTRAIDO` são sintéticas de forma (sha repetido).
Faixas/tetos são política de sanidade do checker, não dado do sensor.

## Privacidade

O manifesto nunca carrega dado biométrico: em `EXTRAIDO`,
`dados_biometricos` é exatamente `NENHUM`, e tokens de
template/minutiae/imagem/captura/cadastro-em-inglês/ioctl, caminho de
device ou home, base64 e endereço IP em qualquer chave/valor, em
qualquer nível, são FAIL. PASS de forma não autoriza captura,
cadastro, autenticação nem acesso a device.

## Travas do topo (fail-closed, sem exceção)

Mesmo um desenho completo e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` e a string
`"false"` não passam), `flashable=false`, `hw_executado=0`, os 6 gates
`NAO-RODADO`. Chave extra/faltando em qualquer nível, float, bool onde
vai int, chave JSON duplicada e `NaN`/`Infinity` são FAIL.
Schema/lane/kernel divergentes são FAIL.

## Estados e forma

- `NAO_EXTRAIDO` — familia/transporte/camadas/fronteiras/
  cadastro_gate/abi/atualizacao_ta/auditoria/kill_switch/
  dados_biometricos e proveniência todos null. Dado solto é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL), `familia=goodix`,
  `transporte=spi`.
- **Matriz de confiança:** camadas exatamente `kernel_spi`,
  `userspace_hal`, `tee_ta`, `policy_service`. Só o kernel acessa SPI;
  só a HAL fala com o TEE; só o TA decide autenticação e guarda
  biometria; só a política gere o gate de cadastro; ninguém expõe
  payload em claro. Cada capacidade sensível tem exatamente um dono.
- **Fronteiras:** kernel↔userspace por canal opaco com validação de
  tamanho e origem, `max_payload_bytes` 16..4096; userspace↔TEE por
  sessão única com autenticação mútua; SPI com quadro opaco e
  integridade autenticada. `payload_claro=false` nas três.
- **Gate de cadastro:** travas acima, `timeout_ok_ms` 5000..120000,
  `max_dedos` 1..10.
- **ABI:** major 1..9, minor 0..99, retrocompatível, quebra exige
  major novo, comandos exatamente `[consultar_capacidades,
  consultar_estado, iniciar_autenticacao, cancelar_operacao]` (sem
  cadastro), taxonomia de erros exata, `timeout_operacao_ms`
  500..30000.
- **Atualização do TA:** assinatura obrigatória, anti-rollback,
  downgrade proibido, canal assinado, `versao_minima_segura ≤
  versao_ta` (1..9999).
- **Auditoria:** eventos exatos (resultado, decisão do gate, lockout,
  atualização do TA, kill-switch), nunca registra biometria, registra
  resultado, hash encadeado, retenção 1..90 dias.
- **Kill-switch:** presente, desliga SPI e sessão TEE, estado padrão
  desligado, reativação só com OK explícito.

## Consistência cruzada (o coração desta wave)

- **Capacidades × camadas:** decisão/armazenamento só no TA, SPI só no
  kernel, TEE só via HAL, gate só na política — duas camadas com a
  mesma capacidade sensível (ou nenhuma) é FAIL.
- **Gate × ABI:** sem comando de cadastro na ABI e
  `comando_na_abi=false` contam a mesma história.
- **Janela do OK × operação:** `timeout_ok_ms > timeout_operacao_ms`
  — janela de consentimento que vence antes da operação é gate que
  nasce vencido.
- **Payload × timeout:** `max_payload_bytes ≤ timeout_operacao_ms × 4`
  B/ms (vazão de sanidade do desenho com overhead de fronteiras) —
  payload que não cabe no timeout é desenho incoerente.
- **TA × anti-rollback:** versão mínima segura acima da versão do TA
  travaria o próprio TA legítimo.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`) e `hw66` (`medicao_hw66` — medido no
6.6, não transfere sozinho para 7.3). `binding` é schema, nunca dado
de placa; `datasheet` (ausente) e `hw73` (HW=0) não apresentam dado.
Método casa com a fonte e `sha256` é 64 hex minúsculo.

## Fixtures e testes

64 fixtures JSON de 1 linha em `lab/swarm/w12-73-fprint12/fixtures/`
(≥12 negativas exigidas): 4 pass de forma (null honesto; desenho
sintético; via hw66; nos tetos) e 60 fail, um motivo cada — travas do
topo (incl. `authorizes=0`/`"false"`), gate inventado, schema/lane/
kernel, chave extra, família/transporte, matriz de confiança (kernel
decide, HAL/TA no SPI, HAL guarda biometria, política decide, kernel
gere cadastro, expõe claro, camada extra), fronteiras (claro, sem
validação de origem, payload grande, sem autenticação mútua, sessões
paralelas, SPI não opaco), cadastro (autorizado, sem OK, OK
registrado, não-desenho, sem presença física, apagamento sem OK,
comando na ABI, dedos demais, janela curta), ABI (comando extra, erro
faltando, quebra sem major), TA (sem assinatura/anti-rollback,
downgrade, mínima acima), auditoria (biometria, sem hash, retenção
longa), kill-switch (ausente, não desliga SPI, padrão ligado, reativa
sem OK), binding/hw73 como fonte, método divergente, sha inválido,
float, bool como int, payload × timeout, null com dado, parcial.
Tokens proibidos (biometria/IP/home) são cobertos por mutação em
memória nos testes, sem dado proibido no delta.

Módulos únicos prefixados `fprint12_`: `fprint12_regras.py`
(constantes/política), `fprint12_io.py` (JSON estrito + varredura de
proibidos), `fprint12_check.py` (validação + CLI, exit 0/1/2).

Testes em `tests/test_swarm_w12_73_fprint12.py` (21 testes): matriz
canônica, pass/fail de todas as fixtures, órfãs, 1 linha por fixture,
CLI, mutações fail-closed em memória (travas, cadastro, matriz,
fronteiras, ABI, TA/kill/auditoria, cruzados, proibidos, tipos,
proveniência) e JSON estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w12_73_fprint12 -v` ou
`lab/swarm/w12-73-fprint12/run.sh` para matriz + pass.
