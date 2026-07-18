from __future__ import annotations

import unittest

import pandas as pd

from modules.research_engine import (
    build_scorecards,
    composite_risk,
    data_quality_summary,
    detect_contradictions,
    enrich_financial_trends,
    price_statistics,
)


class ResearchEngineTests(unittest.TestCase):
    def setUp(self) -> None:
        periods = pd.to_datetime(["2022-12-31", "2023-12-31", "2024-12-31"])
        self.trends = enrich_financial_trends(pd.DataFrame({
            "revenue": [100.0, 130.0, 192.0],
            "gross_profit": [18.0, 22.0, 30.0],
            "operating_income": [7.0, 8.0, 9.0],
            "net_income": [5.0, 8.0, 10.0],
            "ocf": [6.0, 7.0, 2.0],
            "capex": [-2.0, -2.0, -2.0],
            "assets": [100.0, 120.0, 140.0],
            "equity": [70.0, 82.0, 94.0],
            "debt": [25.0, 28.0, 34.0],
            "receivables": [12.0, 18.0, 30.0],
            "inventory": [9.0, 12.0, 16.0],
            "shares": [10.0, 10.2, 10.4],
        }, index=periods))
        prices = pd.Series([100, 120, 90, 150, 80, 140], index=pd.date_range("2025-01-01", periods=6))
        self.history = pd.DataFrame({"Close": prices})

    def test_cash_conversion_uses_same_row(self) -> None:
        self.assertAlmostEqual(self.trends.iloc[-1]["ocf_to_net_income"], 0.2)

    def test_price_risk_not_overridden_by_balance_sheet(self) -> None:
        stats = price_statistics(self.history)
        risk = composite_risk(stats, self.trends)
        self.assertIn(risk["label"], {"Moderate", "High"})
        self.assertEqual(risk["balance_sheet_risk"], "Low")

    def test_contradictions_find_growth_cash_and_market_risk(self) -> None:
        stats = price_statistics(self.history)
        findings = detect_contradictions(self.trends, {"trailing_pe": 28.1, "forward_pe": 15.9}, stats)
        self.assertGreaterEqual(len(findings), 3)
        joined = " ".join(item["fact"] for item in findings)
        self.assertIn("Operating cash flow", joined)

    def test_scores_expose_formula_and_missing(self) -> None:
        cards = build_scorecards(self.trends, {"trailing_pe": 28.1, "forward_pe": 15.9}, price_statistics(self.history))
        self.assertEqual(len(cards), 4)
        self.assertTrue(all(card.formula for card in cards))

    def test_data_quality_reports_missing_fields(self) -> None:
        quality = data_quality_summary(
            {"company_name": "Test", "exchange": "SSE", "currency": "CNY", "sector": "Technology", "industry": "Communication Equipment", "market_cap": 1},
            self.trends,
            [],
            price_statistics(self.history),
            ["Unit test provider"],
        )
        self.assertGreater(quality["completeness"], 50)
        self.assertEqual(quality["sources"], ["Unit test provider"])


if __name__ == "__main__":
    unittest.main()

