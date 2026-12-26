"""FSM temporal mailbox7: epoch/seq/ACK/retry/suspend/restart. Offline, HW=0."""
import re
LANE="w7-73-mailbox7"; KERNEL="7.3"
KINDS={"scp-ipi","gpueb","gce","modem-ccif","adsp-ipic"}
EVENTS={"probe","ready","send","ack","timeout","retry","suspend","resume","restart","remove","drain"}
SEQ_EVENTS={"send","ack","timeout","retry"}
ACK_DEADLINE_MS=5000; MAX_RETRIES=2
NAME=re.compile(r"^[a-z][a-z0-9-]{2,40}$")
def _int(v): return type(v) is int
def validate(doc):
    e=[]
    if type(doc) is not dict: return ["documento nao-objeto"]
    if set(doc)!={"lane","kernel","flashable","authorizes","hw_evidence","channels"}:
        e.append(f"chaves envelope {sorted(doc)}")
    if doc.get("lane")!=LANE: e.append("lane")
    if doc.get("kernel")!=KERNEL: e.append("kernel")
    if doc.get("flashable") is not False: e.append("flashable!=false")
    if doc.get("authorizes") is not False: e.append("authorizes!=false")
    if not _int(doc.get("hw_evidence")) or doc.get("hw_evidence")!=0: e.append("hw_evidence!=0-int")
    chs=doc.get("channels")
    if type(chs) is not list or not chs: return e+["channels vazio/nao-lista"]
    seen=set()
    for ch in chs:
        if type(ch) is not dict or set(ch)!={"name","kind","bound","trace"}:
            e.append(f"canal chaves {ch!r}"); continue
        name,kind,bound,trace=ch["name"],ch["kind"],ch["bound"],ch["trace"]
        if type(name) is not str or not NAME.match(name): e.append(f"nome {name!r}"); continue
        if name in seen: e.append(f"nome duplicado {name}")
        seen.add(name)
        if kind not in KINDS: e.append(f"{name}: kind {kind!r}"); continue
        if type(bound) is not bool: e.append(f"{name}: bound nao-bool"); continue
        if type(trace) is not list: e.append(f"{name}: trace nao-lista"); continue
        # CCIF modem UNBOUND no 6.6: nao promover, nenhum evento/IPI real
        if kind=="modem-ccif" and (bound is not False or trace):
            e.append(f"{name}: modem-ccif deve ser UNBOUND com trace vazio"); continue
        if bound is False and trace:
            e.append(f"{name}: unbound com trace"); continue
        if bound is True and not trace:
            e.append(f"{name}: bound sem trace"); continue
        e+=_trace(name,trace)
    return e
def _trace(name,trace):
    e=[]; state="unprobed"; epoch=0; last_seq=0; out=None; retries=0; sent_t=None; last_t=-1
    for i,ev in enumerate(trace):
        p=f"{name}[{i}]"
        if type(ev) is not dict or set(ev)!={"t_ms","event","epoch","seq"}:
            e.append(f"{p}: chaves"); continue
        t,event,ep,seq=ev["t_ms"],ev["event"],ev["epoch"],ev["seq"]
        if not _int(t) or t<0: e.append(f"{p}: t_ms"); continue
        if t<=last_t: e.append(f"{p}: t_ms nao-estritamente-crescente")
        last_t=t
        if event not in EVENTS: e.append(f"{p}: event {event!r}"); continue
        if not _int(ep) or ep<0: e.append(f"{p}: epoch"); continue
        if event in SEQ_EVENTS:
            if not _int(seq) or seq<1: e.append(f"{p}: seq deve int>=1"); continue
        elif seq is not None:
            e.append(f"{p}: seq deve null"); continue
        if state=="removed": e.append(f"{p}: evento apos remove"); continue
        # epoch: restart avanca exatamente +1; resto igual ao corrente (probe=0)
        if event=="restart":
            if ep!=epoch+1: e.append(f"{p}: restart epoch {ep}!={epoch}+1")
        elif ep!=epoch:
            e.append(f"{p}: epoch obsoleto/futuro {ep}!={epoch} (ACK/evento stale)")
        def bad(msg): e.append(f"{p}: {msg} em estado {state}")
        if event=="probe":
            if state!="unprobed": bad("probe")
            else: state="probed"
        elif event=="ready":
            if state!="probed": bad("ready sem probe/resume-handshake")
            else: state="ready"
        elif event=="send":
            if state!="ready": bad("send (exige ready, sem outstanding/suspend)")
            elif seq<=last_seq: e.append(f"{p}: seq regressao/reuso {seq}<={last_seq} no epoch")
            else: state="inflight"; out=seq; last_seq=seq; retries=0; sent_t=t
        elif event=="ack":
            if state!="inflight": bad("ack sem outstanding")
            elif seq!=out: e.append(f"{p}: ack seq {seq}!=outstanding {out}")
            elif t-sent_t>ACK_DEADLINE_MS: e.append(f"{p}: ack apos deadline {ACK_DEADLINE_MS}ms")
            else: state="ready"; out=None
        elif event=="timeout":
            if state!="inflight": bad("timeout sem outstanding")
            elif seq!=out: e.append(f"{p}: timeout seq {seq}!=outstanding {out}")
            else: state="timedout"
        elif event=="retry":
            if state!="timedout": bad("retry sem timeout")
            elif seq!=out: e.append(f"{p}: retry nao-idempotente seq {seq}!=outstanding {out}")
            elif retries>=MAX_RETRIES: e.append(f"{p}: retries>{MAX_RETRIES}")
            else: retries+=1; state="inflight"; sent_t=t
        elif event=="drain":
            if state!="timedout": bad("drain (so apos timeout, abandona outstanding)")
            else: state="ready"; out=None
        elif event=="suspend":
            if state!="ready": bad("suspend com outstanding/sem ready (drenar antes)")
            else: state="suspended"
        elif event=="resume":
            if state!="suspended": bad("resume")
            else: state="probed"  # exige novo ready antes de send
        elif event=="restart":
            if state=="unprobed": bad("restart sem probe")
            else: state="probed"; epoch=ep; out=None; last_seq=0; retries=0
        elif event=="remove":
            if state=="unprobed": bad("remove sem probe")
            else: state="removed"; out=None
    return e
