# orch3-04 — FocalTech FT3683G dual-source: desenho da discriminação chip-id

**NAO-FLASHABLE, local, sem push.** Base somente leitura:
`~/workspace/kernel/73-consolidado-local/repo` (HEAD `cce2bc1`).
Escrita só neste staging. Zero flash/reboot/UFS/commit/push, zero
`status = "okay"`, zero registrador inventado.

## Fato dual-source (já provado na base)

Um único filho `spi1` (`spi@11011800`, CS0, 15 MHz, IRQ GPIO9,
reset GPIO134, avdd GPIO73, iovdd `mt6368_vtp` 1,8 V) é populado com
**Goodix GT9916R ou FocalTech FT3683G** conforme a unidade — não são
dois chips simultâneos. O nó `touch@0` carrega
`compatible = "xiaomi,touch-spi"` e os conjuntos `goodix,*` +
`focaltech,*`; está `disabled` (bus, nó e fragmento focaltech, com
override final em `mt6899-rodin.dts:391`). O esqueleto
`focaltech-ft3683g.c` só reivindica `focaltech,ft3683g`, valida o
contrato de placa e **sempre retorna `-ENODEV`** sem tocar hardware.
Config `=m`, símbolo vendor desligado. Isso está correto e não muda.

## O problema que este desenho resolve (e o que não resolve)

Sem chip-id não há como provar qual controlador está populado.
Adicionar `focaltech,ft3683g` ao nó não prova nada: numa unidade
Goodix, o driver FocalTech casaria com o nó errado. E há uma
armadilha de driver-core: se os dois drivers casarem com o mesmo nó
(dois compatibles) e o primeiro probe falhar com `-ENODEV`, o device
fica **unbound** — o core não tenta o outro driver sozinho. Logo
"cada um tenta e quem falhar sai" **não** discrimina; é preciso um
dono único da decisão, ou identificação fora do probe.

**Restrição desta lane:** o driver FocalTech nunca reivindica
`xiaomi,touch-spi`. Portanto a discriminação não pode morar dentro
dele reivindicando o nó compartilhado.

## Desenho recomendado (futuro, fora desta lane)

Duas opções viáveis; a escolha é decisão do Deivison com a fonte
vendor na mão, não desta lane:

- **Opção A — árbitro único (recomendada se o vendor faz assim).**
  Um driver futuro separado, dono único do nó `xiaomi,touch-spi`,
  executa power/reset + leitura de ID na ordem que o vendor usa
  (`CONFIG_TOUCHSCREEN_MTK_TOUCH="ft3683g GT9916R"` sugere que o
  framework vendor já discrimina os dois) e só então instancia o
  filho certo (FocalTech ou Goodix) como device filho, cada um com
  seu compatible específico. FocalTech/Goodix continuam sem
  reivindicar o compatible compartilhado. É a única opção que
  discrimina em runtime sem depender de DT por unidade.
- **Opção B — compatible específico por unidade conhecida.**
  Só para bancada/unidade com controlador confirmado por fora
  (inspeção, log vendor): trocar o compatible do nó para
  `focaltech,ft3683g` naquela DT. Não escala para unidades
  desconhecidas e nunca pode ser o default da árvore.

Rejeitado: os dois drivers reivindicando compatibles do mesmo nó
(armadilha do unbound acima), e qualquer leitura de ID "exploratória"
sem prova vendor de que a transação é segura no outro chip.

## Sequência de discriminação (lógica travada no modelo)

`chipid_model.py` é o modelo executável offline desta sequência;
`test_chipid_discrimination.py` trava os negativos. Ordem dos gates,
todos fail-closed, **zero transação SPI antes do gate 5 passar**:

0. Tipos estritos do contexto (bool não é int, etc.) → `-EINVAL`.
1. Compatible reivindicado ≠ `focaltech,ft3683g` → `-ENODEV`.
   (Reivindicar `xiaomi,touch-spi` cai aqui.)
2. Nó ≠ `okay` **ou** enable não autorizado → `-ENODEV`.
   É o estado de hoje: disabled + sem OK = probe nem tenta.
3. Contrato de placa inválido (teto 15 MHz, ≤10 pontos, super-res
   100, coords 121999×271199, FOD 505/2339/210) → `-EINVAL`.
4. IRQ GPIO9 armada → `-ENODEV`. A linha storma no 6.6 provado
   (~135 IRQ/s, INT travada baixa, header SPI zerado); identificação
   acontece com INT mascarada, handler só depois de ID + frame
   válido, com a guarda de storm já contratada no header da base
   (16 consecutivos ou 64/1 s, latch após 5 episódios).
