# Swarm w13-73-checkpatch13 — desenho do ratchet: estados e transacao (offline)

NAO-FLASHABLE. `authorizes=false`, `hw=0`, `prova_hw=0`, `vigente=false`
em docs, dados, fixtures, checker e testes. Nenhum hardware tocado,
nenhum flash, nenhuma escrita em UFS/particao, nenhum push (staging).

## Eixo novo
Lidos so `docs/swarm/w*-73-checkpatch*.md`: w1 = fundacao (script/modos
ausentes, matriz toda `ausente`); w8 = politica do ratchet (baseline
ausente, teto de delta, waivers com expiracao). Esta lane nao repete
nenhum dos dois: e o **desenho formal de como a baseline um dia
mudaria de estado** — maquina de estados, transacao de atualizacao e
invariantes com obrigacao de prova. Contagens ERROR/WARNING/CHECK
seguem `null` nos 3 documentos; zero e proibido pelo checker (zero
inventado fingiria coleta limpa).

## O que entrega
1. **Maquina de estados** (`estados-transicoes.json`): 7 estados
   (AUSENTE, COLETANDO, EM_REVISAO, VIGENTE, CONGELADA, REVERTIDA,
   INVALIDADA), estado atual e unico alcancado = AUSENTE, 10
   transicoes desenhadas com guarda. Unico caminho para VIGENTE e
   EM_REVISAO + log + revisao independente; AUSENTE->VIGENTE e
   proibido no grafo; toda transicao exige log e nenhuma autoriza
   flash. Saidas de VIGENTE (congelar/invalidar) exigem revisao.
2. **Transacao de atualizacao** (`transacao-atualizacao.json`): fases
   PREPARAR/VALIDAR/REVISAR/CONFIRMAR/REVERTER desenhadas, fase atual
   NENHUMA (cross com AUSENTE). CAS obrigatorio mas nao implementado,
   hashes `null`; idempotencia por chave sha256(commit+fonte+versao+
   log) desenhada, nao implementada, replay sem efeito; atomicidade
   proposta (temporario + rename), nao provada, parcial nunca visivel;
   concorrencia: uma atualizacao vence o CAS, a outra reverte.
   `auto_update_ci=false`; log, revisao e rollback-com-log obrigatorios.
3. **Invariantes e monotonicidade** (`invariantes-monotonicidade.json`):
   delta maximo 0/0/0 por severidade como desenho nao-vigente, melhoria
   livre, downgrade de severidade nao e melhoria; 8 invariantes
   (null-ate-coleta, conjunto so encolhe, sem pulo de revisao, CAS,
   replay, atomicidade, rollback exato, nunca autoriza sozinho), todas
   `provada=false` com a obrigacao de prova que falta.

## Checker e testes
Modulos unicos `checkpatch13_transicoes.py` (grafo: pulo de revisao,
duplicada, desconhecida, auto-transicao, sem log/revisao, autoriza) e
`checkpatch13_model.py` (3 documentos + cross AUSENTE x fase/hash/
provada/vigente; contagem nao-null incluindo 0, authorizes nao-false
incluindo string, hw bool/nao-zero, rotulo, kernel, delta positivo,
implementacao inventada), CLI `checkpatch13_checker.py` rc 0/1/2.
24 fixtures sinteticas (22 negativas, 2 pass) em `fixtures/`.

```bash
python3 -B lab/swarm/w13-73-checkpatch13/checkpatch13_checker.py
python3 -B -m unittest tests/test_swarm_w13_73_checkpatch13.py -v
```

## Proximos passos (fora desta lane)
So com fonte/versao fixadas (w1), politica vigente (w8) e coleta real
com log + revisao alguma contagem sai de `null`, algum estado alem de
AUSENTE e alcancado e alguma invariante pode ser provada. Ate la:
NO_GO / NAO-FLASHABLE; desenho de ratchet nunca substitui prova de HW
nem o OK do Deivison para flash.
