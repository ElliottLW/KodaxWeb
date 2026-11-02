"""Print an account token for the live Kodak cloud, to use with the setup command.

Run this yourself: the password is asked with a hidden prompt and goes only to
the login request. The token is shown on screen once and not saved.

    py tools/get_cloud_token.py --client-id ID --client-secret SECRET

The app's client id and secret are not stored in this repository; they are
published in the README of rabinovitch13/kodak-cherish-c525-pairing.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import urllib.error
import urllib.parse
import urllib.request

API = "https://api-t01-r1.perimetersafe.com"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--client-secret", required=True)
    args = parser.parse_args()

    username = input("Account email or username: ").strip()
    password = getpass.getpass("Password (hidden): ")
    basic = base64.b64encode(f"{args.client_id}:{args.client_secret}".encode()).decode()
    form = urllib.parse.urlencode(
        {"grant_type": "password", "username": username, "password": password}
    ).encode()
    req = urllib.request.Request(
        API + "/v1/oauth/token", data=form, method="POST",
        headers={"Authorization": f"Basic {basic}",
                 "Content-Type": "application/x-www-form-urlencoded"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            token = json.load(resp).get("access_token", "")
    except urllib.error.HTTPError as err:
        raise SystemExit(f"Login failed ({err.code}): {err.read().decode(errors='replace')[:200]}")
    if not token:
        raise SystemExit("The server sent no token.")
    print(f"\nToken (lasts about 3 days; keep it private):\n{token}")


if __name__ == "__main__":
    main()
