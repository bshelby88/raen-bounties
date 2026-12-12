import requests
import json

GATEWAY_URL = "https://raen-mcp-gateway.fly.dev/mcp"
TOOLS = {
    "raen_law_lookup": 5000,
    "raen_ticker_analysis": 1000,
    "raen_dispute_letter": 10000,
    "raen_image_generate": 10000,
    "raen_contract_analysis": 5000,
    "raen_nft_collection_intel": 5000
}

EXPECTED_ASSET = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"
EXPECTED_PAYTO = "0x9b8a27e03CEbA490953cDa8AB1291c0E13bAf72F"
EXPECTED_NETWORK = "eip155:8453"

def audit():
    print(f"{'Tool':<30} | {'Status':<10} | {'Amount Match'}")
    print("-" * 60)
    
    for tool, price in TOOLS.items():
        payload = {
            "jsonrpc": "2.0",
            "method": "tools/call",
            "params": {"name": tool, "arguments": {}},
            "id": 1
        }
        
        response = requests.post(GATEWAY_URL, json=payload)
        
        # 402 Payment Required is expected for unpaid tools
        if response.status_code == 402:
            headers = response.headers
            data = response.json()
            
            # Extract from payment-required header or body
            amount = data.get("accepts", [{}])[0].get("amount")
            asset = data.get("asset")
            pay_to = data.get("payTo")
            network = data.get("network")
            
            match = (amount == price and asset == EXPECTED_ASSET and 
                     pay_to == EXPECTED_PAYTO and network == EXPECTED_NETWORK)
            
            print(f"{tool:<30} | {'PASS' if match else 'FAIL':<10} | {amount == price}")
        else:
            print(f"{tool:<30} | {'ERROR':<10} | N/A")

if __name__ == "__main__":
    audit()