5. Descritor chip-id vendor ausente/incompleto → `-ENODEV`,
   **zero transação**. O descritor exige: registrador, valor
   esperado, máscara, largura da leitura, sequência de power/reset,
   proveniência completa (arquivo vendor, linha, sha256) e prova
   vendor de que a leitura não perturba o GT9916R populado.
   **Hoje nenhum descritor válido existe** — é o bloqueador nº 1.
6. Power-up pela sequência vendor → **uma única** leitura de ID
   (sem retry inventado; retry só se o vendor documentar).
   Erro de bus, exceção, leitura curta/longa, tipo errado,
   tudo-zero (assinatura da storm) ou tudo-FF (bus flutuando) →
   power-down + `-ENODEV`. Mismatch de máscara → power-down +
   `-ENODEV` (não é FocalTech; quem decide o próximo passo é o
   árbitro da Opção A, nunca um segundo probe especulativo).
7. Match mascarado exato = único sucesso; power fica de pé e a
   posse passa ao driver FocalTech.

Toda falha após o power-up roda power-down (try/finally no modelo;
no kernel futuro: caminho de erro único com unwind na ordem inversa).

## O que falta da fonte vendor (local build machine) — checklist de extração

Nada disto pode ser chutado; cada item com arquivo+linha+sha256:

1. Registrador e valor/máscara do chip-id FT3683G, largura e
   endianness da leitura, dummy bytes, modo SPI/bits/CS.
2. Sequência e timings de power/reset (GPIO73 avdd, GPIO134 reset,
   iovdd 1,8 V) antes da leitura, e estado seguro de saída em falha.
3. Prova de que a transação de ID FocalTech é inócua num GT9916R
   populado (e vice-versa) — ou a ordem vendor de tentativa.
4. Como o framework vendor decide (`ft3683g GT9916R`): quem é o
   dono do nó, o que acontece no mismatch, retry documentado?
5. Formato de frame/checksum e flags do IRQ `0x2008` (para a guarda
   de storm sair do papel), nome de firmware/config.

Enquanto qualquer item faltar: nó `disabled`, probe `-ENODEV`,
config `=m`, NAO-FLASHABLE. Enable exige ainda providers
pinctrl/clock/regulator na árvore, build proof na maquina de build local,
root-cause da storm GPIO9, critério PASS (delta IRQ ≤5 em 60 s em
repouso + toque real) e OK explícito do Deivison.

## Endurecimentos pré-enable herdados da auditoria orch3-5

Registrados aqui para não se perderem. Lane14 (staging
`ok-lanes/14-focal`, NAO-FLASHABLE/HW=0/sem push) aplica os três
primeiros como patch + testes: remove a tabela `spi_device_id` e
exige `of_device_is_compatible()` no probe, DT malformada vira
`-EINVAL`, Kconfig ganha `depends on SPI && m`; o modelo chip-id
passa a exigir endianness vendor (`byte_order`), proíbe
`expected == 0` e tenta power-down mesmo com falha parcial do
power-up. Arrays/modo SPI seguem abertos (sem fonte vendor, nada
inventado) e o descritor chip-id continua inexistente:

- Remover a tabela `spi_device_id { "ft3683g" }` ou exigir
  `of_device_is_compatible()` no probe: hoje bind por modalias fura
  o "só compatible" (o `-ENODEV` final salva; com protocolo, não).
- Validação de DT estrita: propriedade malformada (tipo/comprimento)
  deve ser `-EINVAL`, não cair em default silencioso.
- Kconfig impor module-only (`depends on m` ou equivalente), não só
  documentar; fragmentos Kconfig/Makefile ainda não costurados.
- Arrays `touch-range/def/expert` e modo SPI/bits/CS não validados.

## Testes desta lane

`test_chipid_discrimination.py` (somente leitura da base + modelo):
invariantes estáticos da base (compatible único, `-ENODEV` sem
`return 0` no probe, zero API de hardware, zero hex no driver,
dtsi disabled, config `=m`), gates do modelo (cada gate com zero
transação), negativos do descritor (ausente, sem proveniência,
sha inválido, bool como int, máscara zero, expected fora da máscara,
`safe_on_goodix` falso...), negativos da leitura (mismatch, zero,
FF, curta, longa, exceção, tipo errado — sempre 1 transação +
power-down) e mutações (reivindicar `xiaomi,touch-spi`,
`status="okay"`, probe retornando 0, registrador hex, API de
hardware) provando que os detectores pegam. O descritor dos testes
é **sintético e rotulado** — não descreve hardware nenhum.
