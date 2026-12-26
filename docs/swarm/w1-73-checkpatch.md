# Swarm w1-73-checkpatch — gate checkpatch Linux 7.3, fundacao (offline)

NAO-FLASHABLE. Veredito: `NO_GO_LOAD`, `authorizes_load=false`,
`authorizes_flash=false`, `flashable=false`, `prova_hw=0` em docs,
fixtures, checker e testes. Nenhum hardware tocado, nenhum flash,
nenhuma escrita em UFS/particao, nenhum push nesta lane (staging).

## Contexto
A metodologia 7.3 (`docs/metodologia-73.md` item 4) pede mini-build
com checkpatch, mas a arvore 7.3 atual nao traz `checkpatch.pl` nem
`.checkpatch.conf` (verificado nesta lane: so docs/lab/tests/scripts,
sem o script) — logo nao ha versao, modo, politica de
ERROR/WARNING/CHECK, semantica de exit code nem ignore-list provados
na 7.3. Checkpatch limpo, mesmo quando existir, e gate de estilo de
patch: nunca prova de HW, nunca autoriza load/flash/merge sozinho.
Herda do 6.6 apenas a exigencia ja conhecida (checkpatch no patch,
Signed-off-by) como hipotese a re-provar; na 7.3 tudo recomeca
`ausente`.

## O que esta lane entrega
1. **Matriz gate x evidencia** (`matriz-gate-evidencia.json`): 12 gates
   (script ausente, versao nao fixada, conf ausente, strict, tipos
   ERROR/WARNING/CHECK, exit code, ignore-list, patch vs file mode,
   Signed-off sem enforcement, falso positivo vendor/DTS, delta-only
   vs arvore toda, CI mini-build) x 5 evidencias (fonte,
   execucao_local, log_ci, patch_amostra, revisao_independente) = 60
   celulas, todas `ausente`, nenhuma fecha gate.
2. **Modos de execucao** (`modos-execucao.json`): 10 modos candidatos
   (patch, file, git_commit, strict, no_tree, ignore, types,
   showfile, max_line_length, summary_file), nenhum provado na 7.3,
   nenhum autoriza merge, politica `nao_definida`;
   `modo_atual=desconhecido`.
3. **Supressoes desconhecidas** (`supressoes-desconhecidas.json`):
   10 categorias candidatas (whitespace, line_length, signed_off_by,
   commit_message, dts_style, macro_style, printk_style, spelling,
   typedef, volatile) — todas `valor=null`, `justificada=false`,
   `provada=false`. Supressao sem justificativa registrada nao entra.

## Checker e testes
`check_checkpatch.py` valida os 3 documentos em conjunto (cross: modo
desconhecido exige gate PATCH_VS_FILE; supressao desconhecida exige
IGNORE_LIST; modo nao provado exige CHECKPATCH_PL_AUSENTE). Anti-
bloqueio: `prova_hw` tem de ser `int 0` (bool/string/negativo falham),
`authorizes_*` tem de ser `false` booleano (string "false" falha),
rotulo vazio falha. Saida sempre com `authorizes_load=false` e
`authorizes_flash=false`; rc 0=PASS_NO_GO, 1=FAIL, 2=erro.
22 fixtures adversariais em `fixtures/` (autorizar load/flash/merge,
tirar/vaziar rotulo NAO-FLASHABLE, inventar prova HW/modo/supressao,
fechar celula, remover gate/celula/modo, lane/kernel 6.6...), todas
devem FAIL com o codigo esperado.

```bash
python3 -B lab/swarm/w1-73-checkpatch/check_checkpatch.py
python3 -B -m unittest tests/test_swarm_w1_73_checkpatch.py -v
```

## Proximos passos (fora desta lane)
Fixar fonte/versao do checkpatch.pl da base 7.3, definir conf +
politica ERROR/WARNING/CHECK + delta-only, rodar em patch-amostra e
no CI mini-build com log — so entao alguma celula pode sair de
`ausente`, com revisao independente. Ate la: NO_GO_LOAD /
NAO-FLASHABLE, e checkpatch nunca substitui prova de HW nem o OK do
Deivison para flash.
