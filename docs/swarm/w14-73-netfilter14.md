# w14-73-netfilter14 — netfilter/nftables (desenho) — kernel 7.3 rodin MT6899

> **Registro histórico (superseded):** o placar citado neste arquivo, 54/190 stale, é da época da lane; o vigente é **85,26% @04c4667 (162/190 @04c4667)**, teto 88,95% @04c4667, HW=0 — ver `docs/GATES-E-PLACAR.md`.

Status: **NAO-FLASHABLE**, HW=0, authorizes=false. Staging apenas; sem
push/flash/reboot/UFS. Placar 7.3 pinado 54/190 offline (contexto da
tarefa, não medido nesta lane).

## Escopo / eixo novo
Desenho de filtragem de pacotes (netfilter/nftables), sem duplicar
wireguard14: nenhum túnel, chave, peer ou interface virtual aqui — o
checker reprova até o token desse eixo contrabandeado na matriz.
Nenhuma regra é aplicada nem alegada nesta lane.

## Desenho
- **Presença null honesto**: `netfilter_presente`, `nftables_presente`,
  `conntrack_presente`, `nat_presente`, `modulo_carregado`,
  `tabela_ativa` são `None` explícito. `True` alegaria presença sem
  evidência; `False` alegaria ausência sem evidência — ambos reprovam.
  Ausência do campo também reprova (null explícito ≠ campo esquecido).
- **Sem regra aplicada/alegada**: `regras_aplicadas=[]`,
  `tabelas_aplicadas=[]`, `acoes_agora=[]`; desenho com
  `aplicado/medido=false` exato. Lista não-vazia, comando de criação
  contrabandeado ou alegação de tráfego filtrado reprovam.
- **Números só desenho null**: prioridade de hook, tamanho/timeout de
  conntrack, limite de set, cadeias por tabela e regras por cadeia são
  `None` — número preenchido reprova como inventado. Únicos números da
  matriz: placar 54/190 do contexto da tarefa.
- **Componentes**: nf-core (bloqueado sem confirmação de presença),
  nftables, hooks-cadeias, conntrack, nat (depende de conntrack +
  hooks-cadeias), sets-mapas, log-auditoria — todos
  desenho-não-implementado/bloqueado, com dependências e lacunas.
- **Cenários sintéticos** (rótulo `sintetico-nao-evidencia`, premissa
  aplicado sempre false): presença desconhecida → bloqueado sem
  confirmação; hipotético-ausente → bloqueado sem netfilter;
  hipotético-presente → desenho de regras possível, não aplicado.
  Premissa hipotética nunca vira alegação de presença real nem de regra
  em vigor; conclusão promovida reprova.

## Módulos (`lab/swarm/w14-73-netfilter14/`, prefixo `netfilter14_`)
`netfilter14_model` (contexto, presença nula, componentes, `concluir`,
`build_matrix`), `netfilter14_checker` (fail-closed: vazio, string
"false"/"true", bool no lugar de int, negativo, authorizes/flashable
≠ false estrito, hw ≠ 0, presença não-nula, regra/tabela alegada,
token proibido normalizado sem acento), `netfilter14_gen` (regenera
matriz + 31 fixtures `fail-*.json`), `netfilter14_matrix.json`.

## Testes
`tests/test_swarm_w14_73_netfilter14.py` — unittest.TestCase, 19 testes
cobrindo matriz válida/disco, null honesto, conclusões,
authorizes/hw/flashable, presença presente/ausente, módulo/tabela,
regra/tabela aplicada, desenho inventado/aplicado, contexto
bool/negativo, promoção, contrabando acentuado/comando/eixo alheio,
chave extra/faltante e todas as fixtures fail.

## Limite honesto / próximo passo (fora desta lane)
Nada foi medido em hardware nem emulado: netfilter pode ou não estar
na config real do rodin — esta lane não sabe e não alega. Confirmar em
fonte primária (config/DT/vendor 6.6 validado) se o subsistema existe;
só então lane nova com números citados, nunca preencher null por chute
nem aplicar regra a partir deste desenho.
