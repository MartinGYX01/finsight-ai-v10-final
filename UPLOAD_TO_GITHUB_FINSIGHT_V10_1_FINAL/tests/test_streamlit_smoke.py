from __future__ import annotations

from pathlib import Path
import unittest

from streamlit.testing.v1 import AppTest


class StreamlitReportSmokeTests(unittest.TestCase):
    def test_chinese_risk_first_report_renders(self) -> None:
        fixture = Path(__file__).parent / "fixtures" / "report_smoke_app.py"
        app = AppTest.from_file(str(fixture), default_timeout=30).run(timeout=30)
        self.assertEqual(list(app.exception), [])
        self.assertEqual(len(app.tabs), 7)
        markdown = "\n".join(item.value for item in app.markdown)
        self.assertIn("工业富联", markdown)
        self.assertIn("高风险", markdown)
        self.assertIn("市场价格", markdown)


if __name__ == "__main__":
    unittest.main()

