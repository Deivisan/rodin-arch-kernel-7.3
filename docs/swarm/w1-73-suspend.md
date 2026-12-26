# w1-73-suspend (7.3 / rodin MT6899) — NAO-FLASHABLE

Lane de fundação do suspend/resume na 7.3. Offline, desenho apenas:
`authorizes=false` em tudo, zero flash/reboot/fastboot/troca de slot/
escrita em UFS, zero `rtcwake`, zero escrita em `/sys/power/state` ou
wakealarm, zero playback DL0.

## Estado alegado (fail-closed)

- **s2idle**: único estado plausível por desenho; ainda **não provado**
  no rodin 7.3 (`proven_on_rodin_73=false`).
- **shallow / deep / disk**: não alegados disponíveis. Deep exige, antes
  de qualquer alegação: SPM (firmware+driver), DRAM self-refresh, PMIC
  IRQ wake, RTC wake-cap+IRQ, resume de drivers auditado, inventário
  somente-leitura do rodin e OK explícito do Deivison.
- **9 fontes de wakeup** (power-button, rtc, pmic-irq, touch,
  fingerprint, usb-typec, conninfra, modem-ccci, scp-sensor-hub):
  nenhuma provada/habilitada alegada.
- **Medições** (consumo s2idle/deep, latência de resume, taxa de
  sucesso): `null`. Importar número de outro aparelho/QEMU reprova.

## Gates (ordem fixa)

inventario-ro → mem-sleep-lido-ro → wakeup-sources-lidas-ro →
spm-provado → deep-provado → ok-explicito-deivison. Gate de leitura só
fecha com `leitura-rodin-ro`; gate humano só com `ok-explicito-humano`.
Desenho, sintética, QEMU e log Android downstream nunca fecham gate nem
provam hardware na 7.3.

## Parsers somente-leitura

`mem_sleep` (`[s2idle]`), `/sys/power/state` (`freeze mem`) e
`wakeup_count`: texto vazio = desconhecido (`null`/sem opções), nunca
deep/0 inventado; duplicata, dois selecionados, estado desconhecido e
contador negativo são erro.

## Checker

`lab/swarm/w1-73-suspend/checker.py` + `spec.json` + 22 fixtures
`fail-*` (todas reprovadas) e 1 `pass-*`; testes em
`tests/test_swarm_w1_73_suspend.py` (≥12). Sem push nesta lane.
