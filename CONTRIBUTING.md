# Contribuindo — rodin-arch-kernel-7.3

Kernel Linux 7.3 (mainline-style) para Arch Linux ARM no POCO X7 Pro
(`rodin`, MediaTek MT6899). Este repositório quer ser referência de bringup
honesto: número só sobe com prova, e o que não foi provado é dito como tal.

> [!CAUTION]
> **NAO-FLASHABLE.** Nada aqui deve ser gravado no aparelho. Zero flash,
> zero reboot de teste, zero escrita em UFS/GPT/partições e zero playback
> DL0/FS19xx até os gates fecharem **e** houver OK explícito do mantenedor
> nomeando a ação. Hardware nasce `disabled` e fail-closed.

## Antes de começar

- Leia o [README](README.md) (status, placar auditado e travas) e a
  [receita de build](docs/BUILD.md): clonar só este repositório compila,
  com internet na primeira vez (download pinado do upstream) e toolchain
  clang/cross aarch64.
- Veja o [roadmap](docs/roadmap.md), o
  [mapa de subsistemas](docs/subsystems/README.md) e o
  [histórico de PRs](docs/PRs.md) para não duplicar lane já absorvida.
- Procure nas issues abertas; gate e hardware começam por issue.

## Regras da casa

1. **Main única.** Trabalho entra consolidado em lote, CI verde no mesmo
   SHA. Lane solta sem prova não vira placar.
2. **Prova ou não conta.** Toda afirmação vem com comando executado e
   saída (build, dtc, checker, QEMU). Compile-only prova compilação, não
   funcionamento no aparelho — hardware é placar separado (0/190 hoje).
3. **Fail-closed.** Sem provider provado, o nó fica `disabled`. Nenhum
   `status = "okay"` novo sem provider, prova e OK do mantenedor.
4. **Patch real.** `git diff`/format-patch aplicável, nunca pseudo-diff.
   Commit atômico, mensagem clara, `Signed-off-by` de quem assina.
5. **Sem segredo no repo.** Nada de token, chave, `.env`, IP pessoal ou
   caminho da máquina de ninguém — a CI de guardas reprova.
6. **Documento junto.** Mudou comportamento, placar ou gate: atualize o
   doc do subsistema e os espelhos que a CI pina (README/testes) no
   mesmo lote, senão o CI quebra por espelho stale.

## Fluxo

1. Issue (bug, tarefa/gate ou hardware — templates em
   `.github/ISSUE_TEMPLATE/`) descrevendo problema, evidência e critério
   de pronto.
2. Branch curta a partir da `main`, um tema por PR.
3. Rode localmente o que der: build pela [receita](docs/BUILD.md),
   checkers/testes da área e `dtc` se tocou DTS.
4. Abra o PR preenchendo o template, incluindo limites do que não foi
   provado. CI precisa fechar verde no SHA final: PR só de
   docs/templates roda o nível leve (guardas, testes, apply-check);
   qualquer toque em kernel/DTS/defconfig/driver/patches/scripts/
   testes/workflows — ou caminho novo — roda os 7 workflows.
   Marco/release exige 7/7 no mesmo SHA, forçando os pesados via
   `workflow_dispatch` se preciso (ver docs/CI-E-RELEASE.md).
5. Revisão do mantenedor; merge só com CI verde e prova conferida.

## O que não entra

- Blob/firmware sem origem e licença claras.
- Imagem/binário novo sem passar pela allowlist de higiene da CI.
- Número de placar sem re-auditoria sobre SHA com CI completo verde.
- Qualquer instrução de flash/reboot como passo "normal" de teste.
