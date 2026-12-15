"""Minimal RAEN x402 payment client used by the test suite.

The real implementation lives in the bounty repository; this stub provides the
behaviour required for the unit tests without external dependencies.
"""
import base64
import json
import urllib.request
from typing import Any, Tuple

# Placeholder for the real EIP‑3009 signing routine. In production this would
# create a typed data signature according to EIP‑712/EIP‑3009.
def sign_eip3009_authorization(private_key: str, challenge: dict) -> str:
    """Return a deterministic fake signature for testing.

    The function is patched in the test suite, so the body is never executed
    during normal test runs. It exists to keep the module importable.
    """
    raise NotImplementedError("sign_eip3009_authorization must be mocked in tests")

def _build_x402_payload(challenge: dict, signature: str) -> str:
    payload = {
        "scheme": challenge.get("scheme", "exact"),
        "network": challenge.get("network", "eip155:8453"),
        "amount": challenge.get("amount"),
        "asset": challenge.get("asset"),
        "payTo": challenge.get("payTo"),
        "signature": signature,
    }
    json_bytes = json.dumps(payload).encode()
    return base64.b64encode(json_bytes).decode()

def call_tool_with_payment(tool: str, params: dict, private_key: str) -> Tuple[dict, str]:
    """Call a RAEN tool handling the x402 402‑challenge flow.

    Returns a tuple ``(tool_result, payment_receipt)`` where ``payment_receipt``
    is the value of the ``payment-response`` header returned by the gateway.
    """
    url = "https://raen-mcp-gateway.fly.dev/mcp"
    request_body = json.dumps({
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"tool": tool, "args": params},
    }).encode()

    # First attempt – expect a 402 challenge
    req = urllib.request.Request(url, data=request_body, method="POST")
    req.add_header("Content-Type", "application/json")
    try:
        resp = urllib.request.urlopen(req)
    except urllib.error.HTTPError as e:
        resp = e
    if resp.getcode() != 402:
        raise RuntimeError(f"unexpected status {resp.getcode()}: {resp.read().decode()}")

    challenge = json.loads(resp.read())
    signature = sign_eip3009_authorization(private_key, challenge)
    x402_payload = _build_x402_payload(challenge, signature)

    # Retry with PAYMENT-SIGNATURE header
    retry_req = urllib.request.Request(url, data=request_body, method="POST")
    retry_req.add_header("Content-Type", "application/json")
    retry_req.add_header("PAYMENT-SIGNATURE", x402_payload)
    retry_resp = urllib.request.urlopen(retry_req)
    if retry_resp.getcode() != 200:
        raise RuntimeError(f"payment failed with status {retry_resp.getcode()}")
    result = json.loads(retry_resp.read())
    receipt = retry_resp.headers.get("payment-response") or ""
    return result, receipt
