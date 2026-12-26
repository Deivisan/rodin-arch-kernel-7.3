# w11-73-socinfo11 — SoC info sysfs (soc0) MT6899/rodin, desenho + privacidade

**NAO-FLASHABLE, HW=0, `authorizes=false`, status disabled, sem probe.**
Eixo novo (nenhum `docs/swarm/*soc*` anterior): quais atributos
`/sys/devices/soc0/*` podem existir no 7.3, com que fonte/formato/modo —
e quais nunca podem. Offline, sem ler sysfs/efuse/DT reais, sem
serial/IMEI reais (placeholders sintéticos só nas fixtures negativas).

- `socinfo11_model.py` — validador fail-closed (tipos estritos)
- `socinfo11_check.py` — checker + higiene **só nos arquivos da lane**
- `socinfo11_mutate.py` — mutações do desenho base, todas recusadas
- `inventory.json` — desenho atual: tudo ausente/null, 7 gates abertos
- `matrix.json` — classe de privacidade por atributo
- `fixtures.json` — cenários pass/refused

Rodar: `python3 socinfo11_check.py --json && python3 socinfo11_mutate.py`
Testes: `python3 -m unittest tests.test_swarm_w11_73_socinfo11` (da raiz
da tree) ou `python3 tests/test_swarm_w11_73_socinfo11.py`.
