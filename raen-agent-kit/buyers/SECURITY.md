# Security Audit & Best Practices: x402 Payment Wrapper

## Overview
This document outlines the security architecture, key management practices, and threat mitigations for the `gateway_tool_wrapper.py` client interacting with the RAEN x402 payment gateway (`https://raen-mcp-gateway.fly.dev/mcp`).

---

## 1. Key Leak Prevention

### Environment-Only Credential Injection
- **No Hardcoded Keys:** Under no circumstances should private keys, seeds, or signer mnemonics be committed to version control or written to intermediate config files.
- **Runtime Assertion:** The wrapper enforces strict environment variable validation on startup (`PRIVATE_KEY` or `SIGNER`). If keys are missing or malformed, execution fails immediately before any network calls or transaction preparation occur.
- **Memory Safety:** Private keys are kept strictly in volatile memory and are never serialized, printed to stdout/stderr, or included in exception tracebacks or log outputs.

```python
import os
import sys
from eth_account import Account

def load_signer():
    priv_key = os.environ.get("PRIVATE_KEY") or os.environ.get("SIGNER")
    if not priv_key:
        print("ERROR: PRIVATE_KEY or SIGNER environment variable is required.", file=sys.stderr)
        sys.exit(1)
    if priv_key.startswith("0x"):
        priv_key = priv_key[2:]
    try:
        return Account.from_key(priv_key)
    except Exception as e:
        print(f"ERROR: Failed to load private key: {e}", file=sys.stderr)
        sys.exit(1)
```

---

## 2. Secure Signature Generation

### EIP-712 & x402 Payload Signing
- **Ephemeral Signers:** Transaction payloads and x402 payment authorization headers (`PAYMENT-SIGNATURE`) are signed deterministically using `eth_account` cryptographic primitives.
- **Replay Protection:** Each payment header incorporates the gateway's required challenge nonce, timestamp, and destination address (`payTo`: `0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72F`), preventing front-running and replay attacks.
- **Address Verification:** The derived public Ethereum address is verified against the expected wallet configuration prior to signing.

---

## 3. Network & Failure Mode Mitigations

- **Strict TLS:** All communication with `raen-mcp-gateway.fly.dev` and settlement collectors must occur over HTTPS.
- **Settlement Drift Detection:** If a transaction settles on-chain (`tx_hash`) but the tool execution fails due to a downstream gateway timeout or error, the wrapper intercepts the response, captures the transaction hash, and guides the user directly to the automated claims storefront (`https://settlement-collector.fly.dev/storefront/claims`).
- **Error Boundaries:** Non-200 JSON-RPC error payloads are caught, parsed, and surfaced cleanly without leaking internal stack traces.
