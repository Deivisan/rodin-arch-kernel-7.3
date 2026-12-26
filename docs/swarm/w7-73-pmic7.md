# w7-73-pmic7 — semântica temporal evdev do mtk-pmic-keys (7.3, BLOCKED, HW=0)

Lane offline de forma. **NAO-FLASHABLE, HW=0, `authorizes=false`,
verdict BLOCKED, sem push.** Zero flash/reboot/UFS/DL0/merge/delete/
force-push/escrita em registrador PMIC/escrita no rodin. Gates
`captura_evdev_73`, `binding_pmic_keys_73`, `dono_pmic_73`,
`wakeup_suspend`, `long_press_power_policy`, `ok_explicito_hw`:
todos `NAO-RODADO` (declarar PASS de gate aqui é FAIL do checker).

## Eixo novo (não duplica pmic/keys anteriores)

- `w1-73-pmic` valida forma de chip/barramento/rails e proveniência.
- `w1-73-keys` desenha teclas com volume via `gpio-keys` proposto e
  GPIO/polaridade/debounce TBD.
- **Aqui** o objeto é o fluxo de eventos evdev do dispositivo que o
  6.6 expõe como `mtk-pmic-keys` em `event2` com KEY 114/115/116
  (`KEY_VOLUMEDOWN`/`KEY_VOLUMEUP`/`KEY_POWER`) — ou seja, no 6.6 as
  três teclas vêm do PMIC, não de GPIO. Isso é fato hw66 declarado na
  lane, **não** prova de bind em 7.3: `transfers_to_73=false`, número
  de `event` não é estável (`node_number_stable=false` obrigatório;
  identidade é pelo nome, nunca pelo número) e nenhum claim de
  bind/wakeup/reboot/shutdown/evtest em 7.3 é aceito.

## Estados e honestidade

- `SEM_CAPTURA_73` — matriz canônica (`matriz.json`): trace vazio,
  proveniência `nenhuma`. Nenhuma captura 7.3 existe (HW=0).
- `TRACE_SINTETICO` — trace de forma inventado para exercitar as
  regras, proveniência `sintetico_forma`. Sintético como captura
  (`captura_hw66` ou fonte `hw73`) é FAIL. `binding`/`datasheet` não
  apresentam evento; fonte de identidade é só `hw66`, com `sha256`
  64 hex minúsculo.

## Regras do trace (fail-closed)

- Tempo `t_ms` int, monotônico não-decrescente, teto de sanidade
  60 s / 512 eventos (política de forma, não dado).
- Só `EV_KEY` (code ∈ {114,115,116}, value ∈ {0,1}) e `EV_SYN`
  (`SYN_REPORT` code=0 value=0). Autorepeat (value=2) é FAIL: sem
  `EV_REP` neste dispositivo (`ev_types=[EV_KEY, EV_SYN]` exato,
  `autorepeat_allowed=false`).
- Framing: todo frame tem ≥1 `EV_KEY` e fecha com `SYN_REPORT`;
  `EV_KEY` do mesmo frame compartilham `t_ms` e não repetem code;
  trace não termina com frame aberto.
- Pareamento: press duplo sem release, release órfão e stuck-key
  (tecla segurada no fim) são FAIL.
- Derivado conferido exatamente contra `expected`: `press_count` por
  code, `long_presses` (duração ≥ 500 ms, ordem do release) e
  `chords` (conjunto pressionado passa a ≥2 com o press novo a
  ≤ 150 ms do press mais antigo segurado; 1 registro por episódio).
  Limiares são política declarada da lane, não medição. Long-press
  de power derivado **não** autoriza reboot/shutdown — claims
  seguem `false`.
- Travas do topo sem exceção: `verdict=BLOCKED`,
  `authorizes=false` e `flashable=false` bool de verdade (0/`"false"`
  não passam), `hw_executado=0` int (bool não passa), chave
  extra/faltando em qualquer nível, float, chave JSON duplicada e
  `NaN`/`Infinity` são FAIL.

## Fixtures e testes

28 fixtures JSON de 1 linha em `lab/swarm/w7-73-pmic7/fixtures/`:
2 pass (sem captura; trace sintético com chord 115+116 e long-press
de power de 800 ms) e 26 fail, um motivo cada — travas do topo,
gate inventado, node estável alegado, keymap trocado/com tecla
extra, `EV_REP`, fonte hw73, transferência 6.6→7.3, sintético como
captura, sha inválido, claim reboot/wakeup, press duplo, release
órfão, stuck-key, autorepeat, frame sem SYN, SYN vazio, tempo
regressivo, code desconhecido, `expected` de long-press/chord
errado, chave extra, bool onde vai int.

Testes em `tests/test_swarm_w7_73_pmic7.py` (14 métodos): matriz
canônica, derivado do pass, todas as fixtures negativas, órfãs,
keymap exato, limite de long-press 499/500 ms, chord fora da
janela, mutações fail-closed, JSON estrito, claims e CLI
(exit 0/1/2). Rodar da raiz da árvore:
`python3 -m unittest tests.test_swarm_w7_73_pmic7 -v` ou
`lab/swarm/w7-73-pmic7/run.sh` para matriz + pass.

Signed-off-by: Deivinho (Muse) <deivinho@muse.ai>
