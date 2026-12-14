import base64
import json
import re
import urllib.error
import urllib.request

GATEWAY_URL = "https://raen-mcp-gateway.fly.dev/mcp"
EXPECTED_ASSET = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
EXPECTED_PAYTO = "0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72F"
EXPECTED_NETWORK = "eip155:8453"


def post_json(url, payload):
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "User-Agent": "raen-402-audit/1.0",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, dict(resp.headers), json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), json.loads(err.read().decode("utf-8"))


def fetch_tools_from_list():
    status, _, body = post_json(
        GATEWAY_URL,
        {"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
    )
    if status != 200:
        raise RuntimeError(f"tools/list failed with HTTP {status}")
    tools = body.get("result", {}).get("tools", [])
    parsed = []
    for t in tools:
        name = t.get("name", "")
        desc = t.get("description", "")
        m = re.search(r"\$([0-9]+(?:\.[0-9]+)?)\s*USDC", desc, re.I)
        usd = float(m.group(1)) if m else None
        expected_base_units = str(int(round(usd * 1_000_000))) if usd is not None else None
        parsed.append({"name": name, "list_usd": f"${m.group(1)}" if m else "N/A", "expected_amount": expected_base_units})
    return parsed


def decode_payment_required_header(headers):
    raw_header = None
    for k, v in headers.items():
        if k.lower() == "payment-required":
            raw_header = v
            break
    if not raw_header:
        return None
    try:
        padded = raw_header + "=" * (-len(raw_header) % 4)
        return json.loads(base64.b64decode(padded).decode("utf-8"))
    except Exception:
        return raw_header


def audit():
    tools = fetch_tools_from_list()
    print(f"{'Tool':<28} | {'tools/list':<10} | {'402 amount':<10} | {'402 desc':<10} | {'asset/payTo/net':<16} | {'Status'}")
    print("-" * 105)
    sample_raw_body = None
    sample_decoded_header = None

    for t in tools:
        name = t["name"]
        status_code, resp_headers, data = post_json(
            GATEWAY_URL,
            {
                "jsonrpc": "2.0",
                "method": "tools/call",
                "params": {"name": name, "arguments": {}},
                "id": 1,
            },
        )
        if status_code != 402:
            print(f"{name:<28} | {t['list_usd']:<10} | {'-':<10} | {'-':<10} | {'-':<16} | HTTP {status_code}")
            continue

        accepts0 = (data.get("accepts") or [{}])[0]
        amount = str(accepts0.get("amount", ""))
        asset = str(accepts0.get("asset") or "")
        pay_to = str(accepts0.get("payTo") or "")
        network = str(accepts0.get("network") or "")

        res_desc = (data.get("resource") or {}).get("description", "")
        m_desc = re.search(r"\$([0-9]+(?:\.[0-9]+)?)", res_desc)
        desc_usd = f"${m_desc.group(1)}" if m_desc else "N/A"

        canonical_ok = (
            asset.lower() == EXPECTED_ASSET.lower()
            and pay_to.lower() == EXPECTED_PAYTO.lower()
            and network == EXPECTED_NETWORK
        )
        canon_label = "canonical" if canonical_ok else f"MISMATCH({asset},{pay_to},{network})"
        amount_ok = (amount == t["expected_amount"])
        desc_ok = (desc_usd == t["list_usd"])

        status = "PASS" if (amount_ok and canonical_ok and desc_ok) else (
            "DESC_MISMATCH" if (amount_ok and canonical_ok and not desc_ok) else "FAIL"
        )
        print(f"{name:<28} | {t['list_usd']:<10} | {amount:<10} | {desc_usd:<10} | {canon_label:<16} | {status}")

        if sample_raw_body is None:
            sample_raw_body = data
            sample_decoded_header = decode_payment_required_header(resp_headers)

    print("\n--- Sample Raw 402 Body (raen_law_lookup) ---")
    print(json.dumps(sample_raw_body, indent=2))
    print("\n--- Sample Decoded payment-required Header ---")
    print(json.dumps(sample_decoded_header, indent=2))


if __name__ == "__main__":
    audit()
