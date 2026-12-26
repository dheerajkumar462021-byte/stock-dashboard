"""
Reads your Groww holdings (read-only) and saves them as holdings.enc.json.

The file is encrypted with your passphrase (AES-GCM, key from PBKDF2), so anyone
visiting the public website sees only scrambled data. The dashboard decrypts it
in your browser after you type the passphrase.

Runs on GitHub Actions. Skips quietly if the secrets are not set.
Secrets needed: HOLDINGS_PASSPHRASE and either GROWW_ACCESS_TOKEN (daily token) or GROWW_API_KEY + GROWW_API_SECRET (TOTP)
"""
import base64
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pyotp
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from growwapi import GrowwAPI

OUT_FILE = "holdings.enc.json"
ITERATIONS = 600_000


def b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def get_access_token() -> str:
    # Preferred: a daily access token from the Groww API keys page (GROWW_ACCESS_TOKEN).
    token = os.environ.get("GROWW_ACCESS_TOKEN", "").strip()
    if token:
        return token
    # Fallback: TOTP login with API key and TOTP secret.
    api_key = os.environ["GROWW_API_KEY"]
    api_secret = os.environ["GROWW_API_SECRET"]
    totp = pyotp.TOTP(api_secret).now()
    return GrowwAPI.get_access_token(api_key, totp)


def fetch_holdings(token: str) -> list:
    resp = GrowwAPI(token).get_holdings_for_user(timeout=10)
    payload = resp.get("payload", resp) if isinstance(resp, dict) else {}
    rows = payload.get("holdings", []) if isinstance(payload, dict) else []
    holdings = []
    for h in rows:
        symbol = h.get("trading_symbol")
        qty = float(h.get("quantity") or 0)
        avg = float(h.get("average_price") or 0)
        if symbol and qty > 0 and avg > 0:
            holdings.append({"symbol": f"{symbol}.NS", "quantity": qty, "average_price": avg})
    return holdings


def encrypt(obj: dict, passphrase: str) -> dict:
    salt = os.urandom(16)
    iv = os.urandom(12)
    key = PBKDF2HMAC(
        algorithm=hashes.SHA256(), length=32, salt=salt, iterations=ITERATIONS
    ).derive(passphrase.encode("utf-8"))
    ciphertext = AESGCM(key).encrypt(iv, json.dumps(obj).encode("utf-8"), None)
    return {
        "v": 1,
        "iter": ITERATIONS,
        "salt": b64(salt),
        "iv": b64(iv),
        "data": b64(ciphertext),
    }


def main():
    has_token = bool(os.environ.get("GROWW_ACCESS_TOKEN", "").strip())
    has_totp = all(os.environ.get(k) for k in ("GROWW_API_KEY", "GROWW_API_SECRET"))
    if not os.environ.get("HOLDINGS_PASSPHRASE") or not (has_token or has_totp):
        print("Groww secrets not set. Skipping holdings sync.")
        return

    try:
        holdings = fetch_holdings(get_access_token())
    except Exception as exc:
        print(f"Groww holdings fetch failed: {exc}")
        sys.exit(1)

    ist = timezone(timedelta(hours=5, minutes=30))
    payload = {
        "updated": datetime.now(ist).strftime("%d %b %Y, %H:%M IST"),
        "holdings": holdings,
    }
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        json.dump(encrypt(payload, os.environ["HOLDINGS_PASSPHRASE"]), f, indent=2)
    print(f"Saved {OUT_FILE} with {len(holdings)} holdings (encrypted).")


if __name__ == "__main__":
    main()
