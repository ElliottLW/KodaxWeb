"""Answer a camera's registration ourselves, in the shape the Kodak API used.

The keys, tokens and topics are made up. They are derived from the camera's ID,
so a camera that registers again gets the same ones. Our own cloud sink does
not check them.
"""
from __future__ import annotations

import datetime
import hashlib
import json
import re

_DEVICE = re.compile(r"^/v\d/devices/([0-9A-Za-z]+)/(\w+)")


def _fake(device_id: str, role: str) -> str:
    return hashlib.sha256(f"{device_id}:{role}".encode()).hexdigest()


def local_reply(method: str, path: str, body: bytes) -> tuple[int, bytes]:
    """Return ``(status, JSON body)`` for one request from a camera."""
    match = _DEVICE.match(path.split("?", 1)[0])
    device_id, action = match.groups() if match else ("", "")
    data: object = None
    code = None
    if method == "POST" and action == "register":
        try:
            sent = json.loads(body)
        except ValueError:
            sent = None
        if not isinstance(sent, dict):
            return 400, b'{"status":400,"msg":"Bad request","data":null}'
        topic = lambda role: f"{role}/{_fake(device_id, role)}/sub"  # noqa: E731
        now = datetime.datetime.now(datetime.timezone.utc)
        code = "success_register_device"
        data = {
            "repeater_status": 200, "cam_action": 0,
            "mqtt": {
                "client_id": _fake(device_id, "client"),
                "access_key": _fake(device_id, "access"),
                "secret_key": _fake(device_id, "secret"),
                "ap_mqtt_topic": topic("system_ap"),
                "role": 2,
                "subscribe_topic": topic(f"device_{device_id[3:6]}"),
                "publish_cmd_topic": topic("system_notification"),
                "subscribe_topic_type": 1,
            },
            "current_time": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "device_id": device_id, "device_status": 3,
            "device_token": _fake(device_id, "token")[:32], "sig": "", "plan_id": "plan_01",
            "local_ip": sent.get("local_ip", ""), "router_ssid": sent.get("router_ssid", ""),
            "router_name": None, "version": sent.get("version", ""),
        }
    elif action == "update_info_ext":
        data = {"repeater_status": 200, "cam_action": 0, "mqtt": None}
    elif action == "dst":
        data = []
    reply = {"status": 200, "msg": "Success", "data": data,
             "path": None, "errorCode": code, "statusCode": None}
    return 200, json.dumps(reply, separators=(",", ":")).encode()
