import unittest
from tools.ohlcv_integrity_gate import validate_ohlcv

def good():
    return {"interval_seconds":60,"bars":[
        {"timestamp":"2026-01-01T00:00:00Z","open":10,"high":12,"low":9,"close":11,"volume":100},
        {"timestamp":"2026-01-01T00:01:00Z","open":11,"high":13,"low":10,"close":12,"volume":120}
    ]}

class TestOHLCVIntegrity(unittest.TestCase):
    def test_valid_series_passes(self):
        self.assertEqual(validate_ohlcv(good())["status"],"PASS")

    def test_high_below_close_fails(self):
        d=good();d["bars"][0]["high"]=10.5
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_low_above_open_fails(self):
        d=good();d["bars"][0]["low"]=10.5
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_duplicate_timestamp_fails(self):
        d=good();d["bars"][1]["timestamp"]=d["bars"][0]["timestamp"]
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_out_of_order_timestamp_fails(self):
        d=good();d["bars"].reverse()
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_timezone_naive_timestamp_fails(self):
        d=good();d["bars"][0]["timestamp"]="2026-01-01T00:00:00"
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_missing_volume_warns(self):
        d=good();del d["bars"][0]["volume"]
        self.assertEqual(validate_ohlcv(d)["status"],"WARN")

    def test_negative_volume_fails(self):
        d=good();d["bars"][0]["volume"]=-1
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

    def test_gap_warns_when_interval_declared(self):
        d=good();d["bars"][1]["timestamp"]="2026-01-01T00:05:00Z"
        self.assertEqual(validate_ohlcv(d)["status"],"WARN")

    def test_empty_series_unknown(self):
        self.assertEqual(validate_ohlcv({"bars":[]})["status"],"UNKNOWN")

    def test_nan_price_fails(self):
        d=good();d["bars"][0]["close"]="NaN"
        self.assertEqual(validate_ohlcv(d)["status"],"FAIL")

if __name__=="__main__": unittest.main()
