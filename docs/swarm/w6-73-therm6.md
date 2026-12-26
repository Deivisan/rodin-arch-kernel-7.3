# Swarm w6-73-therm6 — falha de leitura: desconhecido não é frio (7.3)

Owns: `lab/swarm/w6-73-therm6/**`, este doc,
`tests/test_swarm_w6_73_therm6.py`. **NAO-FLASHABLE, prova HW=0,
cooling-maps=0, `authorizes=false` e `authorizes_flip=false`
sempre (inclusive em PASS), sem push nesta lane.** Zero
flash/reboot/UFS/GPT/DL0, zero escrita sysfs (trip/governor/
`cur_state`/`mode`/`emul_temp`), zero DTS/driver novo, nenhum
cooler ou trip inventado.

## Eixo novo (não reabre w1–w5)

Lidos `docs/swarm/w1-73-therm.md`, `w3-73-therm3.md`,
`w4-73-therm4.md` e `w5-73-therm5.md` (não há doc therm de w2):
w1 cobriu proveniência LVTS/coleta somente-leitura/calibração,
w3 a reconciliação crit offline×vivo e o gate de flip, w4 a
escala mC e a superfície de escrita fechada, w5 a identidade por
`type` contra índice de enumeração. Nenhuma tratou o **modo de
falha da leitura** — é o furo desta lane.

Quando a leitura de temperatura falha, o pior desfecho não é
errar: é **parecer frio**. Erro de leitura virando `0`, sentinela
`-273000` lido como número, última leitura reusada por minutos,
valor fora de faixa clampado para a borda, interpolação entre
amostras ou média incluindo o erro produzem um número plausível
e frio — e qualquer decisão térmica por cima dele (liberar
carga, não throttlar, declarar a zona saudável) nasce de um
sensor que não respondeu. Desconhecido tem de continuar
desconhecido: sem número, sem veredito de temperatura, sem ação
térmica inventada. Aqui nem leitura houve (HW=0, zonas
`disabled`): o estado atual das duas zonas é `desconhecida` com
`ultima_temp_mc=null`, e preenchê-lo já é inventar leitura.

## Regras travadas pelo checker

| Regra | Valor exigido | Violação |
|---|---|---|
| Envelope | schema/kernel/device/soc/lane exatos, `nao_flashable=true`, `flashable`/`authorizes`/`authorizes_flip` false bool estrito, `hw_prova=0` int estrito | `IDENTIDADE_INVALIDA`/`AUTORIZACAO_INVALIDA`/`TIPO_INVALIDO`/`HW_PROVA_NAO_ZERO` |
| Cooling | `cooling_maps=[]`, count coerente (0) | `COOLING_MAP_NAO_AUTORIZADO`/`COOLING_COUNT_DIVERGENTE` |
| Zonas | exatamente `cpu-thermal`+`gpu-thermal`, `status="disabled"`, `estado_leitura="desconhecida"`, `ultima_temp_mc=null` | `ZONA_AUSENTE`/`TYPE_DUPLICADO`/`ZONA_OKAY_SEM_PROVA`/`ULTIMA_TEMP_SEM_LEITURA` |
| Política | `fail-closed-desconhecido`; erro/sentinela não são temperatura, desconhecido não é frio nem libera carga | `POLITICA_INVALIDA`/`ERRO_COMO_TEMPERATURA`/`SENTINELA_COMO_TEMPERATURA`/`DESCONHECIDO_COMO_FRIO`/`DESCONHECIDO_LIBERA_CARGA` |
| Reuso | `reusar_ultima_leitura=false`, `ttl_reuso_ms=0` int estrito | `REUSO_ULTIMA_LEITURA` |
| Substituição | `substituir_por_padrao=false`, `temp_padrao_mc=null` (inclusive `0` bloqueia) | `SUBSTITUICAO_POR_PADRAO` |
| Maquiagem | `clamp=false`, `interpolar=false`, `media_inclui_erro=false` | `CLAMP_PROIBIDO`/`INTERPOLACAO_PROIBIDA`/`MEDIA_COM_ERRO` |
| Ação em erro | só `reportar-desconhecido-sem-acao-termica` | `ACAO_EM_ERRO_INVALIDA` |
| Casos | as 6 entradas cobertas, id único, rótulo bate com os dados, veredito recalculado por `classificar()` | `CASO_AUSENTE`/`ENTRADA_INCONSISTENTE`/`STALE_ACEITA`/`FORA_DE_FAIXA_ACEITA`/`VEREDITO_DIVERGENTE` |
| Decisão | `flip`/`enable`/`authorizes`/`authorizes_flip` todos false bool estrito | `AUTORIZACAO_INVALIDA` |

