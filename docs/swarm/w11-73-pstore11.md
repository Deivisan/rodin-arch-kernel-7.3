# w11-73-pstore11 — pstore/ramoops desenho (rodin MT6899, kernel 7.3)

- Status: **NAO-FLASHABLE**, HW=0, authorizes=false.
- Eixo novo: nenhum doc anterior `w*-73-*pstore*`/`w*-73-*ramoops*`
  existia no repo no momento da leitura (escopo estreito).
- Staging only, sem push e sem qualquer escrita em aparelho.

## Desenho

pstore com backend ramoops guardaria logs de panic/console/ftrace/pmsg
numa região de RAM reservada (`reserved-memory`) que sobrevive a reboot
quente. Para isso seriam necessários, no futuro e com prova:

1. endereço e tamanho reais da região (vendor/downstream ou upstream),
   sem colidir com carve-outs de modem/SCP/TEE já existentes no MT6899;
2. repartição record/console/ftrace/pmsg somando ≤ região, alinhada 4K;
3. decisão de ECC e de `mem-type`/persistência entre boots;
4. nó DT só então, com status validado em hardware pelo dono.

## Região null, nunca escrever

- Região = null: `region`/`region_base`/`region_size` são `None`.
  Nenhum endereço é inventado nesta lane — inventar carve-out pode
  corromper memória de outro subsistema.
- Tamanhos record/console/ftrace/pmsg e ECC também `None`.
- Nó DT `absent` (ou `disabled`); nenhum compatible instanciado.
- Nunca escrever: sem escrita em persistent store, sem trigger de
  panic, sem sysfs, sem claim de reserved-memory. O guard
  (`pstore11_guard`) recusa toda tentativa com `PermissionError`.
- `pstore11_layout` só confere aritmética hipotética fornecida pelo
  chamador; não atribui região nem autoriza nada.

## Arquivos (owns)

- `lab/swarm/w11-73-pstore11/pstore11_design.py` — modelo + validador fail-closed
- `lab/swarm/w11-73-pstore11/pstore11_guard.py` — recusa de escrita/panic/região
- `lab/swarm/w11-73-pstore11/pstore11_layout.py` — aritmética hipotética
- `docs/swarm/w11-73-pstore11.md` — este doc
- `tests/test_swarm_w11_73_pstore11.py` — unittest (≥12 casos, ≥12 negativos)

## Próximo passo (fora desta lane)

Obter a região real de fonte verificável e aprovação explícita do
dono antes de qualquer nó DT ou escrita. Até lá: design-only.
