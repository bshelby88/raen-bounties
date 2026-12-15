import json
import os
import sys
import unittest
from unittest import mock
from pathlib import Path

# Ensure the module under test is importable
sys.path.append(str(Path(__file__).resolve().parents[2]))

from raen_agent_kit.buyers import gateway_tool_wrapper as wrapper

class TestGatewayToolWrapper(unittest.TestCase):
    def setUp(self):
        # Common test data
        self.tool = "raen_contract_analysis"
        self.params = {"contractText": "dummy contract"}
        os.environ["PRIVATE_KEY"] = "0x0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"
        os.environ["RAEN_MCP_KEY"] = "test-token"

    @mock.patch("raen_agent_kit.buyers.gateway_tool_wrapper.requests.post")
    def test_successful_call(self, mock_post):
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"result": {"riskScore": 42}}
        mock_post.return_value = mock_resp

        with mock.patch.object(sys, "argv", ["prog", self.tool, "--input", json.dumps(self.params)]):
            with mock.patch("builtins.print") as mock_print:
                wrapper.main()
                mock_print.assert_called_once_with(json.dumps({"riskScore": 42}, indent=2))

    @mock.patch("raen_agent_kit.buyers.gateway_tool_wrapper.requests.post")
    def test_402_retry_success(self, mock_post):
        # First response 402 with paymentTxHash
        first_resp = mock.Mock()
        first_resp.status_code = 402
        first_resp.json.return_value = {"paymentTxHash": "0xdeadbeef"}
        # Second response after payment signature
        second_resp = mock.Mock()
        second_resp.status_code = 200
        second_resp.json.return_value = {"result": {"riskScore": 7}}
        mock_post.side_effect = [first_resp, second_resp]

        with mock.patch.object(sys, "argv", ["prog", self.tool, "--input", json.dumps(self.params)]):
            with mock.patch("builtins.print") as mock_print:
                wrapper.main()
                mock_print.assert_called_once_with(json.dumps({"riskScore": 7}, indent=2))

    @mock.patch("raen_agent_kit.buyers.gateway_tool_wrapper.requests.post")
    def test_settlement_missing_error(self, mock_post):
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"error": "settlement_not_found", "txHash": "0xabc123"}
        mock_post.return_value = mock_resp

        with mock.patch.object(sys, "argv", ["prog", self.tool, "--input", json.dumps(self.params)]):
            with self.assertRaises(SystemExit) as cm:
                wrapper.main()
            self.assertIn("Settlement not found", str(cm.exception))
            self.assertIn("0xabc123", str(cm.exception))

    @mock.patch("raen_agent_kit.buyers.gateway_tool_wrapper.requests.post")
    def test_non_200_tool_error(self, mock_post):
        mock_resp = mock.Mock()
        mock_resp.status_code = 500
        mock_resp.text = "Internal Server Error"
        mock_post.return_value = mock_resp

        with mock.patch.object(sys, "argv", ["prog", self.tool, "--input", json.dumps(self.params)]):
            with self.assertRaises(SystemExit) as cm:
                wrapper.main()
            self.assertIn("Tool error: HTTP 500", str(cm.exception))

    @mock.patch("raen_agent_kit.buyers.gateway_tool_wrapper.requests.post")
    def test_json_flag_outputs_raw(self, mock_post):
        mock_resp = mock.Mock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"result": {"riskScore": 99}, "meta": "info"}
        mock_post.return_value = mock_resp

        with mock.patch.object(sys, "argv", ["prog", self.tool, "--input", json.dumps(self.params), "--json"]):
            with mock.patch("builtins.print") as mock_print:
                wrapper.main()
                mock_print.assert_called_once_with(json.dumps({"result": {"riskScore": 99}, "meta": "info"}, indent=2))

if __name__ == "__main__":
    unittest.main()
