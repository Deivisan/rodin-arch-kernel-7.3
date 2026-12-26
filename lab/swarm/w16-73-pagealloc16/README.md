# w16-73-pagealloc16

Page allocator (kernel 7.3 rodin): desenho de presenca null, sem
watermark vigente alegado. NAO-FLASHABLE, HW=0, authorizes=false.

- `pagealloc16_policy.py` — vocabulario, nos, padrao por teto, contrabando
- `pagealloc16_checker.py` — checker fail-closed (stdlib)
- `pagealloc16_gen.py` — gera `matriz.json` (12x5) + `fixtures/` (1 pass + 22 fail)
- `run.sh` — checker + fixtures, sem bytecode
