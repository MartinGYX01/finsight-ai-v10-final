from __future__ import annotations

import time
import unittest

from modules.security_master import infer_numeric_symbol, resolve_security, search_local


class SecuritySearchTests(unittest.TestCase):
    def assert_symbol(self, query: str, expected: str, market: str = "All") -> None:
        resolved = resolve_security(query, market, allow_remote=False)
        self.assertIsNotNone(resolved, query)
        self.assertEqual(resolved.yahoo_symbol, expected)

    def test_required_a_share_queries(self) -> None:
        self.assertEqual(search_local("601", selected_market="China A")[0].security.yahoo_symbol, "601138.SS")
        self.assert_symbol("601138", "601138.SS", "China A")
        self.assert_symbol("601138.SS", "601138.SS", "China A")
        self.assert_symbol("工业富联", "601138.SS")
        self.assert_symbol("富士康工业互联网", "601138.SS")
        self.assert_symbol("Foxconn Industrial Internet", "601138.SS")

    def test_required_hong_kong_queries(self) -> None:
        self.assert_symbol("腾讯", "0700.HK")
        self.assert_symbol("0700", "0700.HK", "Hong Kong")
        self.assert_symbol("0700.HK", "0700.HK")

    def test_required_us_queries(self) -> None:
        self.assert_symbol("Apple", "AAPL")
        self.assert_symbol("苹果", "AAPL")
        self.assert_symbol("AAPL", "AAPL")

    def test_required_malaysia_queries(self) -> None:
        self.assert_symbol("Maybank", "1155.KL")
        self.assert_symbol("马来亚银行", "1155.KL")
        self.assert_symbol("1155.KL", "1155.KL")

    def test_empty_unknown_and_typo(self) -> None:
        self.assertIsNone(resolve_security("", "All", allow_remote=False))
        self.assertEqual(search_local("definitely-not-a-listed-company"), [])
        self.assert_symbol("Appel", "AAPL")

    def test_numeric_inference(self) -> None:
        self.assertEqual(infer_numeric_symbol("600000", "China A"), ("600000.SS", "China A"))
        self.assertEqual(infer_numeric_symbol("300001", "China A"), ("300001.SZ", "China A"))

    def test_local_search_latency(self) -> None:
        started = time.perf_counter()
        for _ in range(200):
            search_local("601", selected_market="China A")
        elapsed_ms = (time.perf_counter() - started) * 1000 / 200
        self.assertLess(elapsed_ms, 20.0)


if __name__ == "__main__":
    unittest.main()

