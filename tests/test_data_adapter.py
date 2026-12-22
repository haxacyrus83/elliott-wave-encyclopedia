import pathlib
import tempfile
import unittest

from tools.data_adapter import load_ohlcv_csv, load_snapshot, normalize_ohlcv_bars, save_snapshot


class TestDataAdapter(unittest.TestCase):
    def test_normalizes_mixed_timezones_to_utc_and_passes(self):
        snap = normalize_ohlcv_bars(
            [
                {"timestamp": "2026-01-01T02:00:00+02:00", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 50},
                {"timestamp": "2026-01-01T01:00:00Z", "open": 11, "high": 13, "low": 10, "close": 12, "volume": 60},
            ],
            metadata={"instrument": "BTCUSDT", "interval_seconds": 3600},
        )
        self.assertEqual(snap["status"], "PASS")
        self.assertEqual(snap["bars"][0]["timestamp"], "2026-01-01T00:00:00Z")
        self.assertEqual(snap["metadata"]["instrument"], "BTCUSDT")

    def test_loads_csv_without_silently_fixing_corrupt_ohlc(self):
        csv_text = (
            "timestamp,open,high,low,close,volume\n"
            "2026-01-01T00:00:00Z,10,9,8,9.5,100\n"
            "2026-01-01T01:00:00Z,9.5,11,9,10.5,120\n"
        )
        snap = load_ohlcv_csv(csv_text)
        self.assertEqual(snap["status"], "FAIL")

    def test_snapshot_roundtrip_and_tamper_detection(self):
        snap = normalize_ohlcv_bars([
            {"timestamp": "2026-01-01T00:00:00Z", "open": 10, "high": 12, "low": 9, "close": 11, "volume": 50},
            {"timestamp": "2026-01-01T01:00:00Z", "open": 11, "high": 13, "low": 10, "close": 12, "volume": 60},
        ])
        with tempfile.TemporaryDirectory() as td:
            p = pathlib.Path(td) / "snap.json"
            save_snapshot(snap, p)
            loaded = load_snapshot(p)
            self.assertEqual(loaded["normalized_data_hash"], snap["normalized_data_hash"])
            p.write_text(p.read_text(encoding="utf-8").replace('"close": 12', '"close": 999'), encoding="utf-8")
            with self.assertRaises(ValueError):
                load_snapshot(p)


if __name__ == "__main__":
    unittest.main()
