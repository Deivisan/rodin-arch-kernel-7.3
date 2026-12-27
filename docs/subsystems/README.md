# Docs por subsistema — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Arquivos por subsistema: 22 `.md` nesta pasta, dos quais 21 estão no `EXPECTED` do checker (1 arquivo extra fora do EXPECTED),
cada um referenciando compatible, linha exata do rodin_defconfig e
teste reais. Papel sozinho nao conta: a dimensao doc so e provada
quando `scripts/check-rodin-doc-cells.py` roda no CI (`ci-guardas`, pos-split ci-*; nao existe mais `mini-build.yml`) e valida as 21 referencias do EXPECTED
contra DTS/binding, defconfig e testes da arvore, sem double-count
entre subsistemas. Rodar local: `python3 scripts/check-rodin-doc-cells.py`.
