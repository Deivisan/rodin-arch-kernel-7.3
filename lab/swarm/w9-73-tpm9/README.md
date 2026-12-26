# w9-73-tpm9

TPM/fTPM via TEE (PCR null, enroll proibido), kernel 7.3 rodin.
NAO-FLASHABLE, HW=0, `authorizes=false`, G0–G5 fechados, placar
54/190. Ver `docs/swarm/w9-73-tpm9.md`.

```sh
python3 tpm9_gen.py && python3 tpm9_checker.py
```
