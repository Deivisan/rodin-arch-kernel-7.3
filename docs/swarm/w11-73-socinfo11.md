# w11-73-socinfo11 — SoC info sysfs (soc0) MT6899: desenho, revisão null, privacidade

**NAO-FLASHABLE, HW=0, `authorizes=false`, nenhum flip.**
Linux 7.3 rodin, desenho offline — nenhum atributo criado, nenhum
probe/MMIO/efuse/nvmem lido, nenhum serial/IMEI real em lugar nenhum.
Eixo novo: não havia `docs/swarm/*soc*` anterior; aqui é o **desenho do
`/sys/devices/soc0`** e a fronteira de privacidade dele.

Offline: `python3 lab/swarm/w11-73-socinfo11/socinfo11_check.py --json`
(32 fixtures: 2 pass de desenho, 30 refused; 32 mutações recusadas).
Testes: `tests/test_swarm_w11_73_socinfo11.py` (unittest).

## Desenho

Candidatos do ABI soc0: `family`, `machine`, `revision`, `soc_id`,
`type` — todos **ausentes (`present=false`, `value=null`,
`source=null`)** nesta lane, modo desenhado `0444` (somente leitura,
sem store handler) para quando um gate abrir.

- **Revisão null, soc_id null**: stepping e mapping numérico do MT6899
  sem fonte primária provada (TRM/vendor header/DT) não se chuta.
  Atributo sem fonte = **ausente**, nunca arquivo vazio, `"unknown"`,
  `"0"` ou `0` — placeholder vira ABI que userspace passa a parsear.
- **Presente exige fonte**: `family`/`machine`/`type` só com
  `dt_compatible`, `vendor_header`, `trm`, `upstream_abi` ou
  `board_dt_model`. Valor sem fonte reprova (inventado), mesmo se
  plausível. Fixture `pass_family_com_fonte_desenho` mostra a forma
  futura bem-formada — desenho pass **não habilita nada**: gates,
  `status=disabled` e `authorizes=false` seguem bloqueando.
- **Formato**: 1 linha, ASCII imprimível seguro, ≤64 chars, sem
  newline/NUL/espaço de borda (string vinda de DT não injeta linha
  extra nem quebra parser).

## Privacidade (a fronteira dura)

Identificador único por aparelho **nunca** entra no sysfs:
`serial_number`, IMEI, MAC, UID de efuse/chip e qualquer hash/truncamento
estável deles reprovam em qualquer modo — inclusive `0400` root-only,
porque sysfs vaza via log, bugreport, backup e coleta de telemetria, e
hash de serial continua sendo fingerprint permanente correlacionável.
Fontes proibidas para qualquer atributo: `cmdline_serialno`, IMEI,
efuse/nvmem UID, MAC, hash de serial/IMEI, serial do bootloader.
Sem espelho em debugfs (`debugfs_mirror=false`), sem atributo vendor
extra fora do ABI desenhado, sem duplicado, path fixo
`/sys/devices/soc0`. O que pode existir um dia é só o grosso e igual
para toda a frota: família/máquina/tipo (e revisão/soc_id com fonte).

## Gates / não provado

G1 fonte family/machine · G2 fonte revision (stepping) · G3 fonte
soc_id (mapping) · G4 ABI soc0 upstream conferida no 7.3 · G5 revisão
de privacidade aprovada · G6 nó/compatible DT provado · G7 OK explícito
de hardware. Todos `satisfied=false`; satisfazer qualquer um nesta
lane reprova no validador. Travas: zero push/flash/reboot/fastboot/
UFS/DL0/escrita no rodin nesta lane; scan de higiene só nos arquivos
da própria lane.
