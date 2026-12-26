# w1-73-qemu — NAO-FLASHABLE

Smoke QEMU (`qemu-system-aarch64 -machine virt`) do kernel 7.3 com teto
duro de **60s** e checker **fail-closed**. Nunca flasheia, nunca toca em
UFS/GPT/particao, nunca usa fastboot, sem push a partir deste lane.

- `check_qemu.py` — `check` (manifesto+log), `argv` (só imprime, não
  executa), `run` (executa com `timeout<=60s` e depois checa o log).
  Exit `0`=PASS, `2`=FAIL; ausência/ambiguidade nunca vira PASS.
- `manifest.example.json` — molde; `kernel_sha256` real é obrigatório.
- `fixtures/good.log` — log sintético de referência p/ os testes.
- Testes: `tests/test_swarm_w1_73_qemu.py` (≥12; unittest ou pytest).

Detalhe, marcos e proibições: `docs/swarm/w1-73-qemu.md`.
