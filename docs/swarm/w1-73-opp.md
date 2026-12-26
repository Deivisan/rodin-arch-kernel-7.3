# w1-73-opp (7.3, offline HW0, NAO-FLASHABLE) — OPP/cpufreq MT6899

Owns: `lab/swarm/w1-73-opp/**`, `docs/swarm/w1-73-opp.md`,
`tests/test_swarm_w1_73_opp.py`. Zero HW/flash/reboot/UFS/merge/delete/
force. `executar=false`/`authorizes=false` invariantes do checker;
teto `DESENHO_COMPLETO_PEDIR_REVISAO_ENABLE_PROIBIDO`.

## Evidência base (preservado HH32, 2026-12-25 — não transfere prova HW 6.6→7.3)

Série GG Stage12 0039/0042/0049/0050/0051 + feedback HW 6.6.166-v2.
Endpoints medidos (CPUFreq 3/3, schedutil): policy0 300–2100 MHz,
policy4 400–3000 MHz, policy7 1000–3250 MHz. Tabelas
`operating-points-v2` só com endpoints, `opp-shared`, `disabled`, não
referenciadas. Binding `mediatek,mt6899-cpufreq-hw` (0049, HW DVFS
MCUPM/SVS, sem operating-points descritos); driver
`mediatek-cpufreq-hw` variante MT6899 = init hybrid mt8196 (0050).
DTS (0051): `performance-controller@c0dd360` (3 domínios 0x120),
`fdvfs@c068200`, `cpuhvfs@c0de750` (`mediatek,cpufreq-hybrid`) —
todos disabled, sem `performance-domains` nos CPUs.

RAG medido: `operating-points-v2`+mt6899 = 0 hits; `cpuhvfs`/
`cpufreq-hybrid` = 0. **Passos OPP intermediários e voltagem por OPP
não existem em fonte**: LUT em CSRAM (firmware MCUPM), voltagem
HW DVFS/SVS nos bucks MT6319, faixa 300000–1193750 µV sem valor por
OPP. `opp-microvolt` inventado = proibido (quarentena do checker).

## Matriz (resumo; íntegra em `lab/swarm/w1-73-opp/matriz.json`)

| Item | Estado | Gate |
|---|---|---|
| policy0/4/7 | desenho-disabled | G1–G4 abaixo + OK Deivison |
| binding+driver | desenho | probe exige `cpu-supply` |
| nodes DTS | desenho-disabled | enable gradual 1 policy, com thermal |
| OPP intermediários | quarentena | coleta HW read-only, nunca inventar |
| `opp-microvolt` | quarentena | fonte primária por OPP |
| stub `cpu-supply` | quarentena | decisão explícita do Deivison |
| thermal / LUT CSRAM | bloqueio | zones/trips; prova MCUPM em boot mainline |

`acoes_permitidas=[]` em toda célula. Endpoint medido no 6.6 não
prova DVFS no 7.3; driver compilar não prova LUT populada.

## Bloqueios de enable (ordem HH32, travados no checker)

1. `cpu-supply-mt6319` — probe upstream exige `cpu-supply` por CPU;
   bucks MT6319 sem nodes/driver mainline. Stub tipo mt6895 mascara
   voltagem real: decisão do Deivison, não especular.
2. `lut-csram-mcupm-nao-provada` — sem boot HW 7.3 (NAO-FLASHABLE).
3. `clocks-pll-thermal` — hw_ccf ausente, gates topckgen não
   extraídos, zero thermal-zones; DVFS sem trip é inseguro.
4. `opp-intermediarios-sem-coleta-hw` — só coleta read-only de
   `scaling_available_frequencies` por policy no 166-v2
   (Grok/Deivison), ou LUT; não inventar degraus.

## Checker e fixtures

`check_w1_73_opp.py` fail-closed: bool exato (`0`/`"false"` rejeitados),
int exato (bool/float/negativo rejeitados), conjunto exato de
policies/nodes/bloqueios/quarentena sem duplicar/desconhecer, chaves
de topo em allowlist, fontes sem caminho privado/segredo, endpoints
exatos, tudo disabled, `opp_microvolt=null`, intermediários `[]`.
Fixtures: 1 pass + 14 fails de 1 defeito; `run.sh` confere rc.
Testes: `tests/test_swarm_w1_73_opp.py` (≥12, negativos inclusos).

## Gates futuros (fora desta lane)

G1 cpu-supply MT6319 resolvido · G2 LUT CSRAM provada · G3
clocks/PLL + thermal · G4 coleta HW read-only dos OPPs · G5 OK
explícito do Deivison p/ enable gradual de 1 policy com thermal.
Sem G1–G5, enable segue proibido.
