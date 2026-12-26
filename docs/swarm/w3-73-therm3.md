# Swarm w3-73-therm3 — reconciliação crit offline × vivo (v2 endurecida)

Owns: `lab/swarm/w3-73-therm3/**`, este doc e
`tests/test_swarm_w3_73_therm3.py`. **NAO-FLASHABLE, prova HW=0,
`authorizes_flip=false` sempre.** Zero flash/reboot/UFS/GPT/DL0,
zero escrita em trip/governor/`cur_state`, zero DTS/driver novo,
sem push nesta lane. Nenhuma medição nova: os dois retratos são os
já registrados no repo (offline 7.3 série stage16 × vivo 6.6).

## Ledger (inalterado da v1)

| Eixo | Offline 7.3 | Vivo 6.6 medido | Veredito |
|---|---|---|---|
| LVTS | `lvts@10315000` disabled | driver vendor não vinculado por segurança | desligado dos dois lados |
| Zonas | 2 (cpu canal 0, gpu canal 1), disabled, canais placeholder | 57 declaradas, 17 registradas (17+29+11=57; ausentes 29 LVTS + 11 vtskin) | offline é skeleton, não cobertura |
| Crit | 125000 mC placeholder "NOT verified", histerese 2000 | 119000 mC, histerese 2000 | **delta +6000 mC**: placeholder dispararia 6 °C tarde; nunca adotar |
| Cooling-maps | 0 | 0 (coolers só wifi/mali/brightness) | sem throttling passivo a vender |
| Polling | 1000/250 declarado em zona disabled | 0/0 | divergência dormente, custo/IRQ não medidos |

Decisão: manter LVTS e as 2 zonas disabled, crit não adotado,
cooling-maps=0, até as 5 provas existirem com evidência verificável
em lane com hardware e OK explícito do Deivison. Reconciliar =
registrar o delta e travar a decisão, não copiar número entre lados.

## Furos da v1 fechados nesta lane

A v1 barrava o óbvio, mas era fail-open em bordas verificáveis:

1. **bool passava por int**: canal `true` == 1, `crit_adotado_mc:
   true`, `flip: 1` e contagem `true` eram aceitos.
2. **Status inválido = inativo**: `enabled`, `OKAY` ou status ausente
   fora das zonas conhecidas não contavam como ativos.
3. **Vivo reescrevível**: só a soma era conferida — 57 registradas +
   0 ausentes "fechava" e apagava os 29 LVTS + 11 vtskin ausentes.
4. **Zona duplicada sobrescrevia** a anterior em silêncio; zona extra
   e chave desconhecida/proibida eram ignoradas.
5. **Crit adotado baixo/negativo passava** (ex.: 60000 sem prova);
   adotar 119000 sem prova também.
6. **Gate textual completo autorizava flip** — evidência em JSON não
   é prova que uma lane HW=0 possa verificar.
7. Cooling-maps negativo/string/ausente e polling não eram validados;
   evidência "mock/desenho/inventado" contava como real.

## Checker v2 (entrega)

`lab/swarm/w3-73-therm3/check_crit_reconcile.py` (stdlib, só lê JSON;
exit 0 PASS estrutural / 1 FAIL / 2 entrada ilegível, `--json`).
Manifesto v1 sem envelope **falha** (`SCHEMA_INVALIDO`), não é aceito
em silêncio. Multi-erro sem fail-fast; lixo aninhado não explode.

- **Envelope exato**: `schema=w3-73-therm3/v2`, kernel/device/soc
  exatos, `flashable`/`authorizes_flip` false bool estrito,
  `synthetic` coerente com `mode` (`atual`/`desenho_sintetico`).
  Chaves exatas em todo nível; proibidas (`token`, `command`,
  `write_trip`, …) bloqueiam em qualquer profundidade.
- **Vivo fixado**: os 8 valores medidos são exatos, além da soma
  17+29+11=57. Manifesto não reescreve o vivo.
- **Zonas**: exatamente cpu/gpu, sem duplicada/desconhecida, canal
  int estrito 0/1, status só `disabled`/`okay`, crit int em
  [40000,150000], histerese int em [0,10000] com crit−histerese ≥
  40000, origem coerente (125000 ⇔ placeholder; `vivo_conferido` ⇔
  119000; desenho só em sintético).
- **Polling/cooling**: ints ≥0 estritos, passivo ≤ polling, polling
  0 com zona okay bloqueia; maps>0 sem prova = `COOLER_SEM_PROVA` e,
  mesmo com prova textual, `COOLING_MAP_NAO_AUTORIZADO_NESTA_LANE`.
- **Gate**: as 5 provas (`canal_lvts_verificado`,
  `critico_conferido_vivo`, `cooling_registrado`, `polling_medido`,
  `ok_explicito_dono`) com `ok` bool estrito; `ok=false` com
  evidência é ambíguo e falha; evidência precisa ≥16 chars, citar
  artefato (dígito/`/`#`), sem marcador sintético
  (sintético/placeholder/fixture/mock/desenho/inventado/…) nem
  metacaractere/traversal. Gate em desenho sintético nunca conta.
- **Nada autoriza nesta lane**: flip, LVTS/zona `okay`, adoção de
  qualquer crit e cooling-map falham sempre aqui — gate completo só
  significa "pronto para revisão do dono". `flip_blockers` sempre
  não-vazio, começando por `hw0_lane_never_authorizes_flip`.
- **Entrada**: chave JSON duplicada, NaN/Infinity e manifesto
  >256 KiB = exit 2.

`atual-reconciliado.json` (estado real) passa com avisos
`CRIT_PLACEHOLDER_DORMENTE` (+6000), `COOLING_MAPS_ZERO_AMBOS`,
`POLLING_DORMENTE` e `RECONCILIADO_SEM_FLIP`. 22 fixtures (2 PASS,
20 FAIL) e testes em `tests/test_swarm_w3_73_therm3.py`:
`python3 -B -m unittest tests.test_swarm_w3_73_therm3`.

## Riscos restantes

- Checker força consistência e barra fachada; não certifica que a
  evidência citada é verdadeira — isso exige hardware e o dono.
- Números do vivo são o retrato já no repo, não medição nova (HW=0).
- Não substitui `dtc`/`dt-validate` nem os gates das lanes therm
  vizinhas (LVTS/proveniência, trips, cooling-maps, calibração).
