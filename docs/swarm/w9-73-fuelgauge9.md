# w9-73-fuelgauge9 (7.3, offline HW=0, NAO-FLASHABLE) — coulomb counting e plausibilidade SoC/V/I/T

Owns: `lab/swarm/w9-73-fuelgauge9/**`, `docs/swarm/w9-73-fuelgauge9.md`,
`tests/test_swarm_w9_73_fuelgauge9.py`. Sem push/flash/reboot/UFS/escrita
nesta lane (staging local). Veredito: `NO_GO_FUELGAUGE`, `prova_hw=0`,
`authorizes=false`, `executar=false`, `calibracao_alegada=false` e
`soc_confiavel=false` sempre. O gauge **bq28z610 provado no 6.6 é só
referência histórica — não é prova no 7.3** e nenhuma prova de HW do
6.6 é importada (`gauge_status=hipotese-nao-provada-7.3`).

## Eixo novo (não repete as lanes anteriores)

- `w1-73-battery`: gates × evidência, sinais e limiares `valor=null`.
- `w1/w3-73-charger(3)`: estados/transições de carga e fault-recovery.
- `w7-73-charger7`: arbitragem charger↔gauge de fim de carga.

Nenhuma valida a **consistência interna de uma série temporal** de
telemetria. Esta lane é esse validador offline, sobre série
**sintética declarada** (`fonte=sintetica-offline` em toda amostra;
fonte de HW bloqueia): se um dia houver log real autorizado, é esta
régua que ele teria de passar antes de qualquer leitura de SoC — sem
que passar nela vire calibração. Não-objetivos: calibrar, learning
cycle, escrever no gauge, declarar SoC confiável, shutdown/terminação
por SoC, afirmar capacidade/perfil da célula ou limiar do rodin. A
capacidade de referência (5000 mAh) e as faixas/tolerâncias são
orçamento aritmético de desenho do exemplo, não medição nem perfil.

## Regras auditadas

1. **Coulomb counting**: integral trapezoidal de `ibat_ma` (sinal:
   positivo=carga, negativo=descarga) em `t_s` → mAh; delta SoC
   previsto sobre a referência tem de bater com o delta observado
   dentro de 3,0 pp. Constantes fixas no modelo: plano não alarga
   tolerância nem troca a referência para a série passar.
2. **Monotonia por sinal**: SoC não sobe descarregando nem cai
   carregando além de 0,2 pp/passo; em repouso (|I|≤50 mA) deriva
   ≤0,2 pp/passo. `modo` tem de casar com o sinal da corrente.
3. **Plausibilidade V/I/T**: envelopes de desenho (VBAT 2500–5000 mV,
   IBAT ±10000 mA, temp −20,0–80,0 °C, SoC 0–100,0%), saltos por
   passo limitados (VBAT 350 mV, IBAT 5000 mA), taxa térmica
   ≤5,0 °C/10 min e coerência grosseira V×SoC (salto ≥10 pp não
   inverte VBAT >150 mV contra o SoC). `t_s` estritamente crescente,
   dt 1–7200 s, ≥3 amostras.
4. **Calibração nunca alegada**: flags só `False` estrito
   (`"false"`/`0`/`1` bloqueiam), `prova_hw` inteiro 0 (bool
   bloqueia), proibidos ⊇ {calibracao, learning-cycle, gauge-write,
   carga, terminacao-automatica, shutdown-por-soc, flash, reboot,
   ufs-write, i2c-write, sysfs-write, soc-confiavel} sem duplicar,
   chaves exatas no plano/amostra (campo extra numérico bloqueia),
   lacuna não-vazia por amostra e geral, varredura de tokens de
   execução normalizada e de identificador proibido nas lacunas.

Teto: `COULOMB_SOC_OFFLINE_PLAUSIVEL_PEDIR_REVISAO_SEM_CALIBRACAO`;
senão `BLOQUEADO_FUELGAUGE9_SEM_CALIBRACAO` + bloqueadores nomeados.
Exit 0 só no teto, 1 bloqueado, 2 erro de leitura/uso. Saída sempre
com `authorizes=false`. Fixtures: 1 pass (descarga sintética
−500 mA × 2 h = −1000 mAh = −20,0 pp sobre a referência) + 28 fails
de 1 defeito (authorizes true/string, prova_hw 1/bool, calibração
alegada, SoC confiável, rótulo removido, gauge "provado", ações
agora, proibidos sem calibração, campo extra, SoC sobe em descarga,
coulomb diverge, VBAT/temp/IBAT implausíveis, VBAT inverte contra
SoC, taxa térmica, t não-crescente, dt excessivo, modo incoerente,
SoC fora de faixa, lacuna vazia, fonte HW, tolerância alargada,
capacidade divergente, token de execução, kernel errado).

```bash
python3 -B lab/swarm/w9-73-fuelgauge9/fuelgauge9_check.py lab/swarm/w9-73-fuelgauge9/fixtures/pass-coulomb-sintetico.json
python3 -B -m unittest tests/test_swarm_w9_73_fuelgauge9.py -v
bash lab/swarm/w9-73-fuelgauge9/run.sh
```

## Gates futuros (fora desta lane)

1. Offline: inventariar fonte/DT 7.3 do fuel gauge (confirmar ou
   refutar bq28z610 no 7.3) e perfil da célula com fonte primária.
2. Só lane separada com OK explícito do Deivison discute qualquer HW
   ou log real; calibração e SoC confiável seguem proibidos até lá.
