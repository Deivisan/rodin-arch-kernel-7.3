# w1-73-rtc — RTC MT6685 no kernel 7.3 (NAO-FLASHABLE)

Lane offline, sem HW/flash/reboot/UFS. Veredito: **NO_GO_RTC_WRITE** —
nenhuma escrita no RTC (set_time, set_alarm, wakealarm, systohc,
toggle ext_32k) está autorizada; `authorizes_*=false`, `prova_hw=0`.

## Âncora (DT vivo 6.6, prova 7.3 = nenhuma)

Inventário do bloco LED/RTC 6.6.166 a partir do DT vivo: `mt6685_rtc`
sob `spmi@1cc04000/mt6685_mfd`, `compatible = "mediatek,mt6685-rtc"`,
`status = "okay"`, `interrupts = <9 0>`, `interrupt-names = "rtc"`,
`base = <0x580>`, filhos `fg_init`/`fg_soc` (fuel-gauge) e `ext_32k`
(`bits = <6 1>`). Isso ancora identidade/base/IRQ — **não** prova DT,
driver, regmap SPMI nem wakeup no 7.3. O checker rejeita qualquer
desvio da âncora (base, IRQ, compatible, `prova_73=true`).

## O que o checker prova (offline)

- 3 docs coerentes (contrato/matriz/limites), chaves exatas, tipos
  fail-closed: `"false"` string, bool no lugar de int e chave extra
  reprovam.
- Calendário Gregoriano recomputado: 29/02 só em bissexto, dias/mês,
  hora/min/seg em faixa (sem leap-second inventado), epoch UTC
  conferido contra `calendar.timegm`.
- Alarme estritamente futuro em relação à amostra; drift dentro do
  teto offline de 120 s herdado do validador 6.6 (teto de triagem,
  **não** limite provado do MT6685 no 7.3 — `drift_max_s` segue
  `valor=null, provado=false`).
- Matriz 12 gates × 5 evidências = 60 células, todas
  `status=ausente, fecha_gate=false, necessaria=true`.
- 8 limites (range de ano, resolução, granularidade do alarme,
  freq ext_32k, latência de wakeup, timeout hctosys etc.) todos
  desconhecidos; inventar valor ou marcar provado reprova.

## Gates abertos (resumo)

Driver MT6685 no 7.3, DT 7.3 do RTC, base 0x580/IRQ9 no 7.3, ext_32k,
alarme/wakeup, hctosys, drift medido, range de ano, wakealarm em
suspend, regmap SPMI e gate de escrita em HW. Fechar qualquer um
exige fonte + DT + log de boot + medição HW + revisão independente.

## Como rodar

```
python3 lab/swarm/w1-73-rtc/gen_fixtures.py   # regenera docs+fixtures
python3 lab/swarm/w1-73-rtc/check_rtc.py      # rc0 PASS (NO_GO)
python3 lab/swarm/w1-73-rtc/check_rtc.py --fixture lab/swarm/w1-73-rtc/fixtures/flashable-true.json  # rc1
python3 -m pytest tests/test_swarm_w1_73_rtc.py -q
```

PASS aqui significa apenas "docs coerentes e ainda NO_GO" — nunca
autorização de flash, load ou escrita no RTC.
