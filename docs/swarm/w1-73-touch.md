# w1-73-touch — touch Goodix SPI no 7.3: desenho offline (HW0, NAO-FLASHABLE)

Primeira lane 7.3 do subsistema touch. Objetivo: matriz gate×evidência
para portar o touch do rodin (MT6899) sem tocar hardware. Zero
flash/reboot/UFS/escrita SPI real/raw forçado; sem push nesta lane.
`executar=false`, `authorizes=false`, `declares_fix=false`,
`hypothesis_only=true` em tudo.

## O que se sabe (fonte, não chute)

- Lane 6.6 `w45-66-touch17`: IRQ ~135/s + header SPI zero + GPIO9 low
  (recibo `bloco-oooo-66-touch-irq`). A matriz de separabilidade dela
  (192 células) concluiu que esse sintoma **não** separa raw forçado de
  fw/config ausente; janela ≥5 s só elimina INT sem pull. Separar exige
  intervenção de 1 variável: fw/config no rootfs, na ordem do recibo.
- Repo `rodin-arch-kernel-7.3`: nenhum DT/compatible/modelo Goodix
  (busca em docs/lab, 2026-12-26). Logo modelo do chip e compatible
  ficam em **quarentena** — assertar GTxxxx seria invenção.

## Matriz (12 itens)

Controlador Goodix SPI, barramento SPI, IRQ/GPIO9, reset, power,
fw/config no rootfs, DT/compatible (quarentena), pinctrl, input
multitouch/evdev, suspend/resume, storm-guard/ack, modelo do chip
(quarentena). Cada item: gate de saída do desenho + evidência atual +
`acoes_permitidas=[]`. Detalhe em `lab/swarm/w1-73-touch/matriz.json`.

## Checker fail-closed

`lab/swarm/w1-73-touch/check_touch.py <plano.json>`: bloqueia
executar/authorizes/declares_fix ≠ false, hypothesis_only ≠ true,
qualquer autorização de flash/escrita SPI/raw, ações agora não vazias,
chip/compatible assertados sem fonte, quarentena de proibidos
incompleta, item desconhecido/ausente/duplicado, quarentena violada,
estado fora de {desenho, quarentena}, gate/evidência vazios.
Teto: `DESENHO_COMPLETO_PEDIR_REVISAO_EXECUCAO_PROIBIDA`.
Fixtures: 1 pass + 18 fails de 1 defeito (`run.sh`).

## Próximos gates (fora desta lane, pedem revisão)

1. Fonte do DT vendor: modelo, compatible, pinos, reguladores.
2. fw/config no rootfs na ordem do recibo 6.6, depois re-medir storm.
3. Só então desenho de driver/bind — execução em HW é outra decisão.
