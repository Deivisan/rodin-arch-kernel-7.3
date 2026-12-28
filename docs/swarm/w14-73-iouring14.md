# w14-73-iouring14 — io_uring (desenho) — kernel 7.3 rodin MT6899

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Status: **NAO-FLASHABLE**, HW=0, authorizes=false. Staging apenas; sem
push/flash/reboot/UFS. Placar 7.3 pinado 54/190 offline (contexto da
tarefa, não medido nesta lane).

## Escopo / eixo
Desenho de io_uring: presença null, SQPOLL/fixed buffers sem alegação,
interação com UFS zero-write. Nenhuma alegação de config ligada, syscall
disponível, ring criado, thread de polling ou buffer registrado.

## Desenho
- **Presença null honesto**: `iouring_presente`, `config_habilitada`,
  `syscall_disponivel`, `ring_criado`, `sqpoll_disponivel`,
  `fixed_buffers_suportados`, `fixed_files_suportados`,
  `multishot_suportado` são `None` explícito. `True` alegaria presença
  sem evidência; `False` alegaria ausência sem evidência — ambos
  reprovam. Ausência do campo também reprova.
- **SQPOLL só desenho**: modelo `design-only-sqpoll`;
  `ativo/thread_criada/aplicado/medido` false exato. Custo de CPU e
  política de idle ficam como lacuna, sem número.
- **Fixed buffers só desenho**: modelo `design-only-fixed-buffers`;
  `registrados/pinados/aplicado/medido` false exato. Fixed files idem
  como componente, nada registrado.
- **Números null**: SQ/CQ entries, CPU do SQPOLL, idle, contagem/bytes
  de fixed buffers, arquivos registrados e max workers são `None` —
  número preenchido reprova como inventado.
- **UFS zero-write por construção**: modelo `design-only-zero-write`;
  `escrita_permitida/opcode_escrita_permitido/aplicado/medido` false,
  `opcodes_escrita=[]`, `submissoes=[]`, `acoes_agora=[]`. Qualquer
  opcode de escrita, submissão ou premissa de escrita reprova.
- **Componentes**: presenca-iouring (bloqueado sem confirmação),
  ring-sq-cq, sqpoll, fixed-buffers, fixed-files,
  interacao-ufs-zero-write — desenho-não-implementado/bloqueado, com
  dependências e lacunas.
- **Cenários sintéticos** (rótulo `sintetico-nao-evidencia`, premissa de
  escrita sempre false): desconhecido → bloqueado sem confirmação;
  hipotético-ausente → bloqueado sem io_uring; hipotético-presente →
  desenho possível sem SQPOLL/fixed e zero-write. Premissa hipotética
  nunca vira alegação de presença; conclusão promovida reprova.

## Módulos (`lab/swarm/w14-73-iouring14/`, prefixo `iouring14_`)
`iouring14_model` (contexto, presença nula, números nulos, componentes,
`concluir`, `build_matrix`), `iouring14_checker` (fail-closed: vazio,
string "false"/"true", bool no lugar de int, negativo,
authorizes/flashable ≠ false estrito, hw ≠ 0, presença não-nula,
alegação SQPOLL/fixed, escrita, token proibido normalizado sem acento),
`iouring14_gen` (regenera matriz + 35 fixtures `fail-*.json`),
`iouring14_matrix.json`.

## Testes
`tests/test_swarm_w14_73_iouring14.py` — unittest.TestCase, 19 testes:
matriz válida/disco, null honesto, conclusões, authorizes/hw/flashable,
presença presente/ausente, SQPOLL, fixed buffers, números inventados,
UFS zero-write, contexto bool/negativo, promoção, contrabando
acentuado/SQPOLL, chave extra/faltante e todas as fixtures fail.

## Limite honesto / próximo passo (fora desta lane)
Nada foi medido em hardware nem emulado: io_uring pode ou não estar
habilitado no kernel 7.3 do rodin — esta lane não sabe e não alega.
Confirmar em fonte primária (defconfig/headers do 7.3) antes de lane
nova com números citados; nunca preencher null por chute, e qualquer
interação futura com UFS segue zero-write até autorização explícita
fora desta lane.
