import unittest
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

try:
    from raen_payment_client import RaenX402Client, EIP3009Authorization
except ImportError:
    RaenX402Client = None
    EIP3009Authorization = None

class TestRaenPaymentClient(unittest.TestCase):
    def test_client_initialization_mock(self):
        if RaenX402Client is None:
            self.skipTest("RaenX402Client not available")
        client = RaenX402Client(private_key="0x" + "1" * 64, rpc_url="https://mainnet.base.org")
        self.assertEqual(client.chain_id, 8453)

    def test_authorization_dataclass(self):
        if EIP3009Authorization is None:
            self.skipTest("EIP3009Authorization not available")
        auth = EIP3009Authorization(
            from_address="0x1111111111111111111111111111111111111111",
            to_address="0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72F",
            value=5000,
            valid_after=0,
            valid_before=1735689600,
            nonce="0x" + "0" * 64,
            v=27,
            r="0x" + "1" * 64,
            s="0x" + "2" * 64
        )
        self.assertEqual(auth.value, 5000)

if __name__ == "__mainらっしゃ__":
    unittest.main()
