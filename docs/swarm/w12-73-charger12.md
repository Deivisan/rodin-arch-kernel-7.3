# w12-73-charger12 (7.3, offline HW=0, NAO-FLASHABLE) — IgnorePkg pendente travado

Owns: `lab/swarm/w12-73-charger12/**`, `docs/swarm/w12-73-charger12.md`,
`tests/test_swarm_w12_73_charger12.py`. Staging sem push/flash/reboot/
UFS/escrita nesta lane. Veredito: `NO_GO_LOAD`, `prova_hw=0`,
`authorizes=false`, `executar=false`, `carga_autorizada=false`,
`flashable=false` sempre.

## Eixo novo (não repete as lanes anteriores)

- `w1-73-charger`: gates × evidência, estados, limites `valor=null`.
- `w3-73-charger3`: transições entre estados e fault-recovery.
- `w7-73-charger7`: arbitragem charger↔gauge de fim de carga.

Nenhuma trata o vetor **upgrade de pacote**: num Arch, um upgrade
rotineiro pode trocar kernel/firmware/stack PD/userspace que tocam
charger sem nenhuma lane de HW ser aberta — a pendência some por
efeito colateral. Esta lane desenha só a trava de empacotamento:
categorias de pacote que tocam charger ficam em **IgnorePkg
pendente travado** enquanto `prova_hw=0`. Não-objetivos: editar
pacman.conf, remover item do IgnorePkg, fazer upgrade, carregar,
afirmar nome/versão real de pacote no rodin/MT6899 7.3 (os ids são
categorias de desenho; inventariar o nome real é lacuna nomeada).

## Regras de desenho auditadas

1. **Pendência fora da linha = falha**: `ignorepkg_linha` tem de ser
   exatamente `IgnorePkg = <5 categorias em ordem de revisão>` —
   item pendente ausente da linha (upgrade acidental) ou item extra
   (trava inventada) bloqueiam igual.
2. **IgnorePkg adia, não prova**: o mecanismo é só `ignorepkg`;
   `holdpkg`/outro não é aceito como equivalente, e estar travado
   não promove evidência (`evidencia=ausente` em todas).
3. **Desbloqueio exige os três, nesta ordem**: fonte primária 7.3,
   revisão independente e OK explícito do Deivison. Faltar um —
   inclusive o OK — bloqueia; nesta lane `remover_autorizado=false`
   e `upgrade_autorizado=false` são invariantes mesmo assim.
4. **Ordem e risco fixos do modelo**: kernel/firmware `critico`,
   TCPC-PD/gauge `alto`, userspace `medio`; rebaixar risco, trocar
   ordem de revisão ou duplicar/omitir/inventar entrada bloqueia.
5. Toda entrada carrega `motivo` e `lacuna` não-vazios; campo extra
   (inclusive numérico contrabandeado) bloqueia — chaves exatas.

## Checker e fixtures

`charger12_check.py` (+ `charger12_model.py`, módulos únicos
prefixados `charger12_`) fail-closed: flags só `False` estrito
(`"false"`/`0`/`1` bloqueiam), `prova_hw` inteiro 0 (bool bloqueia),
`acoes_agora=[]`, proibidos ⊇ {carga, remover-ignorepkg,
upgrade-pacote-charger, editar-pacman-conf, pd-request, pps,
ilim-write, ichg-write, gauge-write, fault-clear, offmode, flash,
reboot, ufs-write} sem duplicar, varredura de tokens de execução
normalizada sem acento/caixa e de identificador proibido (IP de
tailnet/caminho home) em qualquer campo. Teto:
`IGNOREPKG_PENDENTE_TRAVADO_PEDIR_REVISAO_CARGA_PROIBIDA`; senão
`BLOQUEADO_CHARGER12_IGNOREPKG_TRAVADO_SEM_CARGA` + bloqueadores.
Exit 0 só no teto, 1 bloqueado, 2 erro de leitura/uso. Saída sempre
com `authorizes=false`.

Fixtures: 1 pass + 30 fails de 1 defeito (authorizes true/`"false"`,
executar 0, carga/flashable, prova_hw 1/bool, rótulo removido,
kernel errado, mecanismo holdpkg, linha sem pendente/com extra,
ação agora, proibidos sem remover/duplicado, entrada
ausente/duplicada/desconhecida, estado desbloqueado, evidência
promovida, remover/upgrade autorizados, lacuna vazia, desbloqueio
sem OK, risco rebaixado, ordem trocada, campo extra numérico/no
plano, token de execução e token acentuado).

```bash
python3 -B lab/swarm/w12-73-charger12/charger12_check.py lab/swarm/w12-73-charger12/fixtures/pass-ignorepkg-travado.json
python3 -B -m unittest tests/test_swarm_w12_73_charger12.py -v
bash lab/swarm/w12-73-charger12/run.sh
```

## Gates futuros (fora desta lane)

1. Offline: inventariar nomes reais de pacote/kernel/firmware 7.3
   que tocam charger+TCPC+gauge e mapear cada um a uma categoria.
2. Só lane separada com OK explícito do Deivison discute remover
   qualquer item do IgnorePkg ou qualquer HW; até lá a pendência
   segue travada e carga segue proibida.
