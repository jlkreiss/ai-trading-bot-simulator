"""Normalize public historical inputs; GET only, no account, key or order API."""
import argparse
import json
from pathlib import Path
from urllib.request import urlopen
from replay import ROOT, DAY, load, stamp, canonical, sha

CANDLES = "https://futures.kraken.com/api/charts/v1/trade/PF_XBTUSD/1d"
FUNDING = "https://futures.kraken.com/derivatives/api/v3/historical-funding-rates?symbol=PF_XBTUSD"

def fetch(url):
    with urlopen(url,timeout=25) as r:
        return json.load(r)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=Path("market"))
    parser.add_argument("--raw-dir",type=Path,help="Use raw candle-0.json, candle-1.json and funding-history.json instead of fetching")
    x=parser.parse_args()
    ledger=load(ROOT/"decisions.json")
    windows=[(stamp(w["begin"]),stamp(w["end_exclusive"])) for w in ledger["sessions"]]
    cs={}
    for i,(begin,end) in enumerate(windows):
        data=load(x.raw_dir/f"candle-{i}.json") if x.raw_dir else fetch(CANDLES+f"?from={(begin-8*DAY)//1000}&to={end//1000}")
        seen=set()
        for row in data["candles"]:
            t=int(row["time"])
            if begin-8*DAY<=t<=end:
                if t in seen: raise ValueError("Duplicate daily candle")
                seen.add(t)
                cs[t]={"time":t,**{k:float(row[k]) for k in ("open","high","low","close")}}
    data=load(x.raw_dir/"funding-history.json") if x.raw_dir else fetch(FUNDING)
    fs={}
    for row in data["rates"]:
        t=stamp(row["timestamp"])
        if any(begin<t<=end for begin,end in windows):
            if t in fs: raise ValueError("Duplicate funding")
            fs[t]={"timestamp":t,"rate_usd_per_btc":float(row["fundingRate"])}
    result={"candles":[cs[t] for t in sorted(cs)],"funding":[fs[t] for t in sorted(fs)]}
    expected=load(ROOT/"inputs.sha256.json")
    for k,v in result.items():
        if sha(v)!=expected[k]:
            raise SystemExit(f"Public {k} data differ from the checked snapshot; not writing unverified inputs.")
    x.out.mkdir(parents=True,exist_ok=True)
    for k,v in result.items(): (x.out/f"{k}.json").write_bytes(canonical(v))
    print("Both public inputs match the recorded fingerprint.")

if __name__=="__main__":
    main()
