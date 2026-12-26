# w7-73-fprint7 — Fingerprint: sessão TEE fail-closed (7.3, BLOCKED, HW0)

Sétima wave do fingerprint, eixo distinto das anteriores:
`w1-73-fprint` descreveu o sensor (vendor/barramento/GPIOs/tensões/
TEE) e `w3-73-fprint3` o sequenciamento (power-on/off, reset,
IRQ × wake, bias pinctrl, runtime-PM). Aqui o objeto é a **sessão**
do Goodix SPI+TEE: máquina de estados do serviço, canal TEE, quadro
SPI, anti-replay (nonce), lockout/backoff e timeouts, com
consistência cruzada entre as peças. Lane offline de forma.
**NAO-FLASHABLE, HW=0, `authorizes=false`, verdict BLOCKED, sem
push.** Zero flash/reboot/UFS/merge/delete/force-push/escrita no
rodin e zero operação biométrica. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (declarar
PASS de gate aqui é FAIL do checker).

## Cadastro: só com OK explícito — nesta lane, nunca

Cadastro de dedo (enroll) só com OK explícito do dono do aparelho,
que **não** foi dado: `cadastro.autorizado=false`,
`cadastro.requer_ok_explicito=true` e
`cadastro.estado_na_maquina=false` são as três travas, e a máquina
canônica não tem estado de cadastro nem transição para ele. Qualquer
uma das três invertida é FAIL, mesmo com todo o resto consistente.

## O que é e o que não é

Validador da *forma e da coerência interna* de uma descrição de
sessão para quando a extração real chegar. Família `goodix` e
transporte `spi` são o contexto dado da lane (SPI+TEE), não extração
nova; nenhum timing, payload, nonce ou lockout real do rodin é
afirmado — a matriz canônica (`lab/swarm/w7-73-fprint7/matriz.json`)
é `NAO_EXTRAIDO` com todos os campos null e sem proveniência (null
honesto). Fixtures `EXTRAIDO` são sintéticas de forma (sha repetido).
Faixas/tetos são política de sanidade do checker, não dado do sensor.

## Privacidade

O manifesto nunca carrega dado biométrico: em `EXTRAIDO`,
`dados_biometricos` é exatamente `NENHUM`, e tokens de
template/minutiae/imagem/captura/enroll/ioctl, caminho de device ou
home, base64 e endereço IP em qualquer chave/valor, em qualquer
nível, são FAIL. PASS de forma não autoriza captura, cadastro,
autenticação nem acesso a device.

## Travas do topo (fail-closed, sem exceção)

