# w6-73-disp6 — pipeline de cor DRM: LUT/CTM/HDR/brilho (7.3, BLOCKED, HW=0)

Lane offline de forma, staging sem push. **NAO-FLASHABLE, HW=0,
`authorizes=false`, verdict BLOCKED, sem push.** Zero
flash/reboot/UFS/DL0/merge/delete/force-push/escrita no rodin. Gates
apply/checkpatch/dtc/dtbs_check/QEMU/HW: `NAO-RODADO` (não rodados
nesta lane — declarar PASS de gate aqui é FAIL do checker).
Ownership: `lab/swarm/w6-73-disp6/**`, `docs/swarm/w6-73-disp6.md`,
`tests/test_swarm_w6_73_disp6.py`.

## Eixo novo

w1-73-disp/w4-73-disp4 cobrem timing/link/DSC (descrição de uma fonte
e fusão/quorum); w2-73-disp2/w3-73-disp3 cobrem a sequência do painel
(rails/reset/DCS/backlight, descrição e fusão); w5-73-disp5 cobre a
composição (planos/formatos/FB primário). Esta lane cobre o quarto
domínio, ainda sem checker: o **pipeline de cor** — espaço de cor,
codificação/faixa, curva de transferência, LUTs degamma/gamma, matriz
CTM, metadados HDR e faixa de brilho. Timing, DSC, sequência e planos
não entram e não são inferidos daqui: seguem null nas lanes deles até
a extração real. Em especial, `bits_por_componente` aqui é a
profundidade do pipeline de cor, não o bpc do link DSI da w1 — nenhum
dos dois implica o outro nesta lane.

É um validador da *descrição* do pipeline para quando a extração real
chegar. **Não** afirma espaço, curva, LUT, luminância nem brilho
reais: a matriz canônica (`lab/swarm/w6-73-disp6/matriz.json`) é
`NAO_EXTRAIDO` com cor/proveniência null — null honesto, só 1220×2712
é conhecido — e as fixtures `EXTRAIDO` são sintéticas de forma.
Catálogos fechados, tetos (LUT 16..4096 entradas potência de 2,
luminância ≤10000 nits, brilho ≤4095), soma de linha da CTM = 1000
milli, PQ/HLG só com HDR e HDR exigindo 10 bits são política de
sanidade do checker, não dado do painel; se a extração real divergir,
a lane é revisada com a fonte na mão — nunca se força o dado a caber
no checker.

## Travas do topo (fail-closed, sem exceção)

Mesmo um pipeline completo e coerente continua BLOCKED:
`verdict=BLOCKED`, `authorizes=false` (o inteiro `0` não passa),
`flashable=false`, `hw_executado=0`, os 6 gates `NAO-RODADO`.
Chave extra/faltando em qualquer nível (inclusive dentro de uma LUT),
float em qualquer lugar, bool onde vai int, chave JSON duplicada e
constante `NaN`/`Infinity` são FAIL. Schema/lane/kernel/painel
divergentes são FAIL.

## Estados

- `NAO_EXTRAIDO` — `cor` e `proveniencia` null. Dado solto aqui é FAIL.
- `EXTRAIDO` — ambos presentes (parcial é FAIL nesta lane; fusão de
  fontes parciais de cor é lane posterior, se houver).

## Pipeline de cor (só forma, aritmética exata)

- Espaço ∈ {`srgb`, `bt709`, `display_p3`, `bt2020`}; codificação ∈
  {`rgb`, `ycbcr444`, `ycbcr422`, `ycbcr420`}, com YCbCr subsampled
  (422/420) só em faixa `limitada`; `bits_por_componente` ∈ {8, 10}.
- Curva ∈ {`linear`, `srgb`, `gamma`, `pq`, `hlg`}; `gamma_milli`
  (1000..3000) presente sse `curva=gamma`; `pq`/`hlg` exigem HDR.
- LUTs degamma/gamma (cada uma presente ou null): entradas potência
  de 2 em 16..4096, `bits_por_entrada` ∈ {10, 12, 16} e
  `tamanho_bytes = entradas × 3 canais × ceil(bits/8)`, sem
  arredondar. Pipeline vazio (sem LUT e sem CTM) não é descrição.
- CTM: `presente=false` exige coeficientes null; presente exige 9
  coeficientes milli em −2000..2000, cada linha somando exatamente
  1000 (branco preservado) e diagonal positiva.
- HDR: `suportado=false` exige as 4 luminâncias null; suportado
  exige todas, `min < max`, `max_fall ≤ max_cll ≤ max_luminancia`,
  10 bits e espaço `display_p3`/`bt2020`.
- Brilho: `nivel_min < nivel_max ≤ 4095`, padrão dentro da faixa e
  `total_niveis = nivel_max − nivel_min + 1` exato.

## Proveniência por fonte

Obrigatória sse há dado. Fontes que podem apresentar dado hoje:
`vendor` (`extracao_overlay`), `serie` (`extracao_serie`), `hw66`
(`medicao_hw66` — observado no 6.6, não transfere sozinho para 7.3).
`binding` é schema, nunca cor; `datasheet` (ausente) e `hw73` (HW=0)
não apresentam dado. Método tem de casar com a fonte e `sha256` é 64
hex minúsculo.

## Fixtures e testes

50 fixtures JSON de 1 linha em `lab/swarm/w6-73-disp6/fixtures/`
(≥12 exigidas): 6 pass de forma (null honesto; sRGB com LUTs; P3
gamma+CTM via série; BT.2020 PQ+HDR via hw66; BT.709 linear só CTM;
P3 HLG+HDR mínimo) e 44 fail, um motivo cada — travas do topo, gate
inventado, null com dado, parcial, binding/hw73 como fonte,
método/sha inválidos, espaço/codificação/curva desconhecidos,
YCbCr420 em faixa completa, 12 bits, gamma_milli solto/ausente/fora
de faixa, LUT não-potência-de-2/tamanho errado/bits inválidos,
pipeline vazio, CTM com coeficientes sem presente/soma de linha/
diagonal negativa/8 coeficientes, PQ sem HDR, luminância sem
suporte, HDR 8 bits/sRGB/maxCLL/maxFALL/min≥max/parcial, brilho
total/padrão/min=max, chave extra, float, bool onde vai int, painel
errado.

Testes em `tests/test_swarm_w6_73_disp6.py` (16 métodos): matriz
canônica, pass/fail, contagem e órfãs, EXTRAIDO mas BLOCKED, LUT/CTM/
brilho recalculados, cruzamentos HDR, gamma sse curva, mutações das
travas e de cor, JSON estrito, CLI (exit 0/1/2), run.sh e doc sem
vazamento. Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w6_73_disp6 -v` ou
`lab/swarm/w6-73-disp6/run.sh` para matriz + pass.