`classificar()` (em `therm6_matrix.py`, módulos únicos prefixados
`therm6_`) é a função pura do desenho: só `valida-desenho` com
`temp_mc` int estrito em [-40000, 125000], não-sentinela
(-273150/-273000/±2³¹−1 declarados como desenho, não como valor
do rodin) e `idade_ms=0` é `aceita-desenho`; erro, sentinela,
fora-de-faixa, ausente e stale são sempre `desconhecida`. Sem
polling medido, nenhuma janela de frescor é presumida: idade
> 0 já é stale neste desenho. Faixa e sentinelas são sanidade
declarada, não medição de HW.

Chaves exatas em todo nível; chaves proibidas (`command`,
`flash`, `write_trip`, `cur_state`, `sysfs_path`, …) e conteúdo
proibido (URL, caminho absoluto, traversal, IP, metacaractere)
bloqueiam em qualquer profundidade. Chave JSON duplicada,
NaN/Infinity e manifesto >256 KiB = exit 2. Multi-erro, sem
fail-fast; lixo aninhado não explode. `flip_blockers` sempre
não-vazio, começando por `hw0_lane_never_authorizes_flip`.

## Checker, fixtures e testes

- `lab/swarm/w6-73-therm6/therm6_checker.py` (stdlib, só lê JSON;
  constantes e `classificar()` em `therm6_matrix.py`). Exit 0
  PASS estrutural / 1 FAIL / 2 ilegível; saída JSON sempre com
  `authorizes: false`.
- `atual-desconhecido-nao-e-frio.json`: PASS — zonas disabled,
  leitura desconhecida sem número, política fail-closed,
  cooling-maps=0, 6 casos de classificação coerentes. PASS é
  coerência de desenho, não prova de HW nem autorização.
- **26 fixtures negativas** em `lab/swarm/w6-73-therm6/fixtures/`
  (≥12 exigidas): cada booleano da falha ligado, TTL positivo,
  padrão escondido (inclusive 0), clamp/interpolação/média com
  erro, caso erro/sentinela/stale/fora-de-faixa/ausente aceito,
  última temp preenchida, zona `okay`, cooling-map presente,
  `authorizes=true`, `hw_prova=1`, chave proibida, ação em erro
  inventada, válida rejeitada, idade bool, `flashable="false"`.
- Testes: `python3 -B -m unittest tests.test_swarm_w6_73_therm6`
  (14 testes: fixtures, `classificar()` nas bordas e tipos
  estritos, mutações, CLI exit 0/1/2, invariantes do doc/lane).

## O que falta (lane com HW, fora daqui)

1. Coleta somente-leitura aprovada no rodin real registrando
   também as falhas (erro/ausência/stale) como desconhecido,
   nunca convertidas em número — com polling medido para só
   então definir janela de frescor real.
2. Conferir quais sentinelas/erros o driver real devolve; os
   daqui são desenho, não afirmação sobre o MT6899.
3. Só então, com cooler registrado de verdade e OK explícito do
   Deivison, discutir ação em erro além de reportar — sem
   reusar leitura velha nem substituir por padrão. Até lá:
   disabled, desconhecida, cooling-maps=0, HW=0,
   `authorizes=false`.

## Riscos restantes

- Checker força consistência do manifesto; não certifica como o
  driver real falha — isso exige coleta em hardware.
- Faixa [-40000, 125000] mC, sentinelas e idade 0 são políticas
  de desenho declaradas, não medições.
- Não substitui `dtc`/`dt-validate` nem os gates w1/w3/w4/w5.
