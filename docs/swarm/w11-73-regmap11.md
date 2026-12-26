# w11-73-regmap11 — desenho regmap cache/volatile (7.3, BLOCKED, HW=0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/DL0/merge/delete/
force-push/leitura ou escrita em registrador/escrita no rodin. Gates
`extracao_regmap_vendor`, `binding_regmap_73`, `dono_regmap_73`,
`cache_sync_suspend`, `volatile_hw_validado`, `ok_explicito_hw`:
todos `NAO-RODADO` (declarar PASS de gate aqui é FAIL do checker).

## Eixo novo (não duplica pmic anteriores)

- `w1-73-pmic` valida forma de chip/barramento/rails e proveniência.
- `w7-73-pmic7` valida a semântica temporal evdev do `mtk-pmic-keys`.
- **Aqui** o objeto é o desenho da config `regmap` que um driver
  PMIC/SoC do rodin usaria: `cache_type`, larguras, stride,
  `max_register`, flag masks e os conjuntos de registradores
  `readable`/`writeable`/`volatile`/`precious`. Registradores reais
  são **null**: nenhum endereço, volatile ou precious do aparelho é
  afirmado — a matriz canônica é `NAO_EXTRAIDO` com
  `config`/`registers`/`expected` null (null honesto; dado solto é
  FAIL). Desenhos de fixture são sintéticos de forma.

## Regras do desenho (fail-closed)

- `cache_type ∈ {none, flat, rbtree, maple}`; `reg_bits`/`val_bits`
  ∈ {8,16,32}; `pad_bits` 0..16 com `reg_bits+pad_bits ≤ 32`;
  `reg_stride` potência de dois em 1..256.
- `flat` exige `max_register` (dimensiona o array) e teto de forma
  de 65536 entradas; `max_register` alinhado ao stride, cabendo em
  `reg_bits`, teto de sanidade `0xFFFFFF` (política de forma).
- `cache_bypass=true` inicial com cache ligado é FAIL (desenho se
  anula); `cache_bypass`/`use_single_rw` bool de verdade.
- Flag masks dentro de `reg_bits`, disjuntas entre si e sem invadir
  bits de endereço de `max_register`.
- Ranges `{min,max}` int (bool não passa), alinhados ao stride,
  ordenados, sem sobreposição nem adjacência não fundida (forma
  canônica), dentro de `max_register`, até 64 por conjunto;
  `readable` não-vazio.
- Semântica: `volatile ⊆ readable` e `precious ⊆ readable`
  (volatile/precious só fazem sentido em registrador legível);
  `volatile ∩ precious = ∅` ("sempre ler do HW" vs "nunca ler",
  clear-on-read, é contradição); com `cache_type=none`,
  volatile/precious têm de ser vazios (sem efeito, desenho
  incoerente); cache ligado com `cacheable_regs=0`
  (volatile+precious cobrem readable) é cache morto, FAIL.
- Derivado conferido exatamente contra `expected`: contagens por
  conjunto no passo do stride, `cacheable = readable − volatile −
  precious` e `flat_entries = max_register/stride + 1` (null fora
  do flat).
- Proveniência: desenho só de `sintetico_forma`/`vendor`/`serie`/
  `hw66`, com `sha256` 64 hex minúsculo e `transfers_to_73=false`
  (hw66 não transfere sozinho); `binding` é schema, `datasheet`
  ausente e `hw73` impossível (HW=0) não apresentam dado.
- Travas do topo sem exceção: `verdict=BLOCKED`,
  `authorizes=false` e `flashable=false` bool de verdade (0/`"false"`
  não passam), `hw_executado=0` int (bool não passa), claims
  (`bind_73`, `cache_coerente_hw`, `leitura_hw`, `escrita_hw`,
  `cache_sync_resume`) todos `false`, chave extra/faltando em
  qualquer nível, float, chave JSON duplicada e `NaN`/`Infinity`
  são FAIL. Mesmo desenho coerente continua BLOCKED.

## Fixtures e testes

33 fixtures JSON de 1 linha em `lab/swarm/w11-73-regmap11/fixtures/`:
4 pass (null honesto; flat, rbtree e none sintéticos) e 29 fail, um
motivo cada — travas do topo, gate inventado, claim de coerência,
null com registrador, desenho parcial, fonte hw73/binding,
transferência 6.6→7.3, sha inválido, cache_type desconhecido, flat
sem max_register/gigante, stride não-potência-de-dois, range
desalinhado/sobreposto/além do max, volatile fora de readable,
volatile∩precious, none com volatile, cache morto, flag masks
sobrepostas/invadindo endereço, bypass com cache, expected errado,
bool onde vai int, readable vazio.

Testes em `tests/test_swarm_w11_73_regmap11.py` (14 métodos): matriz
canônica null, pass/fail completos, órfãs, derivado flat/rbtree/none,
mutações fail-closed, JSON estrito, subset/overlap, contagem com
stride, claims travados e CLI (exit 0/1/2). Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w11_73_regmap11 -v` ou
`lab/swarm/w11-73-regmap11/run.sh` para matriz + pass.

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
