
import csv
import json
import urllib.request
from datetime import datetime, timezone

API = "https://api.dexscreener.com"

def fetch(url):
    req = urllib.request.Request(
        url, headers={"User-Agent": "AI-Trading-Desk"}
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())

def main():
    print("Starting Solana scanner...")

    profiles = fetch(API + "/token-profiles/latest/v1")

    addresses = list(dict.fromkeys(
        p["tokenAddress"] for p in profiles
        if p.get("chainId") == "solana"
        and p.get("tokenAddress")
    ))

    print("Profiles found:", len(addresses))

    results = []

    for i in range(0, len(addresses), 30):
        batch = addresses[i:i + 30]

        try:
            pairs = fetch(
                API + "/tokens/v1/solana/" + ",".join(batch)
            )
        except Exception as e:
            print("Batch error:", e)
            continue

        for address in batch:
            matching = [
                p for p in pairs
                if p.get("baseToken", {}).get("address", "").lower()
                == address.lower()
            ]

            if not matching:
                continue

            pair = max(
                matching,
                key=lambda p: (p.get("liquidity") or {}).get("usd") or 0
            )

            liquidity = (pair.get("liquidity") or {}).get("usd")
            volume = (pair.get("volume") or {}).get("h1")
            tx = (pair.get("txns") or {}).get("h1") or {}
            buys = tx.get("buys")
            sells = tx.get("sells")
            change = (pair.get("priceChange") or {}).get("m5")

            values = [liquidity, volume, buys, sells, change]

            if any(v is None for v in values):
                decision, reason = "REJECT", "Missing data"
            elif liquidity < 40000:
                decision, reason = "REJECT", "Liquidity below $40k"
            elif volume <= 50000:
                decision, reason = "REJECT", "1H volume too low"
            elif change >= 10:
                decision, reason = "REJECT", "5M change too high"
            elif buys == 0 or sells >= 2 * buys:
                decision, reason = "REJECT", "Buy/sell rule failed"
            else:
                decision = "REVIEW"
                reason = "Market filters passed; manual review needed"

            results.append([
                datetime.now(timezone.utc).isoformat(),
                address,
                pair.get("pairAddress", ""),
                liquidity,
                volume,
                buys,
                sells,
                change,
                decision,
                reason,
                pair.get("url", "")
            ])

    with open("scan_results.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([
            "UTC Time", "Token", "Pair ID", "Liquidity",
            "1H Volume", "1H Buys", "1H Sells", "5M Change",
            "Decision", "Reason", "Pair URL"
        ])
        writer.writerows(results)

    print("Scan complete:", len(results), "pairs checked")

if __name__ == "__main__":
    main()
