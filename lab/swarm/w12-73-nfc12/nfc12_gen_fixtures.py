"""Gera fixtures: 3 pass + fail-* (uma violacao por arquivo)."""
import copy, json, os
from nfc12_model import baseline

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "fixtures")

def _mut(fn):
    d = baseline(); fn(d); return d

def build():
    docs = {"pass-baseline": baseline()}
    d = baseline(); d["nfcee"] = ["host"]; d["pairing"]["max_retries"] = 0
    for e in d["registry"]: e["retryable"] = False
    docs["pass-host-only-sem-retry"] = d
    d = baseline()
    d["segmentation"].update(max_payload_bytes=128, max_segments=4,
                             reassembly_buffer_bytes=512)
    d["credits"].update(initial_credits=0, max_credits=4)
    docs["pass-segmento-menor"] = d
    fails = {
        "lane-errada": lambda d: d.update(lane="w7-73-nfc7"),
        "kernel-66": lambda d: d.update(kernel="6.6"),
        "flashable-true": lambda d: d.update(flashable=True),
        "authorizes-string": lambda d: d.update(authorizes="false"),
        "hw-bool": lambda d: d.update(hw_evidence=False),
        "hw-um": lambda d: d.update(hw_evidence=1),
        "chave-extra": lambda d: d.update(extra=1),
        "ese-presente": lambda d: d.update(ese_present=True),
        "ese-nfcee": lambda d: d.update(nfcee=["host", "ese"]),
        "sem-host": lambda d: d.update(nfcee=["uicc"]),
        "ref-nao-so-referencia": lambda d: d["reference"].update(reference_only=False),
        "ref-driver-outro": lambda d: d["reference"].update(driver_ref="pn547_i2c"),
        "header-2bytes": lambda d: d["header"].update(bytes=2),
        "header-pbf-shift": lambda d: d["header"]["fields"][1].update(shift=3),
        "header-sem-length": lambda d: d["header"]["fields"].pop(),
        "seg-sem-pbf": lambda d: d["segmentation"].update(pbf_chaining=False),
        "seg-interleaved": lambda d: d["segmentation"].update(allow_interleaved_segments=True),
        "seg-buffer-errado": lambda d: d["segmentation"].update(reassembly_buffer_bytes=2041),
        "seg-payload-256": lambda d: d["segmentation"].update(max_payload_bytes=256, reassembly_buffer_bytes=2048),
        "seg-nao-descarta-reset": lambda d: d["segmentation"].update(discard_partial_on_reset=False),
        "mt-trocado": lambda d: d["pairing"]["mt"].update(cmd=2, rsp=1),
        "ntf-satisfaz-cmd": lambda d: d["pairing"].update(ntf_satisfies_pending_cmd=True),
        "dois-cmd-pendentes": lambda d: d["pairing"].update(max_outstanding_cmds=2),
        "retry-parcial": lambda d: d["pairing"].update(retry_after_partial_rsp=True),
        "credito-sem-exigir": lambda d: d["credits"].update(data_requires_credit=False),
        "credito-inicial-maior": lambda d: d["credits"].update(initial_credits=17),
        "conn-excede-width": lambda d: d["credits"].update(max_connections=16, conn_id_width=2),
        "reg-sem-init": lambda d: d["registry"].pop(1),
        "reg-gid-16": lambda d: d["registry"][2].update(gid=16),
        "reg-oid-64": lambda d: d["registry"][2].update(oid=64),
        "reg-dup-gid-oid": lambda d: d["registry"][2].update(gid=0, oid=0),
        "reg-retry-nao-idempotente": lambda d: d["registry"][1].update(retryable=True),
        "reg-ntf-timeout": lambda d: d["registry"][3].update(timeout_ms=100),
        "reg-nome-sem-prefixo": lambda d: d["registry"][2].update(name="rf_discover"),
        "reg-nome-ese": lambda d: d["registry"][2].update(name="nfc12_ese_open"),
        "timeout-string": lambda d: d["pairing"].update(cmd_timeout_ms="2000"),
    }
    for name, fn in fails.items():
        docs[f"fail-{name}"] = _mut(fn)
    return docs

def main():
    os.makedirs(OUT, exist_ok=True)
    docs = build()
    for name, doc in sorted(docs.items()):
        with open(os.path.join(OUT, name + ".json"), "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, sort_keys=True); fh.write("\n")
    print(f"{len(docs)} fixtures")

if __name__ == "__main__":
    main()
