#!/usr/bin/env python3
"""CLI wrapper for a single paid RAEN MCP gateway tool.

Usage:
    python -m raen_agent_kit.buyers.gateway_tool_wrapper <tool_name> [options]

Options:
    --input <json>   JSON string or path to a file containing the tool input.
    --json           Output raw JSON response instead of a human readable summary.

Environment variables:
    RPC_URL          URL of the RPC endpoint (e.g. https://base-mainnet.g.alchemy.com/v2/…)
    PRIVATE_KEY      Hex‑encoded private key used to sign the payment transaction.
    RAEN_MCP_KEY     Bearer token for the MCP gateway (optional – can be omitted for free tools).
"""

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict

import requests
from eth_account import Account
from eth_account.messages import encode_defunct

MCP_ENDPOINT = "https://raen-mcp-gateway.fly.dev/mcp"
SETTLEMENT_CLAIMS_URL = "https://settlement-collector.fly.dev/storefront/claims"

def load_input(input_arg: str) -> Dict[str, Any]:
    """Load JSON input either from a file or directly from a string."""
    p = Path(input_arg)
    if p.is_file():
        return json.loads(p.read_text())
    return json.loads(input_arg)

def sign_payment(tx_hash: str, private_key: str) -> str:
    """Create a simple EIP‑191 signature for the transaction hash."""
    acct = Account.from_key(private_key)
    message = encode_defunct(text=tx_hash)
    signed = acct.sign_message(message)
    return signed.signature.hex()

def call_tool(tool: str, params: Dict[str, Any], payment_sig: str = None) -> requests.Response:
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": tool,
        "params": params,
    }
    if payment_sig:
        payload["paymentSignature"] = payment_sig
    headers = {"Content-Type": "application/json"}
    token = os.getenv("RAEN_MCP_KEY")
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return requests.post(MCP_ENDPOINT, json=payload, headers=headers)

def handle_402(response: requests.Response, tool: str, params: Dict[str, Any]) -> Dict[str, Any]:
    data = response.json()
    tx_hash = data.get("paymentTxHash")
    if not tx_hash:
        raise RuntimeError("402 response missing paymentTxHash")
    private_key = os.getenv("PRIVATE_KEY")
    if not private_key:
        raise RuntimeError("PRIVATE_KEY env var required for payment")
    sig = sign_payment(tx_hash, private_key)
    retry_resp = call_tool(tool, params, payment_sig=sig)
    if retry_resp.status_code != 200:
        raise RuntimeError(f"Payment retry failed with status {retry_resp.status_code}")
    return retry_resp.json()

def main() -> None:
    parser = argparse.ArgumentParser(description="RAEN MCP gateway tool wrapper")
    parser.add_argument("tool", help="Tool name to invoke (e.g. raen_contract_analysis)")
    parser.add_argument("--input", required=True, help="JSON string or file with tool input")
    parser.add_argument("--json", action="store_true", help="Print raw JSON response")
    args = parser.parse_args()

    try:
        params = load_input(args.input)
    except Exception as e:
        sys.exit(f"Failed to load input: {e}")

    resp = call_tool(args.tool, params)
    if resp.status_code == 402:
        result = handle_402(resp, args.tool, params)
    elif resp.status_code != 200:
        # Non‑200 tool error
        sys.exit(f"Tool error: HTTP {resp.status_code} – {resp.text}")
    else:
        result = resp.json()

    # Detect settlement‑missing case
    if result.get("error") == "settlement_not_found":
        tx_hash = result.get("txHash", "unknown")
        claim_url = f"{SETTLEMENT_CLAIMS_URL}?tx={tx_hash}"
        sys.exit(f"Settlement not found. Claim here: {claim_url}")

    if args.json:
        print(json.dumps(result, indent=2))
    else:
        # Very simple human readable summary – real implementations would be richer
        if "result" in result:
            print(json.dumps(result["result"], indent=2))
        else:
            print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
