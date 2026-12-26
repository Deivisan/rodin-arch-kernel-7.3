# w8-73-gates8 — custódia temporal da evidência G0–G5 (kernel 7.3 rodin)

**NAO-FLASHABLE, HW=0, `authorizes=false`.** G0–G5: **nenhum cumprido**.
Esta lane nunca grava, flasheia, reboota nem toca UFS/GPT/partição, e não
faz push. O teto do checker é
`bloqueado-nenhum-gate-cumprido-nao-flashable` — nem cadeia perfeita
promove gate aqui; promoção exigiria evidência real + revisão humana fora
desta lane, e flash exige OK explícito do Deivison.

## Eixo novo vs gates anteriores

`w1-73-gates` valida a *forma e consistência instantânea* de um manifesto
(campos, rcs, hashes, ordem dos `checked_at`). Ele não responde: a
evidência ainda vale? Foi reusada de outro gate/commit? Foi revogada?
Veio do futuro? Gates8 é esse eixo — **custódia ao longo do tempo**:

| Regra | Mecanismo fail-closed |
|---|---|
| Cadeia de custódia | elo `sha256(anterior\|gate\|commit\|evidência\|ts\|nonce)`; gênese fixa; elo/anterior quebrado reprova |
| Anti-replay | nonce único e não-vazio por entrada; hash de evidência nunca reusado entre gates |
| Frescor/expiração | idade ≤ `validade_horas` (72 h, faixa 1–168) na avaliação; fronteira inclusiva |
| Relógio futuro | `registrado_em` no máximo `tolerancia_futuro_s` (120 s, faixa 0–300) à frente |
| Ordem temporal | timestamps não-decrescentes e gates em sequência G0→G5, sem duplicado |
| Revogação | evidência presente em `revogados` reprova, mesmo com elo válido |
| Mesmo commit | o commit entra em todo elo: trocar o commit invalida a cadeia inteira |
| Sem prova inventada | gate real `nao-cumprido` carrega `evidencia_sha256=registrado_em=nonce=null` |

## Estado real (matriz)

Os seis gates estão `nao-cumprido`, cada um com `faltam` e `lacuna`
explícitos; `gates_cumpridos=[]`, `acoes_agora=[]`, política
`aplicado=false`/`medido=false` (desenho, não medição). A cadeia em
`exemplos_cadeia` é **sintética rotulada** (hashes de sementes de texto,
3 entradas G0–G2) só para o checker recomputar elos/frescor — não é
evidência e não sobe percentual nenhum, offline nem HW.

## Uso

```sh
python3 lab/swarm/w8-73-gates8/gates8_gen.py      # regenera matriz+fixtures
python3 lab/swarm/w8-73-gates8/gates8_checker.py  # exit 0 = teto bloqueado ok
python3 lab/swarm/w8-73-gates8/gates8_checker.py lab/swarm/w8-73-gates8/fixtures/fail-nonce-replay.json
python3 -m unittest tests.test_swarm_w8_73_gates8 -v
```

Exit `1` lista os bloqueadores. Fixtures `fail-*.json` (≥12) cobrem
autorização contrabandeada (`true`/`"false"`/0/bool-como-int), gate
promovido, evidência inventada/reusada/revogada/expirada/futura, replay
de nonce, elo e anterior quebrados, commit placeholder, validade
inválida e contrabando acentuado (normalização NFKD).

## Limites honestos

- O checker recomputa elos e frescor dos exemplos declarados; não confere
  logs reais nem executa dtc/build/QEMU — isso segue nos lanes de cada
  subsistema e no manifesto do w1.
- Validade de 72 h e tolerância de 120 s são desenho proposto, não
  medidos nem aplicados a nenhum artefato real.
