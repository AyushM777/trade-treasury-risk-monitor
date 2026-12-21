import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

from src.trade_dashboard import (
    TradeDataError,
    build_html,
    dashboard_data,
    load_trade_data,
)


class TradeDataTests(unittest.TestCase):
    def test_loads_and_calculates_monthly_trade_balance(self):
        sample = Path(__file__).parents[1] / "data" / "trade_demo.csv"
        records = load_trade_data(sample)
        self.assertEqual(len(records), 24)
        first = dashboard_data(records)[0]
        self.assertEqual(first["period"], "2025-01")
        self.assertEqual(
            Decimal(str(first["trade"]["Merchandise"]["balance"])),
            Decimal("-23000.0"),
        )

    def test_rejects_duplicate_observations(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "duplicate.csv"
            source.write_text(
                "period,trade_type,exports_usd_m,imports_usd_m\n"
                "2025-01,Services,10,8\n"
                "2025-01,services,11,8\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(TradeDataError, "duplicate observation"):
                load_trade_data(source)

    def test_rejects_negative_trade_amounts(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "negative.csv"
            source.write_text(
                "period,trade_type,exports_usd_m,imports_usd_m\n"
                "2025-01,Merchandise,-1,8\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(TradeDataError, "non-negative"):
                load_trade_data(source)

    def test_rejects_month_missing_a_trade_category(self):
        with tempfile.TemporaryDirectory() as directory:
            source = Path(directory) / "incomplete.csv"
            source.write_text(
                "period,trade_type,exports_usd_m,imports_usd_m\n"
                "2025-01,Services,10,8\n",
                encoding="utf-8",
            )
            with self.assertRaisesRegex(TradeDataError, "missing Merchandise"):
                load_trade_data(source)

    def test_html_escapes_source_note_and_includes_fx_scenario_controls(self):
        html = build_html([], "</script><script>alert(1)</script>")
        self.assertNotIn("</script><script>alert(1)</script>", html)
        self.assertIn("Illustrative FX sensitivity", html)
        self.assertIn("import-share", html)


if __name__ == "__main__":
    unittest.main()
