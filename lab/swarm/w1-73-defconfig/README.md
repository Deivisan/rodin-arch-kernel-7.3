# w1-73-defconfig — fragmento defconfig 7.3 proposto (NAO-FLASHABLE)

Desenho offline/HW0 do fragmento defconfig do rodin/MT6899 para o kernel
7.3. **Não compilar, não rodar olddefconfig contra árvore real, não
flashar** a partir desta lane: o teto do checker é pedir revisão.

- `matriz.json` — allowlist de 20 símbolos (categoria, tipo, valor
  esperado, boot-crítico, risco, gate, evidência necessária), todos com
  `fonte_status=verificar-7.3`: nenhum símbolo é prova de existência no
  Kconfig 7.3 nem de boot. Símbolos perigosos proibidos (`CONFIG_DEVMEM`,
  `CONFIG_DEVKMEM`, `CONFIG_MODULE_FORCE_LOAD/UNLOAD`).
- `rodin-7.3.fragment` — texto canônico gerado do plano pass, header
  NAO-FLASHABLE e `CONFIG_LOCALVERSION="-rodin-7.3-nao-flashable"`.
- `check_defconfig.py` — checker fail-closed (plano JSON ou fragmento):
  chaves exatas, flags estritas, allowlist, ordem alfabética, sem
  duplicado, boot-crítico nunca `=m`, valor/tipo/categoria idênticos à
  matriz, justificativa/evidência não-vazias sem token de execução.
  Exit 0 só no teto, 1 bloqueado, 2 erro de leitura/uso.
- `gen_fixtures.py` — regenera 1 pass + 22 fails de 1 defeito e o fragmento.
- `fixtures/` — pass + fails.

Uso offline:

```sh
./run.sh
python3 check_defconfig.py rodin-7.3.fragment
python3 check_defconfig.py fixtures/pass-fragmento-proposto.json
```
