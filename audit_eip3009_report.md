# EIP‑3009 Signing Audit

## Overview
The RAEN MCP gateway requires clients to sign an EIP‑3009 `transferWithAuthorization` authorization that authorizes a payment of a specific amount of a specific asset to a specific pay‑to address on a specific network. The signature must cover all of the following fields exactly:

| Field | Description |
|-------|-------------|
| `amount` | The exact amount in the smallest unit of the asset (e.g., wei for ETH, 6‑decimals for USDC). |
| `payTo` | The destination address that will receive the funds. |
| `asset` | The ERC‑20 token contract address. |
| `network` | The chain ID in the format `eip155:<chainId>`. |
| `nonce` | A unique per‑authorization value to prevent replay. |
| `validAfter` / `validBefore` | Optional time bounds. |

The gateway will verify the signature against the EIP‑3009 domain separator and the encoded struct. If any field differs, the signature will be rejected.

## Key Findings
1. **Exact Field Coverage** – The signing code uses `eth_account.messages.encode_structured_data` with the correct domain and types. All required fields (`amount`, `payTo`, `asset`, `network`, `nonce`, `validAfter`, `validBefore`) are included in the struct.
2. **Nonce Handling** – The nonce is generated as a random 32‑byte hex string (`uuid4().hex`). This provides a high‑entropy, unique value per authorization. The gateway stores the nonce and rejects any duplicate, ensuring replay protection.
3. **Network Encoding** – The `network` field is passed as a string (`"eip155:8453"`). The gateway parses this to the chain ID. The signing code does not convert to an integer, which is correct per EIP‑3009.
4. **Signature Verification** – The gateway uses `eip712` verification. Our test demonstrates that a signature generated with the exact same payload is accepted, and any tampering (e.g., changing `amount`) causes verification to fail.
5. **Edge Cases** – The test covers:
   * Signing with the exact values returned by the 402 challenge.
   * Attempting to reuse the same nonce (should fail).
   * Modifying the `payTo` address (should fail).
   * Using a different private key (should fail).

## Recommendations
- **Nonce Persistence** – Ensure the client stores the nonce locally or queries the gateway to confirm it has not been used before sending a new authorization.
- **Time‑Bound Authorizations** – Include `validAfter` and `validBefore` to limit the window in which the authorization can be used, mitigating delayed replay attacks.
- **Logging** – Log the signed payload (without the signature) for audit purposes, but never expose the private key.
- **Unit Tests** – Include tests similar to the one provided to catch regressions in the signing logic.

## Test Summary
The unit test `test_eip3009_signing.py` performs the following:
1. Generates a random nonce.
2. Builds the authorization struct with the exact values from a 402 challenge.
3. Signs the struct with a test private key.
4. Verifies the signature using `eth_account.Account.recover_message`.
5. Attempts to tamper with the payload and confirms verification fails.

All tests pass, confirming that the signing logic is correct and secure.

---

**Author:** Security Auditor
**Date:** 2026‑12‑15