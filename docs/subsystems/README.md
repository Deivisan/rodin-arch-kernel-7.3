# Docs por subsistema — rodin MT6899 (Linux 7.3)

Estado: **NAO-FLASHABLE, HW=0.** Um arquivo por subsistema (21),
cada um referenciando compatible, linha exata do rodin_defconfig e
teste reais. Papel sozinho nao conta: a dimensao doc so e provada
quando `scripts/check-rodin-doc-cells.py` roda no CI (job mini de
`.github/workflows/mini-build.yml`) e valida as 21 referencias
contra DTS/binding, defconfig e testes da arvore, sem double-count
entre subsistemas. Rodar local: `python3 scripts/check-rodin-doc-cells.py`.
