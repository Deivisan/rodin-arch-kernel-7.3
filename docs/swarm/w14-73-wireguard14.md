# w14-73-wireguard14 — WireGuard: presença nula (kernel 7.3 rodin)

**NAO-FLASHABLE, HW=0, `authorizes=false`.** Desenho apenas: **nenhum
túnel existe, nenhum peer existe, nenhum handshake ocorreu** — e nada
disso é alegado. Esta lane não grava, não toca UFS/GPT/partição, não
cria interface, não gera chave, não conecta e não faz push. Teto do
checker: `bloqueado-presenca-nula-sem-tunel-sem-peer-nao-flashable`.

## Eixo

Lanes de rede anteriores tratam de conectividade/driver; aqui o eixo é
**presença**: o estado honesto do WireGuard no rodin hoje é *nada*.
A matriz declara os 12 campos de presença todos `null` exatos —
`interface`, `chave_privada`, `chave_publica`, `chave_precompartilhada`,
`peer`, `endpoint`, `allowed_ips`, `porta_escuta`, `handshake`,
`arquivo_config`, `modulo_carregado`, `rota_tunel` — e o checker
reprova qualquer valor não-`null`, inclusive `false`/`0`/`""`/`[]`/`{}`:
presença ambígua também é alegação.

## Privacidade total

Nenhuma chave, IP ou hostname real entra na lane — nem sintético com
formato real. O checker varre todas as strings e reprova formato de
IPv4/IPv6, chave base64 de 44 caracteres, hex longo, hostname e e-mail,
além de frases de alegação normalizadas sem acento ("túnel ativo",
"peer conectado", "handshake ok", nome/porta padrão de interface).
Fixtures usam só marcadores sem formato (`peer-sintetico` etc.); os
testes de formato montam as strings dinamicamente, sem literal na lane.

## Regras fail-closed

- Blocos canônicos exatos: `estado` (túnel/peer/handshake
  `inexistente-nao-alegado`), `politica` (tudo `false`: nada aplicado,
  medido, gerado ou conectado), `privacidade` (tudo `false`: nenhum
  material real registrado) e `lacunas` (6 itens com o que falta).
- Cobertura obrigatória: uma alegação sintética rotulada
  (`sintetica-nao-evidencia`, veredito `reprovada-fail-closed-presenca-nula`)
  por campo de presença; campo sem alegação testada reprova a matriz.
- Tipos exatos: `authorizes`/`flashable` só `false` booleano
  (`"false"`/`0`/`true` reprovam), `hw` só int `0` (bool reprova),
  `kernel_version` só `"7.3"`, sem chave extra/ausente no topo.
- `gates_cumpridos=[]` e `acoes_agora=[]`: desenho consistente não
  promove gate nem autoriza ação. Criar interface/gerar chave/conectar
  peer exigiria decisão e custódia do Deivison fora desta lane, e
  qualquer gravação exige OK explícito dele.

## Arquivos

- `lab/swarm/w14-73-wireguard14/wireguard14_model.py` — modelo canônico.
- `lab/swarm/w14-73-wireguard14/wireguard14_checker.py` — checker fail-closed.
- `lab/swarm/w14-73-wireguard14/wireguard14_gen.py` — regenera matriz + fixtures.
- `lab/swarm/w14-73-wireguard14/wireguard14_matrix.json` + `fixtures/fail-*.json` (≥12).
- `tests/test_swarm_w14_73_wireguard14.py` — testes só desta lane.
