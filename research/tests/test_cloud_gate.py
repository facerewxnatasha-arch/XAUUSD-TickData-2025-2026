import json
import tempfile
import unittest
from pathlib import Path

from research.cloud_gate import evaluate


class CloudGateTests(unittest.TestCase):
    def test_empty_repository_is_blocked(self):
        with tempfile.TemporaryDirectory() as tmp:
            blockers = evaluate(Path(tmp))
            self.assertTrue(blockers)
            self.assertTrue(any("decoder validation" in item for item in blockers))
            self.assertTrue(any("OHLC provenance" in item for item in blockers))
            self.assertTrue(any("optimizer runner" in item for item in blockers))

    def test_complete_prerequisites_pass(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "data/reference").mkdir(parents=True)
            (root / "data/decoded").mkdir(parents=True)
            (root / "data/ohlc").mkdir(parents=True)
            (root / "research").mkdir()
            for path in [
                "data/reference/mt5_ticks_2025.csv",
                "data/decoded/tkc_ticks_2025.csv",
                "data/ohlc/XAUUSD_2025.csv",
            ]:
                (root / path).write_text("sample\n", encoding="utf-8")
            (root / "config/decoder_validation.json").write_text(json.dumps({
                "status": "PASS",
                "comparison": {
                    "status": "PASS",
                    "mt5_reference_export": "data/reference/mt5_ticks_2025.csv",
                    "decoded_tkc_export": "data/decoded/tkc_ticks_2025.csv",
                },
            }), encoding="utf-8")
            (root / "config/ohlc_provenance.json").write_text(json.dumps({
                "status": "PASS",
                "source": "documented broker export",
                "timezone_confirmed": True,
                "broker_timezone": "Example/Confirmed",
                "bars_file": "data/ohlc/XAUUSD_2025.csv",
                "coverage_start": "2025-01-01",
                "coverage_end": "2026-01-01",
            }), encoding="utf-8")
            (root / "research/autonomous_loop.py").write_text(
                "# parser supports --resume and --max-runtime-seconds\n", encoding="utf-8"
            )
            self.assertEqual(evaluate(root), [])

    def test_paths_cannot_escape_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "config").mkdir()
            (root / "research").mkdir()
            (root / "config/decoder_validation.json").write_text(json.dumps({
                "status": "PASS", "comparison": {
                    "status": "PASS",
                    "mt5_reference_export": "../../outside.csv",
                    "decoded_tkc_export": "../../outside2.csv",
                }
            }), encoding="utf-8")
            self.assertTrue(any("repository-relative" in item for item in evaluate(root)))


if __name__ == "__main__":
    unittest.main()