Mesmo uma sessão completa e consistente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` e a string
`"false"` não passam), `flashable=false`, `hw_executado=0`, os 6
gates `NAO-RODADO`. Chave extra/faltando em qualquer nível, float,
bool onde vai int, chave JSON duplicada e `NaN`/`Infinity` são FAIL.
Schema/lane/kernel divergentes são FAIL.

## Estados e forma

- `NAO_EXTRAIDO` — familia/transporte/cadastro/maquina/canal_tee/
  quadro_spi/anti_replay/lockout/timeouts/dados_biometricos e
  proveniência todos null. Dado solto aqui é FAIL.
- `EXTRAIDO` — tudo presente (parcial é FAIL), `familia=goodix`,
  `transporte=spi`.
- **Máquina:** estados exatamente `[desligado, probe, pronto,
  sessao_aberta, autenticacao_pendente, bloqueado, erro]`,
  transições canônicas exatas (erro só sai desligando, sem retry
  silencioso; bloqueado só sai por `expiracao_lockout` ou
  desligando), `estado_inicial=desligado`.
- **Canal TEE:** `requerido=true`, `ta_estado=EXTRAIDO` (sem TA, sem
  sessão), `sessao_unica=true`, comandos exatamente
  `[abrir_sessao, fechar_sessao, consultar_estado,
  verificar_presenca]` (só ciclo de vida/presença),
  `payload_claro=false`.
- **Quadro SPI:** `max_payload_bytes` 16..4096, fragmentação coerente
  com `max_fragmentos` (sem fragmentação ⇒ 1; com ⇒ ≥2),
  payload × fragmentos ≤ 16384, `integridade=autenticada`,
  `ordem_bytes` little/big endian.
- **Anti-replay:** `nonce_bits` ∈ {128, 192, 256},
  `nonce_monotonico=true`, `reuso=rejeitar`, `janela` 1..1024.
- **Lockout:** `max_tentativas` 3..10, `base_ms` 1000..300000,
  `max_ms` até 3600000, `backoff=exponencial`,
  `reset_apos_sucesso=true`, `persiste_reboot=true` (reboot não zera
  lockout).
- **Timeouts:** spi 10..1000 ms, operação 500..30000 ms, sessão
  5000..300000 ms.

## Consistência cruzada (o coração desta wave)

- **Backoff cabe no teto:** `max_ms ≥ base_ms << (max_tentativas-2)`
  — teto que trunca a progressão antes da última tentativa é lockout
  que para de crescer, contornável por espera.
- **Quadro × timeout SPI:** `max_payload_bytes ≤ spi_transfer_ms ×
  64` B/ms — payload que não cabe na vazão de sanidade dentro do
  timeout é extração incoerente.
- **Timeout × lockout:** `operacao_ms ≤ lockout.base_ms` — operação
  mais longa que o primeiro bloqueio faz o lockout nascer vencido.
- **Ordem de timeouts:** `spi < operacao < sessao`, estrita.
- **Máquina × cadastro × lockout:** sem estado de cadastro, saída do
  bloqueio só por expiração do lockout — as três peças contam a
  mesma história ou é FAIL.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`) e `hw66` (`medicao_hw66` — medido no
6.6, não transfere sozinho para 7.3). `binding` é schema, nunca dado
de placa; `datasheet` (ausente) e `hw73` (HW=0) não apresentam dado.
Método casa com a fonte e `sha256` é 64 hex minúsculo.

## Fixtures e testes

51 fixtures JSON de 1 linha em `lab/swarm/w7-73-fprint7/fixtures/`
(≥12 negativas exigidas): 4 pass de forma (null honesto; sessão
sintética; sem fragmentação via hw66; nos tetos) e 47 fail, um
motivo cada — travas do topo (incl. `authorizes=0`), gate inventado,
null com dado, parcial, família/transporte errados, cadastro
autorizado/sem OK/na máquina, estado de cadastro, atalho de erro,
saída de bloqueio por comando, TEE não requerido/TA não extraído/
sessões paralelas/comando extra/payload em claro, quadro
(payload zero, fragmentação incoerente, total acima do teto, sem
integridade), anti-replay (nonce curto/não monotônico/reuso
aceito/janela zero), lockout (tentativas demais, backoff linear,
teto truncando backoff, não persiste, sem reset), timeouts (ordem,
payload × timeout, operação × lockout), binding/hw73 como fonte,
método divergente, sha inválido, float, bool como int. Tokens
proibidos (biometria/IP/home) são cobertos por mutação em memória
nos testes, sem dado proibido no delta.

Módulos únicos prefixados `fprint7_`: `fprint7_regras.py`
(constantes/política), `fprint7_io.py` (JSON estrito + varredura de
proibidos), `fprint7_check.py` (validação + CLI, exit 0/1/2).

Testes em `tests/test_swarm_w7_73_fprint7.py` (17 testes): matriz
canônica, pass/fail de todas as fixtures, órfãs, 1 linha por
fixture, CLI, mutações fail-closed em memória (cadastro, máquina,
TEE, anti-replay, lockout, quadro, timeouts, travas, proibidos) e
JSON estrito. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w7_73_fprint7 -v` ou
`lab/swarm/w7-73-fprint7/run.sh` para matriz + pass.
