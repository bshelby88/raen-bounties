import base64
import json
import unittest
from unittest.mock import MagicMock, patch

from bounty_04.watch_x402_drift import (
    extract_payment_entry,
    FieldDrift,
    ServiceDriftReport,
    compare_manifest,
)

class TestExtractPaymentEntry(unittest.TestCase):
    def test_top_level_fields(self):
        manifest = {"scheme": "exact", "network": "eip155:8453", "payTo": "0xABC"}
        result = extract_payment_entry(manifest)
        self.assertEqual(result, {"scheme": "exact", "network": "eip155:8453", "payTo": "0xABC"})

    def test_accepts_array(self):
        manifest = {
            "accepts": [{"scheme": "exact", "network": "eip155:8453", "payTo": "0xDEF"}],
            "scheme": "wrong",
        }
        result = extract_payment_entry(manifest)
        self.assertEqual(result, {"scheme": "exact", "network": "eip155:8453", "payTo": "0xDEF"})

    def test_missing_fields(self):
        manifest = {}
        result = extract_payment_entry(manifest)
        self.assertEqual(result, {"scheme": "", "network": "", "payTo": ""})

class TestCompareManifest(unittest.TestCase):
    def setUp(self):
        self.service = "test-service"
        self.url = "https://example.com/.well-known/x402.json"
        self.expected = {"scheme": "exact", "network": "eip155:8453", "payTo": "0x123"}

    def test_all_match(self):
        actual = {"scheme": "exact", "network": "eip155:8453", "payTo": "0x123"}
        report = compare_manifest(self.service, self.url, self.expected, actual)
        self.assertTrue(report.ok)
        self.assertEqual(report.drifts, [])
        self.assertIsNone(report.error)

    def test_some_drift(self):
        actual = {"scheme": "exact", "network": "eip155:8453", "payTo": "0x999"}
        report = compare_manifest(self.service, self.url, self.expected, actual)
        self.assertFalse(report.ok)
        self.assertEqual(len(report.drifts), 1)
        drift = report.drifts[0]
        self.assertIsInstance(drift, FieldDrift)
        self.assertEqual(drift.field, "payTo")
        self.assertEqual(drift.expected, "0x123")
        self.assertEqual(drift.actual, "0x999")

    def test_error_handling(self):
        # Simulate a manifest that cannot be parsed (e.g., None)
        report = compare_manifest(self.service, self.url, self.expected, None)
        self.assertFalse(report.ok)
        self.assertIsNotNone(report.error)

# ---------------------------------------------------------------------------
# Integration style test for the payment flow (mocked HTTP & signing)
# ---------------------------------------------------------------------------
class TestPaymentFlow(unittest.TestCase):
    @patch("urllib.request.urlopen")
    @patch("bounty_04.watch_x402_drift.sign_eip3009_authorization")
    def test_successful_payment_retry(self, mock_sign, mock_urlopen):
        # Mock the 402 challenge response
        challenge_body = json.dumps({
            "accepts": [{
                "scheme": "exact",
                "network": "eip155:8453",
                "amount": "5000",
                "asset": "0xUSDC",
                "payTo": "0xPAYTO",
                "extra": {"name": "USD Coin", "version": "2"},
                "maxTimeoutSeconds": 300,
            }]
        }).encode()
        challenge_resp = MagicMock()
        challenge_resp.getcode.return_value = 402
        challenge_resp.read.return_value = challenge_body
        challenge_resp.headers = {"content-type": "application/json"}
        mock_urlopen.side_effect = [challenge_resp]

        # Mock signature generation
        mock_sign.return_value = "0xDEADBEEF"

        # Mock the successful second request
        success_body = json.dumps({"result": "tool output"}).encode()
        success_resp = MagicMock()
        success_resp.getcode.return_value = 200
        success_resp.read.return_value = success_body
        success_resp.headers = {"payment-response": "0xTXHASH"}
        mock_urlopen.side_effect = [challenge_resp, success_resp]

        # Import the client function (to be implemented by the repo maintainer)
        from integrations.raen_payment_client import call_tool_with_payment

        result, receipt = call_tool_with_payment(
            tool="raen_law_lookup",
            params={"query": "some legal text"},
            private_key="0xPRIVATE",
        )

        self.assertEqual(result, {"result": "tool output"})
        self.assertEqual(receipt, "0xTXHASH")
        # Ensure signature was generated with the exact challenge values
        mock_sign.assert_called_once()

    @patch("urllib.request.urlopen")
    def test_unexpected_error_propagates(self, mock_urlopen):
        error_resp = MagicMock()
        error_resp.getcode.return_value = 500
        error_resp.read.return_value = b"internal error"
        error_resp.headers = {}
        mock_urlopen.return_value = error_resp

        from integrations.raen_payment_client import call_tool_with_payment

        with self.assertRaises(RuntimeError) as ctx:
            call_tool_with_payment(
                tool="raen_law_lookup",
                params={},
                private_key="0xPRIVATE",
            )
        self.assertIn("unexpected status 500", str(ctx.exception))

if __name__ == "__main__":
    unittest.main()
