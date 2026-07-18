from pathlib import Path
import unittest

from modules.data_fetcher import _history_from_chart


class CloudTransportTests(unittest.TestCase):
    def test_chart_json_is_normalized_without_native_client(self) -> None:
        frame = _history_from_chart(
            {
                "timestamp": [1704067200, 1704153600],
                "indicators": {
                    "quote": [{
                        "open": [10.0, 10.5],
                        "high": [11.0, 12.0],
                        "low": [9.5, 10.0],
                        "close": [10.5, 11.5],
                        "volume": [1000, 1500],
                    }],
                    "adjclose": [{"adjclose": [10.4, 11.4]}],
                },
            }
        )
        self.assertEqual(len(frame), 2)
        self.assertAlmostEqual(float(frame.iloc[-1]["Close"]), 11.4)
        self.assertEqual(frame.attrs["data_provider"], "Yahoo Finance chart API")

    def test_cloud_requirements_have_no_native_yahoo_client(self) -> None:
        requirements = (Path(__file__).parents[1] / "requirements.txt").read_text()
        self.assertNotIn("yfinance", requirements.casefold())
        self.assertNotIn("curl_cffi", requirements.casefold())


if __name__ == "__main__":
    unittest.main()
