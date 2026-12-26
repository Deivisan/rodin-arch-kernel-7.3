# Gates G0–G5 — checker único (kernel 7.3 rodin)

**NAO-FLASHABLE, HW=0, ENABLE_ALLOWED=0.** Entrypoint canônico:
`scripts/check-rodin-gates-g0-g5.py`. Os checkers de manifesto/matriz
antigos (w1/w8/w13 em `lab/swarm/`) são histórico de lane e **não**
decidem enable: papel não fecha gate. Este checker valida a fonte
real e só tem um veredito possível, `BLOQUEADO-NAO-FLASHABLE`.

| Gate | Invariante checado na fonte | Estado |
|---|---|---|
| G0 inventário | AGENTS/roadmap/board com NAO-FLASHABLE, `HW 0/190`, compatible `xiaomi,rodin`+`mediatek,mt6899`, defconfig presente, nenhum gate promovido no roadmap | parcial |
| G1 DT | exatamente 1 `status = "okay"` em todo o DTS — o `&uart0` do board; resto `disabled` (≥50), sem `/delete-*`, sem `status="ok"` | em curso |
| G2 clocks/power/IOMMU | todo `*_ENABLE_ALLOWED` definido como `0` literal em drivers/include/arch, sem `#undef`, sem `CONFIG_*ENABLE_ALLOWED`, providers de clock/power `disabled` no board | aberto |
| G3 drivers/firmware | labels críticos (storage/UFS, GPU, USB, áudio, consys/wifi/bt, touch, SPMI/PMIC, watchdog) `disabled` no board; sem `request_firmware` nos drivers | aberto |
| G4 userspace/térmica/OPP | `mt6899-opp-cpufreq.dtsi` todo `disabled`, sem `CONFIG_ARM_MEDIATEK_CPUFREQ`/`CONFIG_CPUFREQ_DT` `=y/=m`, `LOCALVERSION` com `nao-flashable` | aberto |
| G5 flash | nenhum comando/ferramenta de flash ou escrita em `scripts/*.sh` (scan normalizado: acento/zero-width não disfarça), nenhuma promoção `flashable/authorizes/enable_allowed/hw` em AGENTS/roadmap/board | BLOQUEADO |

Regras fail-closed:

- `ENABLE_ALLOWED=0` e `HW=0` são constantes do checker: não há
  flag (`--enable` reprova no argparse), manifesto nem env que
  levante — `ENABLE_ALLOWED=1` no ambiente reprova.
- Exit 0 = invariantes valem **e** gates seguem não cumpridos
  (`gates_cumpridos: []`). Nunca autoriza enable/flash/reboot/UFS;
  isso exige G0–G4 com prova + OK explícito do Deivison, fora daqui.
- Exit 2 = qualquer invariante quebrado, com `FAIL Gx: motivo` no
  stderr e o JSON completo no stdout.
- Fora do scan, de propósito: `lab/` e `tests/` (fixtures negativas
  contêm o contrabando) e `patches/` (histórico). Fonte escaneada:
  DTS/DTSI, configs, `drivers/`, `include/`, `scripts/*.sh`,
  `AGENTS.md`, `docs/roadmap.md`. Symlink ou arquivo >2 MiB reprova.
- Promover gate no roadmap (ex.: G5 `PASS`, `HW 12/190`) sem mudar a
  fonte reprova: placar só sobe com prova, e a prova muda a fonte
  primeiro — aí este checker é atualizado na mesma lane, com testes.

Uso:

```sh
python3 scripts/check-rodin-gates-g0-g5.py            # raiz do repo
python3 scripts/check-rodin-gates-g0-g5.py --root DIR # outra árvore
python3 -m unittest tests.test_rodin_gates_g0_g5 -v
```

Base medida em 2026-12-26: `okay=1` (uart0), `disabled=229`,
`enable_allowed_defines=1` (`MT6899_SCPSYS_ENABLE_ALLOWED 0`), rc=0
`BLOQUEADO-NAO-FLASHABLE`.
