# w10-73-devfreq10 (7.3, offline HW=0, NAO-FLASHABLE) — devfreq DDR/GPU

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Owns: `lab/swarm/w10-73-devfreq10/**`, `docs/swarm/w10-73-devfreq10.md`,
`tests/test_swarm_w10_73_devfreq10.py`. Zero HW/flash/reboot/UFS/push/merge.
Invariantes: `flashable=false`, `executar=false`, `authorizes=false`,
`enable_liberado=false`, `hw_validado_pct=0`, `acoes_agora=[]`,
placar 54/190 (sem inflar). Teto: desenho, pedir revisao, enable proibido.

## Eixo novo vs opp/gpu anteriores

Lanes opp trataram cpufreq (endpoints CPU, LUT CSRAM, dono cpufreq-hw x
cpufreq-dt, intake de coleta). Esta lane nao repete cpufreq: desenha o
**devfreq de dois dominios nao-CPU** — `ddr-emi` (memoria DDR) e
`gpu-mali` (GPU) — e o contrato de governor deles. Nenhuma frequencia
DDR/GPU consta nas fontes lidas desta lane, logo **frequencias null**:
`frequencias_hz=null`, `frequencia_min_hz=null`,
`frequencia_max_hz=null`, `opp_tabela=null`, `tensao_uv=null`,
`polling_ms=null`, `upthreshold_pct=null`, `downdifferential_pct=null`,
`compatible=null`, `driver=null`, `governor_selecionado=null`,
`node_status=desenho-disabled` nos dois dominios. Inventar degrau,
teto, tensao ou threshold e defeito de fixture, nao desenho.

## Governors (genericos, nao provados no rodin)

Conhecidos genericos upstream citados so como vocabulario:
`passive`, `performance`, `powersave`, `simple_ondemand`, `userspace`.
`selecionado=null`, `provado_rodin=false`. `performance`/`userspace`
sem frequencias com fonte seriam chute com risco termico/estabilidade;
`simple_ondemand` sem polling/thresholds medidos idem; `passive` exige
pai (ex.: devfreq pai/firmware) nao inventariado. Nenhum e recomendado
aqui — selecao e decisao futura com gates provados + OK explicito.

## Matriz e gates

Matriz 2 dominios x 3 evidencias (`nenhuma`/`sintetica`/`qemu`), toda
celula bloqueada (`bloqueado-ddr-sem-frequencias-nem-dono` /
`bloqueado-gpu-sem-frequencias-nem-dono`); evidencia sintetica/qemu
acrescenta `evidencia-nao-prova-hw` e nunca prova HW. Gates (ordem
travada, todos `provado=false`, `evidencia=null`):
`inventario-ro-rodin`, `frequencias-com-fonte-primaria`,
`tensao-por-opp-com-fonte`, `thermal-cooling-provado`,
`dono-unico-devfreq` (firmware DVFS x driver mainline, por dominio),
`ok-explicito`. Gate provado nesta lane = erro do checker: prova vem
de lane/boot autorizado separado.

Proibidos incluem escrita de governor/min/max/polling, set-freq,
enable DDR/GPU, tabela OPP inventada, sysfs-write, flash/fastboot/
reboot/slot-switch/suspend/ufs-write.

## Checker, parsers, fixtures, testes

Modulos prefixados `devfreq10_`: `devfreq10_modelo.py` (decidir/matriz,
nunca autoriza), `devfreq10_parsers.py` (intake futuro sintetico:
frequencias inteiras monotonicas sem duplicar, governors conhecidos,
threshold 0..100 — parser aceitar nao prova frequencia rodin),
`devfreq10_checker.py` fail-closed: bool/int exatos (`0`/`"false"`/
float/bool-como-int rejeitados), allowlist de chaves, conjuntos e ordem
exatos de dominios/governors/gates/proibidos/matriz, nulls obrigatorios,
evidencia vazia (`proveniencia/sha256/rc=null`, `amostras=[]`), scan de
contrabando em strings. Fixtures: 33 negativas de 1 defeito; `run.sh`
confere rc. Testes: 16 em `tests/test_swarm_w10_73_devfreq10.py`.

```sh
sh lab/swarm/w10-73-devfreq10/run.sh
python3 -B -m unittest tests/test_swarm_w10_73_devfreq10.py -v
```

## Fora desta lane

Coleta HW read-only de frequencias DDR/GPU, fonte primaria de
compatible/driver/OPP/tensao, thermal/cooling, dono unico por dominio
e qualquer enable: exige OK explicito externo, gradual, com thermal.
