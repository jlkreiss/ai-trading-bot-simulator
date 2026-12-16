-- Counter-calculation for the recorded dates. All values are cash flows in USD.
WITH RECURSIVE
day_n(n) AS (SELECT 1 UNION ALL SELECT n+1 FROM day_n WHERE n<10),
variants(label,span,epsilon,funding_stress) AS (
  VALUES ('reassess_5d',5,0.0005,0),('hold_10d',10,0.0005,0),
         ('reassess_5d_stress',5,0.001,1),('hold_10d_stress',10,0.001,1)
),
entry_terms AS (
 SELECT d.window,d.ordinal,v.label,v.span,v.epsilon,v.funding_stress,
   d.ts,d.side,d.fraction,c.open+c.open*d.side*v.epsilon AS entry_px
 FROM decisions d JOIN candles c ON c.ts=d.ts
 CROSS JOIN variants v
 WHERE v.span=5 OR d.ordinal%2=0
),
entry_qty AS (
 SELECT e.*,100.0*e.fraction/e.entry_px AS units FROM entry_terms e
),
close_terms AS (
 SELECT e.*, n.n, c.open-c.open*e.side*e.epsilon AS exit_px
 FROM entry_qty e JOIN day_n n ON n.n<=e.span
 JOIN candles c ON c.ts=e.ts+n.n*86400000
),
ledger AS (
 SELECT q.window,q.ordinal,q.label,q.n,q.span,q.fraction,
  -- Long pays for entry, receives closing proceeds. Short is the reverse.
  -q.side*q.units*q.entry_px AS position_in,
   q.side*q.units*q.exit_px AS position_out,
  -q.units*q.entry_px*0.0005 AS fee_in,
  -q.units*q.exit_px*0.0005 AS fee_out,
  -q.units*coalesce(sum(CASE WHEN q.funding_stress=1 THEN abs(f.rate) ELSE q.side*f.rate END),0) AS carry,
  count(f.ts) AS funded_hours
 FROM close_terms q
 LEFT JOIN funding f ON f.ts>q.ts AND f.ts<=q.ts+q.n*86400000 AND q.fraction>0
 GROUP BY q.window,q.ordinal,q.label,q.n
)
SELECT window,ordinal,label,n,span,fraction,position_in,position_out,fee_in,fee_out,carry,funded_hours
FROM ledger ORDER BY window,label,ordinal,n;
