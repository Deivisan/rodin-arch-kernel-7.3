# w7-73-charger7 (7.3, offline HW=0, NAO-FLASHABLE) — arbitragem charger↔gauge

Owns: `lab/swarm/w7-73-charger7/**`, `docs/swarm/w7-73-charger7.md`,
`tests/test_swarm_w7_73_charger7.py`. Sem push/flash/reboot/UFS/escrita
nesta lane (staging). Veredito: `NO_GO_LOAD`, `prova_hw=0`,
`authorizes=false`, `executar=false`, `carga_autorizada=false` sempre.
Gauge **bq28z610 é hipótese herdada do 6.6, não provada no 7.3** —
nenhuma prova de HW do 6.6 é importada.

## Eixo novo (não repete as lanes anteriores)

- `w1-73-charger`: gates × evidência, estados de carga, limites
  desconhecidos (AICR/ICHG/VCHG/IEOC… `valor=null`).
- `w1-73-battery`: sinais da célula (SOC/SOH/NTC…), limiares,
  acoplamento charger↔FG como gate.
- `w3-73-charger3`: transições entre estados e fault-recovery.

Nenhuma decide **quem tem autoridade para declarar fim de carga**
quando charger e gauge discordam — ex.: charger vê taper atingido mas
o gauge vê SOC abaixo de full / IBAT acima do taper; gauge vê SOC=full
mas temperatura fora da janela; telemetria velha ou implausível
sustentando qualquer dos lados. Esta lane modela só essa arbitragem:
autoridade de terminação, prioridade de vetos e frescor/plausibilidade
da telemetria. Não-objetivos: carregar, terminar carga, escrever no
gauge/charger, learning cycle, calibrar SOC, afirmar limiar numérico
sem fonte primária 7.3 (os limites de frescor do plano são orçamento
de desenho, não medição).

## Regras de desenho auditadas

1. **Fonte única por sinal**: SOC/VBAT/IBAT/temp_gauge só do gauge;
   taper_ieoc/charger_status só do charger. Charger não mede SOC;
   gauge não mede o taper do loop de carga.
2. **Frescor relativo**: status ≤ IBAT ≤ temp ≤ VBAT ≤ SOC (e taper ≤
   SOC); idade acima do limite = telemetria stale e bloqueia.
3. **Veto com prioridade fixa** (menor = mais forte): temperatura (1)
   > VBAT (2) > fault do charger (3) > taper não atingido (4) > SOC
   abaixo de full (5) > IBAT acima do taper (6) > stale (7) >
   implausível (8). Segurança térmica/elétrica vence "full".
4. **Desconhecido veta igual a ativo**: sem prova não libera; o
   `veto_vigente` tem de ser o candidato ativo/desconhecido de maior
   prioridade, calculado pelo checker — plano não escolhe o veto.
5. **Invariante da lane**: `terminacao=proibida` e
   `autoridade_full=nenhuma` mesmo se todos os vetos estivessem
   inativos (`prova_hw=0`). Nenhuma fonte declara full aqui.
6. Toda telemetria/veto/decisão carrega `lacuna` não-vazia nomeando o
   que falta provar; lacuna vazia bloqueia.

## Checker e fixtures

`charger7_check.py` (+ `charger7_model.py`, módulos únicos prefixados
`charger7_`) fail-closed: chaves exatas no plano/telemetria/veto/
decisão (campo extra bloqueia, inclusive numérico contrabandeado),
flags só `False` estrito (`"false"`/`0`/`1` bloqueiam), `prova_hw`
inteiro 0 (bool bloqueia), idades inteiras ≥ 0 (bool/negativo
bloqueiam), proibidos ⊇ {carga, terminacao-automatica, pd-request,
pps, ilim-write, ichg-write, gauge-write, learning-cycle,
jeita-bypass, fault-clear, offmode, flash, reboot, ufs-write} sem
duplicar, sinais/vetos obrigatórios sem duplicar/desconhecer,
origem/prioridade idênticas ao modelo, varredura de tokens de
execução normalizada sem acento/caixa e de identificador proibido
(IP de tailnet/caminho home) em qualquer campo. Teto:
`ARBITRAGEM_OFFLINE_COMPLETA_PEDIR_REVISAO_CARGA_PROIBIDA`; senão
`BLOQUEADO_CHARGER7_SEM_CARGA` + bloqueadores nomeados. Exit 0 só no
teto, 1 bloqueado, 2 erro de leitura/uso. Saída sempre com
`authorizes=false`.

Fixtures: 1 pass + 27 fails de 1 defeito (authorizes true/`"false"`,
carga autorizada, prova_hw 1/bool, rótulo removido, gauge "provado",
ação agora, proibidos sem carga, campo extra numérico, stale,
implausível, fonte errada, sinal ausente/duplicado, idade
negativa/bool, frescor invertido, lacuna vazia, veto
ausente/prioridade/origem errados, veto vigente errado, terminação
permitida, autoridade do gauge, token de execução, kernel errado).

```bash
python3 -B lab/swarm/w7-73-charger7/charger7_check.py lab/swarm/w7-73-charger7/fixtures/pass-arbitragem-offline.json
python3 -B -m unittest tests/test_swarm_w7_73_charger7.py -v
bash lab/swarm/w7-73-charger7/run.sh
```

## Gates futuros (fora desta lane)

1. Offline: inventariar fonte/DT 7.3 de charger e do gauge (confirmar
   ou refutar bq28z610 no 7.3), faixas de plausibilidade e janela
   térmica com fonte primária.
2. Só lane separada com OK explícito do Deivison discute qualquer HW;
   carga e terminação seguem proibidas até decisão dele em contrário.
