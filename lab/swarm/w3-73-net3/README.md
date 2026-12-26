# w3-73-net3

Checker fail-closed do plano de controle de rede (policy routing/
fwmark, nft, BPF/netd, DNS, VPN tun, tethering offload, IPv6/CLAT,
conntrack/QoS) para desenho/auditoria offline (rodin/MT6899,
Linux 7.3). NAO-FLASHABLE: nao chama netd/ip/nft/bpftool nem executa
o manifesto.

```sh
python3 gen_fixtures.py
# fixtures sao wrappers {name, expect, manifest}; a CLI recebe o manifesto puro:
python3 -c "import json;print(json.dumps(json.load(open('fixtures/pass-desenho-honesto.json'))['manifest']))" > /tmp/m.json
python3 checker.py /tmp/m.json
python3 -m pytest ../../../tests/test_swarm_w3_73_net3.py -q
```

Ver `docs/swarm/w3-73-net3.md`.
