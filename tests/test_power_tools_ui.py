"""Contract tests for v1.2.0 Power Tools & Safety UI controls."""

import pathlib
import unittest


class PowerToolsUIContractTests(unittest.TestCase):
    def test_html_and_js_expose_emergency_stop_invoice_batch_and_cloud_controls(self):
        html = pathlib.Path("web/templates/index.html").read_text(encoding="utf-8")
        js = pathlib.Path("web/static/app.js").read_text(encoding="utf-8")
        for element_id in (
            "power-tools-btn",
            "power-tools-modal",
            "emergency-stop-btn",
            "safety-resume-btn",
            "invoice-picker",
            "batch-picker",
            "cloud-status-text",
        ):
            self.assertIn(element_id, html)
        for endpoint in (
            "/safety/status",
            "/safety/emergency-stop",
            "/safety/resume",
            "/invoice/extract",
            "/batch/process",
            "/hybrid/status",
        ):
            self.assertIn(endpoint, js)


if __name__ == "__main__":
    unittest.main()
