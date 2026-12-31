"""Probe the still-running Kodak cloud API for one of your own cameras.

Run this yourself: it asks for your account password with a hidden prompt, so
the password never goes anywhere but the login request. It makes read-only
calls (no registration) and writes the replies to a file with tokens removed.

    py tools/probe_cloud_api.py --camera-ip 10.0.x.x --client-id ID --client-secret SECRET

The app's client id and secret are not stored in this repository; they are
published in the README of rabinovitch13/kodak-cherish-c525-pairing.
"""
from __future__ import annotations

import argparse
import base64
import getpass
import json
import re
import urllib.error
import urllib.parse
import urllib.request

API = "https://api-t01-r1.perimetersafe.com"


def call(method: str, path: str, headers: dict, data: bytes | None = None) -> dict:
    req = urllib.request.Request(API + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            status, body = resp.status, resp.read().decode(errors="replace")
    except urllib.error.HTTPError as err:
        status, body = err.code, err.read().decode(errors="replace")
    except OSError as err:
        status, body = 0, str(err)
    return {"request": f"{method} {path}", "status": status, "body": body}


def redact(text: str, secrets: list[str]) -> str:
    for secret in secrets:
        if secret:
            text = text.replace(secret, "<redacted>")
    text = re.sub(r'(\\?"(?:access|refresh)_token\\?"\s*:\s*\\?")[^"\\]+', r"\1<redacted>", text)
    return re.sub(r"\w{6}E048AF\w+", "<camera-id>", text)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--client-id", required=True)
    parser.add_argument("--client-secret", required=True)
    parser.add_argument("--camera-ip", help="read the camera's ID from it (get_udid)")
    parser.add_argument("--udid", help="the camera's ID, if not using --camera-ip")
    parser.add_argument("--out", default="cloud_probe.json")
    parser.add_argument("--register", action="store_true",
                        help="create a new account on the service first (asks for the details)")
    args = parser.parse_args()

    if args.register:
        new_user = input("New username (6-30 letters, digits or -.@_): ").strip()
        new_email = input("Email for the account: ").strip()
        new_pass = getpass.getpass("New password (hidden): ")
        if getpass.getpass("Repeat password: ") != new_pass:
            raise SystemExit("Passwords differ; nothing was sent.")
        reply = call("POST", "/v1/users/account", {"Content-Type": "application/json"},
                     json.dumps({"user_name": new_user, "email": new_email, "password": new_pass,
                                 "confirm_password": new_pass, "tandc_id": "4"}).encode())
        print(f"Sign-up reply: {reply['status']} {redact(reply['body'], [new_pass])[:300]}")
        if reply["status"] != 200:
            raise SystemExit("Sign-up failed; stopping.")
        print("Account created. Confirm the email within 30 days. Now log in below.")

    udid = args.udid
    if args.camera_ip:
        with urllib.request.urlopen(f"http://{args.camera_ip}/?req=get_udid", timeout=8) as resp:
            udid = resp.read().decode().strip().split(":")[-1].strip()

    username = input("Account email or username: ").strip()
    password = getpass.getpass("Password (hidden): ")
    basic = base64.b64encode(f"{args.client_id}:{args.client_secret}".encode()).decode()
    form = urllib.parse.urlencode(
        {"grant_type": "password", "username": username, "password": password}
    ).encode()
    login = call("POST", "/v1/oauth/token",
                 {"Authorization": f"Basic {basic}",
                  "Content-Type": "application/x-www-form-urlencoded"}, form)
    results = [login]
    token = ""
    try:
        token = json.loads(login["body"]).get("access_token", "")
    except ValueError:
        pass
    if token:
        # The 401s after a good login mean the token isn't being sent the way the server wants.
        # Try the likely forms on one path and keep the first the server accepts.
        auth, in_url = {"Authorization": f"Bearer {token}"}, False
        forms = [
            ("Bearer header", f"/v1/users/devices", {"Authorization": f"Bearer {token}", "Accept": "application/json"}),
            ("bearer header", "/v1/users/devices", {"Authorization": f"bearer {token}", "Accept": "application/json"}),
            ("bare token header", "/v1/users/devices", {"Authorization": token, "Accept": "application/json"}),
            ("access_token in URL", f"/v1/users/devices?access_token={token}", {"Accept": "application/json"}),
        ]
        for label, path, headers in forms:
            result = call("GET", path, headers)
            result["request"] = f"GET /v1/users/devices  [{label}]"
            results.append(result)
            if result["status"] != 401:
                in_url = "Authorization" not in headers
                auth = headers
                break
        paths = ["/v1/users/account", "/v1/users/apps"]
        if udid:
            paths += [f"/v1/users/devices/{udid}", f"/v1/devices/{udid}/dst"]
        for path in paths:
            # the working form must be repeated on every call, or the server answers 401
            sent = f"{path}{'&' if '?' in path else '?'}access_token={token}" if in_url else path
            result = call("GET", sent, auth)
            result["request"] = f"GET {path}"
            results.append(result)
    else:
        print("Login failed; see the file for the server's reply.")

    secrets = [password, args.client_secret, basic, token, username]
    with open(args.out, "w", encoding="utf-8") as fh:
        fh.write(redact(json.dumps(results, indent=2), secrets))
    for r in results:
        print(f"  {r['status']}  {r['request']}")
    print(f"Wrote {args.out}. Tokens, your password and the client secret are removed; "
          "check it before sharing.")


if __name__ == "__main__":
    main()
