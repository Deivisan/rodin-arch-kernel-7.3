<!-- NAO-FLASHABLE: nada neste PR deve ser gravado no aparelho.
     Hardware nasce disabled/fail-closed. Leia CONTRIBUTING.md. -->

## O que muda

<!-- Um tema por PR. O que entra, em quais arquivos/subsistemas. -->

## Por quê

<!-- Problema/gate que isto fecha. Linke a issue: Closes #NN -->

## Prova executada

<!-- Comando + resultado. Build, dtc, checker, teste, QEMU.
     Compile-only prova compilação, não funcionamento no aparelho. -->

- [ ] Build local ou CI verde no SHA final
- [ ] Checkers/testes da área rodados
- [ ] DTS tocado → `dtc` PASS (ou não se aplica)

## O que NÃO foi provado

<!-- Limites honestos: sem hardware, sem provider, parcial etc. -->

## Travas conferidas

- [ ] Nenhum `status = "okay"` novo sem provider provado e OK do mantenedor
- [ ] Nenhum segredo/token/IP pessoal/caminho local no diff
- [ ] Docs/espelhos atualizados no mesmo lote (subsistema, README/testes se o placar mudou)
- [ ] Nenhum binário/imagem fora da allowlist de higiene
