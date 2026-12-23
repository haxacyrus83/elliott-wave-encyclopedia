import unittest
from tools.structure_counting_agent import validate_bars, detect_confirmed_pivots, screen_impulse, analyze

def sample_bars():
    # Deterministic oscillation with strict local highs/lows.
    closes=[10,11,13,11,9,10,14,12,8,9,15,12,7,9,16,13,6]
    return [{"timestamp":i,"open":c,"high":c+0.5,"low":c-0.5,"close":c,"volume":1} for i,c in enumerate(closes)]

class StructureCountingTests(unittest.TestCase):
    def test_valid_ohlcv(self): self.assertEqual(validate_bars(sample_bars()),[])
    def test_rejects_duplicate_timestamps(self):
        b=sample_bars(); b[3]["timestamp"]=b[2]["timestamp"]
        self.assertTrue(any("strictly increasing" in x for x in validate_bars(b)))
    def test_rejects_bad_ohlc_geometry(self):
        b=sample_bars(); b[2]["high"]=b[2]["close"]-1
        self.assertTrue(any("OHLC" in x for x in validate_bars(b)))
    def test_pivot_is_not_available_before_confirmation(self):
        b=sample_bars(); p=detect_confirmed_pivots(b,2,2)
        self.assertTrue(all(x["confirmation_index"]==x["index"]+2 for x in p))
        self.assertTrue(all(x["confirmed_at"]==b[x["index"]+2]["timestamp"] for x in p))
    def test_insufficient_impulse_stays_unknown(self):
        self.assertEqual(screen_impulse([])["status"],"UNKNOWN")
    def test_analyze_returns_provisional_and_no_lookahead(self):
        out=analyze({"symbol":"TEST","timeframe":"M1","bars":sample_bars()})
        self.assertEqual(out["status"],"PROVISIONAL")
        self.assertTrue(out["causality"]["no_lookahead"])
    def test_invalid_input_is_blocked(self):
        out=analyze({"bars":[{"timestamp":1}]})
        self.assertEqual(out["status"],"INVALID_DATA")

if __name__=="__main__": unittest.main()
