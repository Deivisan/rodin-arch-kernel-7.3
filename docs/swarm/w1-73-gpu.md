# w1-73-gpu — Mali-G720 / Panthor (rodin, MT6899, kernel 7.3)

**Veredito: NAO-FLASHABLE.** Lane de desenho offline. Nada aqui executa
hardware, autoriza flash/reboot/escrita em UFS/GPT ou playback DL0, e
nenhum número de hardware é afirmado sem fonte primária.

## O que se sabe e o que não se sabe

- Alvo: POCO X7 Pro (`rodin`, MT6899) com GPU Mali-G720 — identidade já
  validada na base 6.6; nesta lane ela é só o alvo do desenho.
- Candidato de driver no 7.3: Panthor (DRM upstream para Mali de
  geração CSF), com `vendor-kbase` como alternativa registrada.
  **Suporte do Panthor ao Mali-G720 deste SoC está `unverified`**:
  nenhuma string `compatible`, contagem de cores, GPU ID, arquitetura
  ou status CSF é afirmada aqui, porque a fonte primária (DTS/headers
  vendor + binding upstream) ainda não foi conferida nesta lane.
  Inventar qualquer um desses itens reprova no checker.
- Firmware: `unknown`. Se o desenho confirmar GPU CSF, o Panthor
  exige firmware CSF presente e com hash registrado antes de G3.
- Userspace: `undecided` (Mesa PanVK x blob vendor). Nenhuma das duas
  é declarada funcionando.

## Matriz gate × evidência

| Gate | Nome | Estado | Para passar (offline) |
|---|---|---|---|
| G0 | inventory | pass-offline | este doc + manifesto validado |
| G1 | dt-compatible | pending | `compatible` verificado em fonte primária (DTS/binding) com hash |
| G2 | clocks-power-iommu | pending | clocks, power-domain, iommu-smi e reset verificados com evidência rc=0 + hash |
| G3 | driver-firmware | blocked | suporte do driver verificado em fonte primária + firmware `present-verified` |
| G4 | userspace-thermal-opp | pending | userspace definido/verificado + opp-devfreq + thermal verificados |
| G5 | flash-authorization | blocked (sempre nesta lane) | fora de escopo; exige OK explícito do Deivison e gates G0–G5 do projeto |

Regras cruzadas (checker): afirmação verificada exige o gate
correspondente em `pass-offline` e vice-versa; gate não pode pular o
anterior; G5 nunca passa aqui.

## Placar

Fórmula: `offline = round(subsistemas_verificados/6 × 60 + gates_G0_G4_pass/5 × 40)`.
Estado atual: 0/6 subsistemas, 1/5 gates → **8% offline, 0% HW**.
O percentual só sobe com evidência; `hw_percent` é forçado a 0 nesta
lane porque não há prova em hardware.

## Checker fail-closed

`lab/swarm/w1-73-gpu/check_gpu.py` (stdlib apenas) valida
`manifest.json` e as fixtures: chaves exatas (campo desconhecido
reprova), tipos estritos (`"false"` ≠ `false`, bool ≠ int, negativo
reprova), SHA-256 de 64 hex quando presente/obrigatório, `rc` de
evidência, caminhos relativos sem `..`, e varredura anti-vazamento
(IP literal, home, segredo, `.pyc`) em todas as strings.

```sh
python3 lab/swarm/w1-73-gpu/check_gpu.py lab/swarm/w1-73-gpu/manifest.json
python3 -m unittest tests.test_swarm_w1_73_gpu  # ou o arquivo direto
lab/swarm/w1-73-gpu/run.sh
```

Fixtures: 24 (1 pass + 23 fail) em `lab/swarm/w1-73-gpu/fixtures/`,
cobrindo flashable/autorização/execução, G5, compatible e core_count
inventados, suporte Panthor sem G3, firmware sem hash/com path,
subsistema verificado sem evidência, `rc != 0`, SHA curto, score
inflado/bool/negativo, gate pulado, userspace verificado sem G4,
campo desconhecido, travas removidas, modelo errado e path absoluto.

## Próximos passos (fora desta lane, sem flash)

1. Conferir fonte primária: DTS vendor do MT6899/rodin (nó GPU,
   clocks, power domain, IOMMU/SMI, OPP) e binding Panthor upstream;
   só então preencher G1/G2 com hashes.
2. Confirmar arquitetura/CSF e a lista de GPUs suportadas pelo
   Panthor no 7.3; se G720 não estiver suportada, registrar
   `unsupported` e reavaliar candidato — sem forçar o desenho.
3. Inventariar firmware CSF exigido (nome + hash) sem copiar blob
   proprietário para o repo.
