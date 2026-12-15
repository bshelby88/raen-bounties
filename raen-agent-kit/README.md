# RAEN Agent Kit – Gateway Tool Wrapper

This repository contains a minimal, production‑ready command‑line wrapper that talks to the RAEN MCP gateway.  It demonstrates how to:

* Call a paid gateway tool (contract analysis, NFT intel, or law lookup).
* Handle the 402 Payment‑Required flow by signing a payment‑signature and retrying.
* Parse the MCP JSON‑RPC response and present a human‑readable summary.
* Gracefully report common failure modes.

The wrapper is intentionally lightweight – no external dependencies beyond the standard library – so it can be dropped into any Python project or used as a copy‑paste example.

---

## Installation

```bash
# Clone the repo
git clone https://github.com/bshelby88/raen-agent-kit.git
cd raen-agent-kit

# (Optional) Create a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# Install the wrapper (no external deps)
pip install -e .
```

The package is tiny; it only requires Python 3.9+.

---

## Environment Variables

| Variable | Purpose | Example |
|----------|---------|---------|
| `RPC_URL` | JSON‑RPC endpoint for the Base network (e.g. `https://base.llamarpc.com`). | `RPC_URL=https://base.llamarpc.com` |
| `PRIVATE_KEY` | ECDSA private key of the wallet that will pay for the tool. | `PRIVATE_KEY=0xabc123…` |
| `PAY_TO` | Optional override of the default pay‑to address (`0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72F`). | `PAY_TO=0x1234…` |
| `PAYMENT_GAS_LIMIT` | Gas limit for the payment transaction (default `21000`). | `PAYMENT_GAS_LIMIT=25000` |

> **Security note** – Never commit your private key to source control.  Use a secrets manager or environment variable injection in CI/CD.

---

## Usage

```bash
# Basic usage – contract analysis
raen-gateway-tool-wrapper.py raen_contract_analysis "pragma solidity ^0.8.0; contract Test { function foo() public {} }"

# NFT collection intel
raen-gateway-tool-wrapper.py raen_nft_collection_intel "cool-cats"

# Law lookup
raen-gateway-tool-wrapper.py raen_law_lookup "breach of contract"

# Pretty‑print raw JSON
raen-gateway-tool-wrapper.py raen_contract_analysis "..." --json
```

### Command‑line options

| Flag | Description |
|------|-------------|
| `--json` | Output the raw MCP JSON response instead of the human‑readable summary. |
| `--tool` | Explicitly specify the tool name (alternative to positional argument). |
| `--help` | Show help.

---

## Example Output

```bash
$ raen-gateway-tool-wrapper.py raen_contract_analysis "pragma solidity ^0.8.0; contract Test { function foo() public {} }"

Tool: raen_contract_analysis
Input: pragma solidity ^0.8.0; contract Test { function foo() public {} }

Risk Score: 12.4
Flagged Clauses:
  • Unrestricted ownership transfer
  • No explicit access control

Raw JSON (use --json for full payload)
```

The wrapper will automatically retry with a signed payment transaction if it receives a 402 response.  If the settlement lands but no tool result is returned, it will print a link to the settlement‑collector storefront with the transaction hash.

---

## Testing

The project ships with a small test suite that verifies the payment flow and error handling.  Run them with:

```bash
python -m unittest discover -s tests
```

---

## Contributing

Feel free to fork, improve, or add support for additional RAEN tools.  Pull requests are welcome!

---

## License

MIT © 2026 RoyalRuby.io
