"""Record a camera's cloud registration, relaying it to the live service or not.

Research tool: it sits between a camera and the still-running API server,
passes every request through unchanged and writes each request/response pair
to ``cloud_capture.jsonl`` in the data directory. The capture shows exactly
what the camera sends and what a working server answers, which is what a
local stand-in would need to copy.

    py -m kodaxweb.cloud_relay

Point the camera at this machine during pairing (``py -m kodaxweb.setup
--cloud-host <this machine's IP> --cloud-token <token>``). The capture holds
the camera's ID and your account token: keep it private and out of git.
"""
from __future__ import annotations

import argparse
import asyncio
import datetime
import json
import logging
import ssl
from pathlib import Path

import aiohttp
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID

from . import DEFAULT_DATA_DIR
from .local_cloud import local_reply

_LOGGER = logging.getLogger("kodaxweb.cloud_relay")

UPSTREAM = "https://api-t01-r1.perimetersafe.com"
_HOP_HEADERS = {"host", "content-length", "connection", "transfer-encoding", "accept-encoding"}
_MAX_HEADER = 64 * 1024


def _ensure_cert(directory: Path) -> tuple[Path, Path]:
    """A local self-signed certificate; ours, not the service's."""
    directory.mkdir(parents=True, exist_ok=True)
    cert_path, key_path = directory / "cloud-relay.pem", directory / "cloud-relay.key"
    if cert_path.exists() and key_path.exists():
        return cert_path, key_path
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    now = datetime.datetime.now(datetime.timezone.utc)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "api-t01-r3.perimetersafe.com")])
    cert = (
        x509.CertificateBuilder()
        .subject_name(name).issuer_name(name).public_key(key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1))
        .not_valid_after(now + datetime.timedelta(days=3650))
        .sign(key, hashes.SHA256())
    )
    key_path.write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL,
        serialization.NoEncryption()))
    cert_path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))
    return cert_path, key_path


def _tls_context(directory: Path) -> ssl.SSLContext:
    """Accept old cameras: allow TLS 1.0 and weak ciphers where OpenSSL permits."""
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    cert_path, key_path = _ensure_cert(directory)
    context.load_cert_chain(cert_path, key_path)
    try:
        context.minimum_version = ssl.TLSVersion.TLSv1
        context.set_ciphers("ALL:@SECLEVEL=0")
    except (ssl.SSLError, ValueError) as err:
        _LOGGER.warning("could not relax TLS settings (%s); old firmware may not connect", err)
    return context


async def _read_request(reader: asyncio.StreamReader) -> tuple[str, str, dict[str, str], bytes] | None:
    head = await reader.readuntil(b"\r\n\r\n")
    if len(head) > _MAX_HEADER:
        return None
    lines = head[:-4].decode("latin-1").split("\r\n")
    parts = lines[0].split(" ", 2)
    if len(parts) < 2:
        return None
    headers = {}
    for line in lines[1:]:
        key, sep, value = line.partition(":")
        if sep:
            headers[key.strip().lower()] = value.strip()
    length = int(headers.get("content-length", 0) or 0)
    body = await reader.readexactly(length) if length else b""
    return parts[0], parts[1], headers, body


class CloudRelay:
    def __init__(self, data_dir: Path, upstream: str = UPSTREAM, forward: bool = True) -> None:
        self._data_dir = data_dir
        self._upstream = upstream
        self._forward = forward  # False: record only, nothing leaves this machine
        self._log_path = data_dir / "cloud_capture.jsonl"
        self._http: aiohttp.ClientSession | None = None

    async def handle(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername")
        try:
            request = await _read_request(reader)
            if request is None:
                return
            method, path, headers, body = request
            assert self._http is not None
            if self._forward:
                out_headers = {k: v for k, v in headers.items() if k not in _HOP_HEADERS}
                async with self._http.request(
                    method, self._upstream + path, headers=out_headers, data=body or None,
                    timeout=aiohttp.ClientTimeout(total=30),
                ) as resp:
                    payload = await resp.read()
                    status, reply_headers = resp.status, dict(resp.headers)
            else:
                status, payload = local_reply(method, path, body)
                reply_headers = {"Content-Type": "application/json;charset=UTF-8"}
            self._record(peer, method, path, headers, body, status, reply_headers, payload)
            keep = {k: v for k, v in reply_headers.items()
                    if k.lower() in ("content-type", "cache-control", "date")}
            head = f"HTTP/1.1 {status} OK\r\n" + "".join(f"{k}: {v}\r\n" for k, v in keep.items())
            head += f"Content-Length: {len(payload)}\r\nConnection: close\r\n\r\n"
            writer.write(head.encode("latin-1") + payload)
            await writer.drain()
        except (asyncio.IncompleteReadError, ConnectionError, aiohttp.ClientError, TimeoutError) as err:
            _LOGGER.warning("relay error from %s: %s", peer, err)
        finally:
            writer.close()

    def _record(self, peer, method, path, headers, body, status, reply_headers, payload) -> None:
        entry = {
            "time": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "from": peer[0] if peer else None,
            "request": {"method": method, "path": path, "headers": headers,
                        "body": body.decode("utf-8", "replace")},
            "response": {"status": status, "headers": reply_headers,
                         "body": payload.decode("utf-8", "replace")},
        }
        with self._log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry) + "\n")
        _LOGGER.info("%s %s -> %s (%d bytes)", method, path, status, len(payload))

    async def run(self, host: str, port: int) -> None:
        async with aiohttp.ClientSession() as self._http:
            server = await asyncio.start_server(
                self.handle, host, port, ssl=_tls_context(self._data_dir))
            _LOGGER.info("relaying %s:%d to %s; capture in %s", host, port,
                         self._upstream if self._forward else "local replies", self._log_path)
            async with server:
                await server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=443)
    parser.add_argument("--data-dir", type=Path, default=DEFAULT_DATA_DIR)
    parser.add_argument("--local", action="store_true",
                        help="answer the camera ourselves (see local_cloud); send nothing to Kodak")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    try:
        asyncio.run(CloudRelay(args.data_dir, forward=not args.local).run(args.host, args.port))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
