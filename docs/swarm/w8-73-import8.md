# w8-73-import8 (7.3, offline HW=0, NAO-FLASHABLE) — importação sem perder nem duplicar

Owns: `lab/swarm/w8-73-import8/**`, `docs/swarm/w8-73-import8.md`,
`tests/test_swarm_w8_73_import8.py`. Zero HW/flash/reboot/UFS/push/merge/
delete/force. `authorizes=false`/`flashable=false` são invariantes do
checker; esta lane **não importa nada**, só valida o plano offline e o
teto é pedir revisão.

## Eixo novo vs import anterior

`w1-73-import` (único import anterior em `docs/swarm/`) inventariou o
snapshot dos staging: totais, sha256 por arquivo e colisão de destino.
O eixo aqui é outro: **a validade do plano de cópia** dos 277 dirs
preservados declarados no dispatch —

1. **Bijeção origem→destino**: origem e destino únicos por entrada;
   destino só dentro dos owns (`lab/swarm/`, `docs/swarm/`, `tests/`);
   origem relativa sob `staging/`, sem escape/absoluto.
2. **Conservação**: `preserved_dirs=277` e `waves` (w1..w8) somando
   exatamente 277, com w8 não-vazia; `totals` idênticos às entries.
   Divergência com recontagem real exige re-inventário, nunca importar
   por cima no escuro (a distribuição por onda do example é ilustrativa
   do formato; a recontagem é gate da revisão).
3. **Sem duplicar conteúdo**: sha256 repetido entre entradas bloqueia.
4. **Idempotência no-clobber**: `copiar` só para destino ausente
   (`destino_sha256=null`); destino existente idêntico tem que ser
   `skip_identico` (reimportar = no-op); destino divergente bloqueia —
   sobrescrever nunca é ação válida.

## Checker e vereditos

`import8_checker.py` fail-closed: chaves exatas (topo/entry/totals),
flags só `False` estrito (`0`/`"false"` bloqueiam), `hw_evidence=0`
inteiro (bool bloqueia), sha256 de 64 hex, ação só
`copiar`/`skip_identico`, gate/evidência/método não-vazios e varredura
de tokens de execução/caminho absoluto/IP em qualquer campo.
`PASS` = plano offline válido p/ pedir revisão (exit 0); `BLOCK` +
bloqueadores nomeados (exit 1); erro de leitura exit 2.

Fixtures: 1 pass + 27 fails de 1 defeito (authorizes true/`"false"`/0,
flashable, HW 1/bool, preserved 276, waves soma/negativa/w8 vazia,
campo extra, entries vazias, origem/destino/conteúdo duplicados,
copiar sobre idêntico/divergente, skip divergente/sem destino, escape,
destino fora dos owns, sha curto, totals divergentes, ação
`sobrescrever`, sem gate/evidência, kernel errado).

## Gates futuros (fora desta lane)

1. Recontar os staging preservados e conferir 277 + distribuição por
   onda; divergência volta p/ re-inventário estilo w1.
2. Expandir `entries` p/ todos os arquivos e conferir sha256 no disco,
   marcando `skip_identico` onde o destino já existe idêntico.
3. Revisão humana do plano; só lane separada com OK explícito do
   Deivison copia/pusha. Esta lane nunca autoriza.
