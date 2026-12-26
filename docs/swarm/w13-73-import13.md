# w13-73-import13 (7.3, offline HW=0, NAO-FLASHABLE) — staging preservado, plano no-clobber

Owns: `lab/swarm/w13-73-import13/**`, `docs/swarm/w13-73-import13.md`,
`tests/test_swarm_w13_73_import13.py`. Zero HW/flash/reboot/UFS/push/merge/
delete/force. `authorizes=false`/`flashable=false`/`executar=false` são
invariantes; esta lane **não importa, não apaga e não move nada** — o teto
é pedir revisão. Scan restrito a esta lane (sem varrer outros staging).

## Eixo novo vs import anteriores

`w1-73-import` inventariou o snapshot (totais/sha/colisão) e
`w8-73-import8` validou a bijeção origem→destino e a conservação dos
dirs declarados. O eixo aqui é a **preservação provada + execução
ordenada e atômica** do plano, quando um dia for revisado:

1. **Preservação**: `preservation={mode:preservado, delete/move/rename/
   overwrite=false}` (só `False` estrito) e, por entry,
   `sha256_antes == sha256_depois` com `preservado=true` — o staging de
   origem continua intacto depois do plano; divergência de sha bloqueia.
2. **No-clobber**: `copiar` só para destino ausente
   (`destino_sha256=null`); destino existente idêntico é `skip_identico`;
   destino divergente bloqueia. `sobrescrever` não é ação válida.
3. **Ordem topológica contígua**: `ordem` é exatamente `1..N` (buraco =
   entry perdida), `depende_de` só aponta para origem conhecida com
   ordem menor (self/desconhecida/futura = ciclo, bloqueia).
4. **Lotes atômicos tudo-ou-nada**: `atomicidade=tudo_ou_nada`,
   `parcial_autorizado=false`; `lote` não-decrescente na ordem, começa
   em 1 e avança no máximo 1 — conflito num lote derruba o plano inteiro,
   nunca importa metade.

## Checker e vereditos

`import13_checker.py` (+ `import13_plan.py`) fail-closed: chaves exatas
(topo/preservation/entry/totals), flags só `False` estrito, `hw_evidence=0`
inteiro (bool bloqueia), origem relativa sob `staging/` sem escape,
destino só nos owns (`lab/swarm/`, `docs/swarm/`, `tests/`), origem e
destino únicos, sha256 de 64 hex, `totals` idênticos às entries
(incl. `preservados == entries`), proibidos ⊇ {push, merge, flash,
reboot, UFS, delete-branch, force-push, importar-sem-revisao,
sobrescrever, apagar-staging, mover-staging, importacao-parcial} sem
duplicar, `acoes_agora=[]`, gate/evidência/método não-vazios e varredura
de tokens de execução/IP/path absoluto. Teto:
`INVENTARIO_PRESERVADO_NO_CLOBBER_PEDIR_REVISAO_IMPORT_PROIBIDO` (exit 0);
senão `BLOQUEADO_IMPORT13_SEM_REVISAO` + bloqueadores nomeados (exit 1);
erro de leitura exit 2. `plano_exemplo.json` é ilustrativo do formato
(3 entries, 2 lotes) — expandir p/ o inventário real é gate da revisão,
com recontagem na hora, nunca por cima no escuro.

Testes: 1 pass + 29 negativos de 1 defeito (flags/HW/parcial, preservação
delete/move, sha antes≠depois, não-preservado, clobber, skip divergente/
ausente, sobrescrever, duplicados, escape, fora dos owns, ordem com
buraco, dependência futura/desconhecida, lote com salto/regressão,
totals, campo extra, proibidos incompletos, método com comando, kernel
errado, ações agora).

## Gates futuros (fora desta lane)

1. Re-inventariar os staging preservados no momento da revisão e expandir
   `entries` com sha conferido no disco (antes==depois).
2. Marcar `skip_identico` onde o destino já existe idêntico; qualquer
   destino divergente para o lote inteiro p/ decisão humana.
3. Só lane separada com OK explícito do Deivison copia/pusha, lote a lote
   na ordem declarada; esta lane nunca autoriza.
