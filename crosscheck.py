"""Accounting cross-check with SQLite; never imports or calls replay.py."""
import argparse
import datetime as dt
import json
import math
import sqlite3
from pathlib import Path

HERE=Path(__file__).resolve().parent
DAY=86400000

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def epoch(s):
    if len(s)==10: s+="T00:00:00Z"
    t=dt.datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.utcoffset()!=dt.timedelta(0): raise ValueError("Non-UTC date")
    return int(t.timestamp()*1000)

def numeric(v):
    if type(v) not in (int,float) or not math.isfinite(v): raise ValueError("Bad input number")
    return v

def verify(data, expected):
    c=sqlite3.connect(":memory:")
    c.row_factory=sqlite3.Row
    c.executescript("""
        CREATE TABLE candles(ts INTEGER PRIMARY KEY,open REAL NOT NULL CHECK(open>0),close REAL NOT NULL CHECK(close>0));
        CREATE TABLE funding(ts INTEGER PRIMARY KEY,rate REAL NOT NULL);
        CREATE TABLE decisions(window TEXT NOT NULL,ordinal INTEGER NOT NULL,ts INTEGER NOT NULL,
            side INTEGER NOT NULL CHECK(side IN (-1,1)),fraction REAL NOT NULL CHECK(fraction IN (0,0.5,1)),
            PRIMARY KEY(window,ordinal));
    """)
    c.executemany("INSERT INTO candles VALUES(?,?,?)",
                  ((p["time"],numeric(p["open"]),numeric(p["close"])) for p in read(data/"candles.json")))
    c.executemany("INSERT INTO funding VALUES(?,?)",
                  ((p["timestamp"],numeric(p["rate_usd_per_btc"])) for p in read(data/"funding.json")))
    ledger=read(HERE/"decisions.json")
    if (ledger["schema"],ledger["instrument"],ledger["initial_capital"])!=(1,"PF_XBTUSD",100): raise ValueError("Incorrect ledger scope")
    for run in ledger["sessions"]:
        b,e=epoch(run["begin"]),epoch(run["end_exclusive"])
        if e-b!=20*DAY or len(run["decisions"])!=4: raise ValueError("Window shape differs")
        for t in range(b-8*DAY,e+DAY,DAY):
            if c.execute("SELECT 1 FROM candles WHERE ts=?",(t,)).fetchone() is None: raise ValueError("Missing daily candle")
        for j,dec in enumerate(run["decisions"]):
            t=epoch(dec["date"]); ts0=epoch(dec["last_visible_close_at"])
            if t!=b+5*DAY*j or ts0!=t-DAY or not dec["reason"].strip():
                raise ValueError("Chronology or rationale differs")
            s={"long":1,"short":-1}[dec["direction"]]
            u,v=[c.execute("SELECT close FROM candles WHERE ts=?",(t-k*DAY,)).fetchone()[0] for k in (2,6)]
            if (u-v)*s<=0: raise ValueError("Decision direction fails benchmark cross-check")
            c.execute("INSERT INTO decisions VALUES(?,?,?,?,?)",(run["id"],j,t,s,numeric(dec["fraction"])))
    groups={}
    for row in c.execute((HERE/"audit.sql").read_text(encoding="utf-8")):
        p=row["fraction"]>0
        if row["funded_hours"]!=(row["n"]*24 if p else 0):
            raise ValueError("Insufficient realized funding coverage")
        groups.setdefault((row["window"],row["label"]),{}).setdefault(row["ordinal"],[]).append(row)
    for result in expected:
        names={k for k in result if k!="id"}
        if names!={"reassess_5d","hold_10d","reassess_5d_stress","hold_10d_stress"}:
            raise ValueError("Unexpected report scenarios")
    if set(groups)!={(x["id"],k) for x in expected for k in x if k!="id"}:
        raise ValueError("Windows/scenarios do not match")
    comparisons=[]
    for result in expected:
        for label,ref in result.items():
            if label=="id":continue
            trades=groups[(result["id"],label)]
            cumulative=peak=drawdown=0.0; blocks=[]; turns=0
            nominal={k:0. for k in ("position_in","position_out","fee_in","fee_out","carry")}
            for steps in trades.values():
                if len(steps)!=steps[0]["span"] or steps[-1]["n"]!=steps[0]["span"]:
                    raise ValueError("Incomplete daily settlement path")
                for row in steps:
                    profit=math.fsum(row[k] for k in nominal)
                    equity=100+cumulative+profit
                    high=max(100+peak,equity)
                    peak=high-100
                    drawdown=max(drawdown,(high-equity)/high*100)
                cumulative+=profit
                blocks.append(profit)
                turns+=int(row["fraction"]>0)
                for k in nominal:nominal[k]+=row[k]
            if len(blocks)!=len(ref["blocks"]) or turns!=ref["turns"]:
                raise ValueError("Block count or position count differs")
            delta=max(abs(cumulative-ref["cum"]),abs(drawdown-ref["dd"]),*(abs(a-b) for a,b in zip(blocks,ref["blocks"])))
            if delta>1e-8: raise ValueError(f"{result['id']} / {label}: comparison failed by {delta:.9g}")
            comparisons.append(dict(window=result["id"],scenario=label,net=cumulative,drawdown_pct=drawdown,
                positions=turns,max_absolute_difference=delta,block_results=blocks,net_components=nominal))
    return dict(status="pass",comparison_tolerance=1e-8,max_absolute_difference=max(v["max_absolute_difference"] for v in comparisons),comparisons=comparisons)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--market-dir",required=True,type=Path)
    p.add_argument("--primary-report",type=Path,default=HERE/"verified-report.json")
    p.add_argument("--output",type=Path)
    args=p.parse_args()
    res=verify(args.market_dir,read(args.primary_report))
    report=json.dumps(res,ensure_ascii=False,indent=2)+"\n"
    if args.output:args.output.write_text(report,encoding="utf-8")
    print(report,end="")

if __name__=="__main__":
    main()
