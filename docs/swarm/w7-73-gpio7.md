# w7-73-gpio7 — GPIO9 INT presa em low: eixo temporal (NAO-FLASHABLE)

Linux 7.3, rodin/MT6899, **HW=0, `authorizes=false`, NAO-FLASHABLE**.
Owns só `lab/swarm/w7-73-gpio7/**`, este doc e
`tests/test_swarm_w7_73_gpio7.py`. Sem push/flash/toggle de GPIO nesta
lane; zero flash/reboot/UFS/GPT/DL0.

## Premissa e ângulo novo

Premissa herdada: no 6.6, a INT do touch no **GPIO9 ficou presa em
low**. No 7.3 não há prova em hardware (HW=0) — nada aqui afirma que
o 7.3 reproduz, corrige ou sequer alcança esse estado.

Eixo novo frente às lanes anteriores lidas em `docs/swarm/`:

- `w1-73-gpio`: contrato linha↔consumidor estilo gpiod (direção,
  bias/drive, flags, trigger/wakeup) — estático, sem tempo.
- `w1-73-pinctrl`: estados pinctrl × config elétrica e transições de
  estado — configuração, sem sequência de nível.

Aqui o eixo é **temporal**: sequência de amostras de nível +
máquina de eventos `edge → mask → ack → unmask` + veredito
**recalculado** pelo checker (`gpio7_model.py`/`gpio7_check.py`,
módulos únicos prefixados `gpio7_`). A pergunta que esta lane
responde é de diagnóstico, não de configuração: dado um trace,
a linha está presa, ociosa, pulsando — ou ainda não foi observada
o bastante para dizer?

## Regras (fail-closed)

- Envelope exato: `lane`/`kernel`, `flashable=false`,
  `authorizes=false`, `hw_evidence=0` (inteiro, não `bool`),
  `actions_taken=[]` — qualquer toggle/reset/drive registrado
  reprova, e `toggle`/`reset`/`drive-*` nem são kinds de evento.
- Sujeito fixo: `gpio=9`, `role=touch-int`,
  `observed_6_6=stuck-low`; `active_low` é polaridade **declarada**
  no descritor sintético, não fato vendor.
- Amostras: 1–512, `t_ms` inteiro estritamente crescente,
  `level` inteiro 0/1 (`bool` reprova).
- Limiares com piso anti-gaming: `min_samples` ∈ [5,64],
  `min_window_ms` ∈ [100,10000], `max_gap_ms` ∈ [10,1000] e
  ≤ `min_window_ms`. Afrouxar limiar para forjar veredito reprova.
- Classificação recalculada, nunca confiada:
  - evidência insuficiente (amostras/janela de menos, ou buraco
    > `max_gap_ms`) ⇒ `indeterminate`, **mesmo all-low** — preso
    exige observação, não pressa;
  - all-low com evidência ⇒ `stuck-low`; all-high ⇒ `idle-high`;
  - ≥2 transições ⇒ `pulsing`; exatamente 1 ⇒ `indeterminate`
    (caiu uma vez e ficou: nem pulso nem preso provados).
  - `claimed` (veredito, transições, contagens, duração) tem de
    bater exatamente com o recálculo.
- Máquina de eventos: `edge` só onde há transição real de nível e
  sem edge anterior pendente; `ack` exige mascarada + edge
  pendente; `unmask` exige mask prévio, sem pendência e **linha
  não assertada** — desmascarar com a INT ainda em low é
  re-disparo garantido e reprova. Trace não termina com edge
  pendente; eventos fora da janela ou fora de ordem reprovam.
- Remediação é função do veredito, não escolha livre:
  `stuck-low → keep-masked` (quarentena: terminar mascarada é
  obrigatório), `idle-high`/`pulsing → observe-only`,
  `indeterminate → escalate-source-review` (revisar fonte/DTS,
  não mexer no pino).
- Tipos estritos em todo nível, sem chave ausente nem desconhecida;
  vazio/não-objeto reprova.

## Limites honestos

Descritor e fixtures são **sintéticos**: tempos, limiares e níveis
não são medição do MT6899/rodin, e a polaridade declarada não
substitui o header/DTS vendor. Checker verde = forma e lógica de
diagnóstico consistentes; não prova causa da INT presa no 6.6, não
autoriza toggle/reset da linha nem qualquer escrita no aparelho.
Antes de virar instrumentação real, reconciliar com a fonte
primária (DTS/headers do touch e do EINT) e com as lanes de
pinctrl/gpio — e só com prova em hardware e OK explícito do
Deivison sai do NAO-FLASHABLE.

## Verificação

40 fixtures (5 pass — stuck mascarada, idle, pulsing e dois
indeterminate — e 35 fail, uma violação por arquivo) +
`tests/test_swarm_w7_73_gpio7.py` (fixtures, classificação,
mutações bool-int/string/vazio/limiar e rc da CLI: pass=0, fail=1,
ausente≠0, uso=2).
