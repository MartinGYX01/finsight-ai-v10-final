import os
import unittest
from unittest.mock import patch

from modules.market_intelligence import build_market_brief


class HomepageMarketBriefTests(unittest.TestCase):
    def test_default_homepage_does_not_download_quotes(self) -> None:
        with patch.dict(os.environ, {"FINSIGHT_LIVE_HOMEPAGE": "0"}, clear=False):
            with patch(
                "modules.market_intelligence.fetch_stock_history",
                side_effect=AssertionError("homepage startup must remain offline"),
            ):
                brief = build_market_brief("US")

        self.assertFalse(brief.live)
        self.assertEqual(len(brief.popular), 4)
        self.assertEqual(brief.popular[0].symbol, "NVDA")
        self.assertTrue(all(item.price is None for item in brief.popular))


if __name__ == "__main__":
    unittest.main()
