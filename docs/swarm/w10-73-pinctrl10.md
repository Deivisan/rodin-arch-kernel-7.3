# w10-73-pinctrl10 — defines pinfunc: nome × pino × mux × citação (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899, **HW=0, `authorizes=false`, NAO-FLASHABLE**.
Owns só `lab/swarm/w10-73-pinctrl10/**`, este doc e
`tests/test_swarm_w10_73_pinctrl10.py`. Staging sem push/flash; zero
flash/reboot/UFS/GPT/DL0/escrita no aparelho.

## Ângulo novo

Lanes lidas antes: `w1-73-pinctrl` (estados × config elétrica e
transições), `w1-73-gpio` (contrato linha↔consumidor gpiod) e
`w7-73-gpio7` (eixo temporal da INT GPIO9). Nenhuma audita a
**proveniência lexical do define**: o nome declarado bate com o pino,
o mux alegado tem fonte, e a citação aponta para a fonte primária
citada — `mt6899-pinfunc.h`. É a camada onde um define copiado de
outro SoC, um `GPIO021` com zero à esquerda ou um mux alternativo
"lembrado" de outro chip entra sem quebrar compilação e só aparece
como função errada no bring-up.

## Fatos herdados (w1-73-pinctrl, lidos no corpus, não no aparelho)

- Header vendor `mt6899-pinfunc.h` **fora do corpus**: é a fonte
  primária citada, mas não está disponível para conferir defines.
- Só **17 defines mux0 provados** (pinfunc 0064): GPIO 21, 22, 32,
  40–43, 64, 65, 74–76, 111, 131, 143–145. Zero define alternativo.
- Faixa de pinos `0..234` (235 pinos, `gpio-ranges`); GPIO253/255
  (SPMI RCS) estão fora dela. Ocupados 9/10/134 não estão entre os 17.

## Regras (fail-closed, módulos `pinctrl10_`)

- Envelope exato: `lane`/`kernel`, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` inteiro (não `bool`),
  `actions_taken=[]`, sem chave ausente nem desconhecida em nenhum
  nível; tipos estritos (`bool`≠`int`, `"false"`≠`false`).
- Fonte: `header` exatamente `mt6899-pinfunc.h`,
  `in_corpus=false` (alegar o header presente sem prova é
  proveniência inventada) e `citation_required=true`.
- Define: nome canônico `GPIO<pin>` idêntico ao `pin` inteiro em
  `[0,234]` — `GPIO021`, nome≠pino, duplicado e fora de ordem
  reprovam (ordem estritamente crescente é a forma canônica).
- `proven-mux0` só nos 17 pinos, com `mux=0`, `function="gpio"` e
  `citation="0064-mux0"`. Qualquer `mux≠0` ou função ≠ `gpio` é
  **função inventada** e reprova: sem o header vendor, não há função
  alternativa conhecida neste corpus — esta lane não inventa nenhuma.
- `unknown` honesto exige `mux`/`function`/`citation` todos `null`:
  carregar qualquer um seria fato inventado sobre o header ausente.
  Marcar pino provado como `unknown` é permitido (conservador).
- `claimed` (total/proven/unknown/alt/complete) é **recalculado**;
  divergência reprova, e `alt_functions` tem de ser 0.

## Limites honestos

Descritor e fixtures são sintéticos na forma; os únicos fatos são os
17 pinos, a faixa e a ausência do header, herdados de
`w1-73-pinctrl`. Checker verde = proveniência consistente, não prova
que o define exista no header real nem autoriza uso em DTS. Fechar
esta frente exige o `mt6899-pinfunc.h` vendor no corpus e conferência
define a define — e, para qualquer uso em hardware, prova em HW com
OK explícito do Deivison.

## Verificação

37 fixtures (4 pass — conjunto completo dos 17, parcial com unknown,
só unknown, um proven — e 33 fail, uma violação por arquivo) +
`tests/test_swarm_w10_73_pinctrl10.py` (fixtures, modelo, mutações
bool-int/string/função-alt/duplicado/fonte/contagem e rc da CLI:
fixtures=0, fail=1, ausente≠0, uso=2).
