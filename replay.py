"""Offline accounting for recorded decisions. No exchange client."""
import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path

DAY = 86400000
HOUR = 3600000
FEE = 0.0005
ROOT = Path(__file__).resolve().parent

def stamp(s):
    return int(datetime.fromisoformat(s.replace("Z", "+00:00")).astimezone(timezone.utc).timestamp()*1000) if "T" in s else int(datetime.strptime(s, "%Y-%m-%d").replace(tzinfo=timezone.utc).timestamp()*1000)

def canonical(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)+"\n").encode()

def sha(value):
    return hashlib.sha256(canonical(value)).hexdigest()

def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))

def index(records, key):
    result = {}
    for row in records:
        ts = row[key]
        if type(ts) is not int or ts in result:
            raise ValueError(f"Bad or duplicate timestamp: {ts}")
        result[ts] = row
    return result

def finite(value):
    if not isinstance(value, (int, float)) or isinstance(value, bool) or not math.isfinite(value):
        raise ValueError(f"Nonfinite/non-numeric value: {value!r}")
    return value

def opened(d, t):
    price = finite(d[t]["open"])
    if price <= 0:
        raise ValueError("Invalid daily open")
    return price

def direction(d, t):
    a, b = finite(d[t-2*DAY]["close"]), finite(d[t-6*DAY]["close"])
    if min(a,b) <= 0:
        raise ValueError("Invalid daily close")
    return (a>b)-(a<b)

def simulate(plan, duration, candles, funding, capital, slip, conservative=False):
    cum = peak = dd = 0.0
    turns = 0
    blocks = []
    for t, side, fraction in plan:
        if fraction == 0:
            blocks.append(0.0)
            continue
        turns += 1
        entry = opened(candles,t)*(1+side*slip)
        qty = capital*fraction/entry
        carry = 0.0
        for h in range(t+HOUR,t+duration*DAY+HOUR,HOUR):
            if h not in funding:
                raise ValueError(f"Missing funding hour: {h}; do not impute a gain.")
            rate = finite(funding[h]["rate_usd_per_btc"])
            carry += abs(rate) if conservative else side*rate
            if (h-t)%DAY == 0:
                out = opened(candles,h)*(1-side*slip)
                pnl = qty*(side*(out-entry)-FEE*(out+entry)-carry)
                peak = max(peak,cum+pnl)
                dd = max(dd,100*(peak-cum-pnl)/(capital+peak))
        cum += pnl
        blocks.append(pnl)
    return dict(cum=cum,dd=dd,bound=0,turns=turns,blocks=blocks)

def replay(ledger, candlesticks, settlements):
    if ledger.get("schema") != 1 or ledger.get("instrument") != "PF_XBTUSD" or ledger.get("initial_capital") != 100:
        raise ValueError("Unsupported ledger schema, instrument or capital")
    candles = index(candlesticks,"time")
    funding = index(settlements,"timestamp")
    seen=set()
    out=[]
    for window in ledger["sessions"]:
        key=window["id"]
        if key in seen:
            raise ValueError(f"Duplicate window {key}")
        seen.add(key)
        begin,end=stamp(window["begin"]),stamp(window["end_exclusive"])
        if end-begin != 20*DAY or len(window["decisions"]) != 4:
            raise ValueError("Expected 4 five-day decisions over a 20-day window")
        for t in range(begin-8*DAY,end+DAY,DAY):
            opened(candles,t)
        plan=[]
        for i,q in enumerate(window["decisions"]):
            t=stamp(q["date"])
            if t!=begin+i*5*DAY or stamp(q["last_visible_close_at"]) != t-DAY:
                raise ValueError("Invalid decision chronology or close cutoff")
            side={"long":1,"short":-1}.get(q["direction"])
            frac=finite(q["fraction"])
            if side!=direction(candles,t) or frac not in (0,.5,1) or not isinstance(q["reason"],str) or not q["reason"].strip():
                raise ValueError(f"Invalid decision for {q['date']}")
            plan.append((t,side,frac))
        out.append(dict(id=key,
            reassess_5d=simulate(plan,5,candles,funding,100,.0005),
            hold_10d=simulate(plan[::2],10,candles,funding,100,.0005),
            reassess_5d_stress=simulate(plan,5,candles,funding,100,.001,True),
            hold_10d_stress=simulate(plan[::2],10,candles,funding,100,.001,True)))
    return out

def compare(a,b,path="report"):
    if isinstance(b,dict):
        if not isinstance(a,dict) or a.keys()!=b.keys(): raise ValueError(f"Keys differ at {path}")
        for k in b: compare(a[k],b[k],f"{path}.{k}")
    elif isinstance(b,list):
        if not isinstance(a,list) or len(a)!=len(b): raise ValueError(f"Length differs at {path}")
        for i,(x,y) in enumerate(zip(a,b)): compare(x,y,f"{path}[{i}]")
    elif isinstance(b,(float,int)):
        if not math.isclose(a,b,abs_tol=1e-8,rel_tol=0): raise ValueError(f"Mismatch at {path}: {a} versus {b}")
    elif a!=b: raise ValueError(f"Mismatch at {path}")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--market-dir",type=Path,required=True)
    p.add_argument("--output",type=Path)
    opt=p.parse_args()
    ledger=load(ROOT/"decisions.json")
    c=load(opt.market_dir/"candles.json")
    f=load(opt.market_dir/"funding.json")
    locked=load(ROOT/"inputs.sha256.json")
    for k,data in (("decisions",ledger),("candles",c),("funding",f)):
        if sha(data)!=locked[k]: raise SystemExit(f"Fingerprint mismatch: {k}; use the documented input version.")
    a=replay(ledger,c,f)
    compare(a,load(ROOT/"observed-summary.json"))
    payload=json.dumps(a,ensure_ascii=False,indent=2)+"\n"
    if opt.output: opt.output.write_text(payload,encoding="utf-8")
    print(payload,end="")

if __name__=="__main__":
    main()
