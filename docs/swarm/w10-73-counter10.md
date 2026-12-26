# w10-73-counter10 — Counter subsystem (desenho) MT6899

**NAO-FLASHABLE, HW=0%, `authorizes=false`, nenhum flip.**
Linux 7.3 rodin, desenho offline — enable/read/preset **nunca executados**.
**`presenca: null`** — presença de bloco counter/encoder de quadratura
no MT6899 é desconhecida; nenhum `compatible`, bloco, GPIO ou valor
de leitura é afirmado (afirmar presença *ou* ausência reprova).

Eixo novo: não há lane counter/encoder anterior em `docs/swarm/`
(o encoder de `w1-73-vpu` é codec de vídeo; os contadores de
`w1-73-net` são estatística de rede). Aqui é o **Counter subsystem
genérico** (`drivers/counter`): cadeia sinal → sinapse → count.

Offline: `python3 lab/swarm/w10-73-counter10/counter10_check.py --json`
(49 fixtures: 6 pass, 43 fail). Testes:
`tests/test_swarm_w10_73_counter10.py`.

## Desenho

- **Sinais** sintéticos (`sig_a`/`sig_b`/`sig_idx`/`sig_p`/`sig_d`),
  tipos allowlist `quadrature_a|quadrature_b|pulse|direction|index`;
  `gpio` não-null reprova (presença null ⇒ sem pino).
- **Sinapses** ligam sinal ao count com ação de borda
  (`rising_edge|falling_edge|both_edges`); `none` com função ativa,
  sinal desconhecido e ação fora da allowlist reprovam.
- **Função × sinais**: `quadrature_x1/x2/x4` exige par A+B distintos
  ligados; `pulse_direction` exige `pulse`+`direction`;
  `increase|decrease` exige `pulse`. Direção `forward|backward`.
- **Teto/piso**: `floor`/`ceiling` numéricos exigem `fonte_limites`;
  sem fonte só `null` + gate G-C1. `ceiling <= floor`, valor inicial
  ou preset fora dos limites e ação de limite fora de
  `wrap|saturate|stop` reprovam.
- **Preset**: gatilho `index` exige sinal index ligado; valor
  numérico exige `fonte_preset`.
- **Eventos** `overflow|underflow|threshold|index`: duplicado,
  overflow/underflow ignorado, threshold sem limiar nem gate e
  limiar fora dos limites reprovam.
- **Pareamento**: `signal_enable → count_enable → event_enable/read
  → event_disable → count_disable → signal_disable`. Count antes
  dos sinais, enable duplo, read/event sem count, desligar sinal
  com count ligado que o usa e count com evento ligado reprovam.
  Leitura com `resultado` não-null reprova (valor inventado).
- **Cleanup devm** LIFO estrito; campo de topo desconhecido reprova
  (fail-closed).

## Gates / não provado

G-C1 existe bloco counter/QEP no MT6899 e com que limites? ·
G-C2 limiares/eventos reais e suporte a preset por index ·
G-C3 fonte dos sinais (GPIO/pinctrl) se existir · G-C4 binding DT
upstream aplicável. Nada disso é afirmado: fixtures são sintéticas.
Travas: zero push/flash/reboot/fastboot/UFS/DL0/escrita no rodin
nesta lane.
