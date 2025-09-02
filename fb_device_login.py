#!/usr/bin/env python3
"""
fb_device_login.py
Termux-friendly script to obtain YOUR Facebook user access token using the Device Login flow.
You must supply your Facebook App ID and App Secret (from developers.facebook.com).
"""

import time
import requests
import webbrowser
import sys

# --- CONFIGURE ---
API_VERSION = "v17.0"   # Facebook Graph API version - change if needed
APP_ID = ""             # <-- paste your App ID here
APP_SECRET = ""         # <-- paste your App Secret here
SCOPES = "public_profile,email"  # change/add scopes you need (beware of review requirements)
# -----------------

if not APP_ID or not APP_SECRET:
    print("ERROR: APP_ID and APP_SECRET must be set in the script (from developers.facebook.com).")
    sys.exit(1)

ACCESS_TOKEN_FOR_APP = f"{APP_ID}|{APP_SECRET}"
BASE = f"https://graph.facebook.com/{API_VERSION}"

def start_device_login():
    url = f"{BASE}/device/login"
    params = {
        "access_token": ACCESS_TOKEN_FOR_APP,
        "scope": SCOPES
    }
    r = requests.post(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()

def poll_for_token(device_code, interval, expires_in):
    url = f"{BASE}/device/login_status"
    params = {
        "access_token": ACCESS_TOKEN_FOR_APP,
        "code": device_code
    }
    start = time.time()
    while True:
        r = requests.post(url, params=params, timeout=10)
        data = r.json()
        if r.status_code == 200 and "access_token" in data:
            return data  # contains access_token, expires_in, etc.
        # If not ready, API returns error code in JSON
        err = data.get("error", {})
        err_code = err.get("code")
        err_msg = err.get("message")
        # Common behaviors: authorization_pending (user hasn't completed), slow_down, code_expired
        if err_code in (1349172,):  # unknown device code / expired - treat as terminal
            raise Exception(f"Device code error: {err_msg}")
        if err_msg and "authorization_pending" in err_msg:
            pass  # just wait
        elif err_msg and "authorization_pending" not in err_msg and "slow_down" in err_msg:
            interval += 5
        elif err_msg and "code_expired" in err_msg:
            raise Exception("Device code expired. Please restart process.")
        # else: keep waiting
        elapsed = time.time() - start
        if elapsed > expires_in:
            raise Exception("Timed out waiting for user to authorize (code expired).")
        time.sleep(interval)

def exchange_short_for_long(short_token):
    # Exchange short-lived token for long-lived token (if supported)
    url = f"https://graph.facebook.com/{API_VERSION}/oauth/access_token"
    params = {
        "grant_type": "fb_exchange_token",
        "client_id": APP_ID,
        "client_secret": APP_SECRET,
        "fb_exchange_token": short_token
    }
    r = requests.get(url, params=params, timeout=10)
    r.raise_for_status()
    return r.json()

def main():
    print("Starting Facebook Device Login flow...\n")
    resp = start_device_login()
    user_code = resp.get("user_code")
    verification_uri = resp.get("verification_uri") or resp.get("verification_uri_https")
    device_code = resp.get("code")
    interval = int(resp.get("interval", 5))
    expires_in = int(resp.get("expires_in", 600))

    print("1) Open the following URL in your browser (or let the script open it):")
    print(f"   {verification_uri}")
    print(f"2) Enter this code when prompted: {user_code}")
    try:
        # Try to open default browser (may or may not work in Termux)
        webbrowser.open(verification_uri)
    except:
        pass

    print("\nWaiting for you to authorize in the browser... (press Ctrl+C to cancel)\n")
    try:
        token_response = poll_for_token(device_code, interval, expires_in)
    except Exception as e:
        print("Error while polling for token:", e)
        return

    access_token = token_response.get("access_token")
    expires = token_response.get("expires_in")
    print("SUCCESS! Got access token (short-lived):\n")
    print(access_token)
    print(f"\nToken expires in (seconds): {expires}")

    # Optional: exchange for long-lived token
    choice = input("\nDo you want to try exchanging this for a long-lived token? (y/N): ").strip().lower()
    if choice == "y":
        try:
            long_resp = exchange_short_for_long(access_token)
            print("\nLong-lived token response:")
            print(long_resp)
            if "access_token" in long_resp:
                print("\nLong-lived access token:")
                print(long_resp["access_token"])
                print(f"\nExpires in: {long_resp.get('expires_in')}")
        except Exception as e:
            print("Failed to exchange token:", e)

    print("\nIMPORTANT: Store this token securely. Revoke from app dashboard if leaked.")
    print("Done.")

if __name__ == "__main__":
    main()