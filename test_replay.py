import copy
import unittest
from replay import HOUR, DAY, replay, simulate, index, sha, compare

T = 1600000000000
def flat_candles():
    return {T:{"open":100.0},T+DAY:{"open":100.0}}
def hours(rate=0):
    return {T+i*HOUR:{"rate_usd_per_btc":rate} for i in range(1,25)}

class ReplayTests(unittest.TestCase):
    def test_exact_fee_and_slippage(self):
        for direction in (1,-1):
            with self.subTest(direction=direction):
                x=simulate([(T,direction,1)],1,flat_candles(),hours(),100,.0005)
                entry=100*(1+direction*.0005)
                expected=(100/entry)*(-.1-.1)
                self.assertAlmostEqual(x["cum"],expected,places=11)
    def test_positive_funding_debits_long_and_credits_short(self):
        for direction in (1,-1):
            for stress in (False,True):
                with self.subTest(direction=direction,stress=stress):
                    x=simulate([(T,direction,1)],1,flat_candles(),hours(.01),100,0,stress)
                    self.assertAlmostEqual(x["cum"],-.1-.24*(1 if stress else direction))
    def test_abstain_has_zero_cost_and_no_orders(self):
        x=simulate([(T,1,0)],1,flat_candles(),{},100,.0005)
        self.assertEqual((x["cum"],x["turns"],x["dd"]),(0,0,0))
    def test_missing_funding_fails_closed(self):
        f=hours(); del f[T+3*HOUR]
        with self.assertRaisesRegex(ValueError,"Missing funding hour"):
            simulate([(T,1,1)],1,flat_candles(),f,100,.0005)
    def test_duplicate_market_timestamp_rejected(self):
        with self.assertRaisesRegex(ValueError,"duplicate"):
            index([{"time":T},{"time":T}],"time")
    def test_input_fingerprint_changes_with_value(self):
        self.assertNotEqual(sha([{"time":T,"open":100.}]),sha([{"time":T,"open":101.}]))
    def test_output_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError,"Mismatch"):
            compare({"net":1.1},{"net":1.2})
    def test_bad_cutoff_rejected_before_trade(self):
        from datetime import datetime, timezone
        from replay import stamp
        t=stamp("2026-01-11")
        c=[{"time":i,"open":100.,"close":100.} for i in range(t-8*DAY,t+21*DAY,DAY)]
        d=dict(schema=1,instrument="PF_XBTUSD",initial_capital=100,sessions=[dict(id="bad",begin="2026-01-11",end_exclusive="2026-01-31",decisions=[dict(date="2026-01-11",last_visible_close_at="2026-01-11T00:00:00Z",direction="long",fraction=0,reason="example")]*4)])
        with self.assertRaisesRegex(ValueError,"cutoff"):
            replay(d,c,[])

if __name__=="__main__":
    unittest.main()
