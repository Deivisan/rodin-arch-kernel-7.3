# w1-73-archpkg — PKGBUILD desenho 7.3 (NAO-FLASHABLE, HW0)

`spec.json` + `PKGBUILD.desenho` + `checker.py` fail-closed +
`fixtures/` (27: 1 PASS + 26 FAIL). Doc: `docs/swarm/w1-73-archpkg.md`.
Testes: `tests/test_swarm_w1_73_archpkg.py`. `authorizes=false` sempre;
build/package do desenho dão `return 1`; checker nunca executa o
PKGBUILD. Sem makepkg/pacman/flash/push.
