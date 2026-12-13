#!/usr/bin/env python3
"""
CLI wrapper for a single paid RAEN MCP gateway tool.

Supported tools:
- raen_contract_analysis
- raen_nft_collection_intl   (OpenSea collection intel)
- raen_law_lookup

The wrapper:
1. Reads the tool name and a JSON payload from the command line.
2. Calls the tool via RAENGatewayClient, automatically handling the 402
   payment‑required flow (initial request → payment signature → retry).
3. Prints a human‑readable summary.  Use ``--json`` to dump the raw MCP
   response.
4. Handles two failure modes:
   * Payment succeeded but the tool returned no result – prints a link to the
     settlement‑collector storefront with the transaction hash.
   * Non‑200 HTTP error – prints the error body.

Environment variables
---------------------
- ``RPC_URL`` – URL of the MCP gateway (default:
  ``https://raen-mcp-gateway.fly.dev/mcp``)
- ``PRIVATE_KEY`` – Hex‑encoded ECDSA private key used to sign the payment
  request.  The key must control an address with sufficient USDC on Base.
"""

import argparse
import json
import os
import sys
from typing import Any, Dict

# Import the minimal client that knows how to talk to the MCP gateway.
# The client lives in the integrations/crewai‑raen‑tools package.
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "integrations", "crewai-raen-tools"))
try:
    from raen_crewai_tools import RAENGatewayClient
except Exception as e:
    sys.stderr.write(f"Failed to import RAENGatewayClient: {e}\\n")
    sys.exit(1)


def load_payload(path_or_json: str) -> Dict[str, Any]:
    """Load a JSON payload either from a file or directly from a string."""
    if os.path.isfile(path_or_json):
        with open(path_or_json, "r", encoding="utf-8") as f:
            return json.load(f)
    try:
        return json.loads(path_or_json)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Argument is not a valid file path nor JSON: {exc}") from exc


def print_summary(tool: str, result: Dict[str, Any]) -> None:
    """Print a concise, human‑readable summary for the supported tools."""
    if tool == "raen_contract_analysis":
        risk = result.get("risk_score")
        flagged = result.get("flagged_clauses", [])
        print(f"📝 Contract analysis")
        print(f"Risk score: {risk}")
        if flagged:
            print("Flagged clauses:")
            for clause in flagged:
                print(f"  - {clause}")
        else:
            print("No flagged clauses.")
    elif tool == "raen_nft_collection_intl":
        floor = result.get("floor_price")
        volume = result.get("total_volume")
        owners = result.get("owner_count")
        print(f"🖼️ NFT collection intel")
        print(f"Floor price: {floor}")
        print(f"Total volume: {volume}")
        print(f"Owner count: {owners}")
    elif tool == "raen_law_lookup":
        citations = result.get("citations", [])
        summaries = result.get("summaries", [])
        print(f"⚖️ Law lookup")
        if citations:
            print("Citations:")
            for c in citations:
                print(f"  - {c}")
        if summaries:
            print("Summaries:")
            for s in summaries:
                print(f"  - {s}")
    else:
        # Fallback – just pretty‑print the JSON.
        print(json.dumps(result, indent=2))


def main() -> int:
    parser = argparse.ArgumentParser(
        description="End‑to‑end wrapper for a single paid RAEN MCP gateway tool."
    )
    parser.add_argument(
        "tool",
        choices=["raen_contract_analysis", "raen_nft_collection_intl", "raen_law_lookup"],
        help="Name of the MCP tool to invoke.",
    )
    parser.add_argument(
        "payload",
        help="JSON payload for the tool – either a file path or a raw JSON string.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Print the raw MCP JSON response instead of a summary.",
    )
    args = parser.parse_args()

    # Load environment configuration.
    rpc_url = os.getenv("RPC_URL", "https://raen-mcp-gateway.fly.dev/mcp")
    private_key = os.getenv("PRIVATE_KEY")
    if not private_key:
        sys.stderr.write("Error: PRIVATE_KEY environment variable is required.\\n")
        return 1

    try:
        payload = load_payload(args.payload)
    except Exception as exc:
        sys.stderr.write(f"Failed to load payload: {exc}\\n")
        return 1

    client = RAENGatewayClient(gateway_url=rpc_url, private_key=private_key)

    try:
        # ``call_tool`` performs the 402 → payment → retry flow internally.
        response = client.call_tool(args.tool, payload)
    except Exception as exc:
        sys.stderr.write(f"Tool call failed: {exc}\\n")
        return 1

    # The MCP client returns a dict that follows JSON‑RPC 2.0:
    #   { "jsonrpc": "2.0", "result": {...}, "id": ... }
    # or an error object.
    if "error" in response:
        err = response["error"]
        sys.stderr.write(f"Tool returned error (code {err.get('code')}): {err.get('message')}\\n")
        return 1

    result = response.get("result")
    if result is None:
        # Payment succeeded but the tool produced no result.
        tx_hash = response.get("tx_hash", "<unknown>")
        sys.stderr.write(
            f"Payment succeeded but no tool result was returned.\\n"
            f"Check the settlement collector for details: "
            f"https://settlement-collector.fly.dev/storefront/claims/{tx_hash}\\n"
        )
        return 1

    if args.json:
        print(json.dumps(response, indent=2))
    else:
        print_summary(args.tool, result)

    return 0


if __name__ == "__main__":
    sys.exit(main())
