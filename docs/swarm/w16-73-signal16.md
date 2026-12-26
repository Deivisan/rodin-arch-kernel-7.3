# Swarm w16-73-signal16 — sinais POSIX e desenho de entrega 7.3 (offline)

NAO-FLASHABLE. Veredito: `NO_GO_SIGNAL16`, `authorizes_flash=false`,
`authorizes_probe=false`, `authorizes_write=false`, `flashable=false`,
`prova_hw=0` em docs, fixtures, checker e testes. Nenhum hardware
tocado, nenhum sinal enviado, nenhum flash/reboot, nenhuma escrita em
UFS/GPT/partição, nenhum push nesta lane (staging local).

## Eixo novo
Não há lane anterior de signal na 7.3 (`docs/swarm/*signal*` e
`lab/swarm/*signal*` vazios na base `4132b3f`). Esta lane modela
**sinais POSIX como taxonomia + desenho de entrega, com presença
`null` e entrega nunca alegada**: nenhum número de sinal, máscara
inicial, limite de fila realtime, latência, ordem de entrega ou
handler registrado é afirmado para o rodin/MT6899. Desenhar a
semântica genérica ≠ gerar ≠ enfileirar ≠ entregar no aparelho.

## O que entrega
1. **Matriz** (`matriz-sinais.json`): 6 classes — `standard`
   (coalesce, não enfileira), `realtime` (enfileira, não coalesce),
   `sincrono_falha`, `job_control`, `terminacao` e `usuario`. Todas
   com `presente_rodin=null`, `provado_rodin=false`,
   `entrega_alegada=false`, `numero_rodin=null` (numeração é
   dependente de arquitetura/ABI, não se inventa) e
   `latencia_entrega=null`; `sinal_presente_rodin=null` e
   `entrega_rodin=null`.
2. **Desenho de entrega** (`desenho-entrega.json`): etapas em ordem
   obrigatória — geração → registro pendente → checagem de
   máscara/bloqueio → seleção do pendente → aplicação da disposição
   → handler ou ação padrão → retorno/sigreturn → falha bloqueia
   alegação de entrega. Disposições de desenho `padrao`, `ignorar`,
   `handler`, `bloquear_mascara`; regra genérica de desenho:
   `SIGKILL`/`SIGSTOP` não mascaráveis/ignoráveis no modelo (nome
   genérico, não presença afirmada). `habilitado_rodin=false`,
   `handler_registrado_rodin=false`, `validacao_presente=false`,
   `mascara_inicial_rodin=null`, `limite_fila_rodin=null`,
   `ordem_entrega_alegada=false`.
3. **Semântica** (`semantica.json`): 6 regras — standard coalesce,
   realtime enfileira, bloqueado fica pendente, kill/stop não
   mascaráveis, handler só async-signal-safe e siginfo não é prova
   de entrega — todas com ação em violação
   `bloquear_alegacao_entrega`, `executado_rodin=false`,
   `resultado_rodin=null`, `bypass_permitido=false`.
   `coalescencia_e_fila=false`, `entrega_garante_ordem=false`,
   `handler_seguro_para_tudo=false` e
   `sinal_e_mensagem_confiavel=false`: sinal não é fila confiável
   nem canal de mensagem ordenado.
4. **Proibições** (`proibicoes.json`): 15 bloqueadas — alegar
   entrega/presença sem prova, inventar número/latência/limite de
   fila, alegar ordem, tratar standard como fila ou realtime como
   coalesce, mascarar/ignorar kill/stop, enviar sinal ou instalar
   handler no aparelho, bypass de máscara, handler como seguro para
   tudo, siginfo como prova e desbloquear sem validação.

## Checker e testes
Módulos únicos prefixados `signal16_` (`signal16_modelo.py`,
`signal16_checker.py`). Checker fail-closed multi-doc (4 docs):
chaves exatas, bools estritos (`0`/`"false"` não passam;
`prova_hw=false` não é `0`; `entrega_alegada=0` não é `false`),
ordem/conjunto exatos de classes/etapas/regras/proibições, modelo
`pendentes_modelo` (standard coalesce em 1 pendente, realtime
enfileira; entrada inválida/bool/negativa ⇒ 0),
`disposicao_permitida_desenho` (kill/stop só `padrao`; desconhecido
⇒ false) e `entrega_pode_ser_alegada` (só validação `true` + prova
HW inteira positiva; aqui sempre false), cross-checks (matriz exige
proibição de alegar entrega e de afirmar presença; etapas exigem
proibição de enviar sinal; regras exigem proibição de bypass) e
anti-contrabando em texto livre (alegação de presença/entrega/uso
real). Saída sempre `authorizes_*=false`,
`signal_rodin_proven=false`, `entrega_alegada=false`, `prova_hw=0`;
rc 0=PASS_NO_GO, 1=FAIL, 2=erro. 41 fixtures negativas em
`fixtures/`, todas FAIL com o código esperado.

```bash
python3 -B lab/swarm/w16-73-signal16/signal16_checker.py
python3 -B -m unittest tests/test_swarm_w16_73_signal16.py -v
```

## Próximos passos (fora desta lane)
Só com fonte primária (headers/ABI da arquitetura e do vendor) algum
número ou presença pode sair de `null`, e só com observação em janela
autorizada + revisão independente alguma entrega pode ser alegada —
latência e ordem derivam dessa medição, nunca o contrário. Executar
qualquer ação proibida exige autorização explícita do Deivison.
