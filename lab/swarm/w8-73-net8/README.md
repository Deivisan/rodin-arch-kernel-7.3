# w8-73-net8 — integridade temporal de contadores/carrier

Lane offline NAO-FLASHABLE (HW=0, authorizes=false) do Linux 7.3
rodin/MT6899. Eixo: serie temporal de contadores/carrier (epoch em
reset/reenumeracao, freeze em carrier-down, coerencia bytes/pacotes,
flap-debounce, suspend/resume, derivados recomputados) — distinto do
snapshot de w1-73-net e do plano de controle de w3-73-net3. O 0-drops
ECM+ACM do 6.6 e so referencia (`proves_73=false`); ACM e controle,
nunca rede contada. Detalhe em `docs/swarm/w8-73-net8.md`.

```sh
python3 lab/swarm/w8-73-net8/net8_checker.py          # fixtures
python3 lab/swarm/w8-73-net8/net8_gen_fixtures.py     # regenera fixtures
python3 -m unittest tests.test_swarm_w8_73_net8
```
