#!/bin/bash
# KodaxWeb installer for a fresh Debian 12 container or machine. Run as root.
# Run it again with a newer tag to upgrade: ./install.sh v1.2.0
set -euo pipefail

version="${1:-v1.1.2}"
app=/opt/kodaxweb

[ "$(id -u)" = 0 ] || { echo "Run as root." >&2; exit 1; }
# Never overwrite a web server someone set up for something else.
# $app is made before Caddy is installed, so a half-finished run can be retried.
if command -v caddy >/dev/null && [ ! -d "$app" ]; then
  echo "Caddy is already set up here. Use a fresh container." >&2
  exit 1
fi
mkdir -p "$app/data"

apt-get update
apt-get install -y caddy curl openssl python3-venv

tmp=$(mktemp -d)
curl -fsSL "https://github.com/ElliottLW/KodaxWeb/archive/refs/tags/$version.tar.gz" -o "$tmp/src.tgz"
id kodaxweb >/dev/null 2>&1 || useradd --system --user-group --home-dir "$app" --shell /usr/sbin/nologin kodaxweb
rm -rf "$app/kodaxweb"
tar -xzf "$tmp/src.tgz" -C "$app" --strip-components=1 --no-same-owner
rm -rf "$tmp"
chown -R kodaxweb:kodaxweb "$app/data"
chmod 750 "$app/data"

[ -d "$app/.venv" ] || python3 -m venv "$app/.venv"
"$app/.venv/bin/pip" install -r "$app/requirements.txt"

cat > /etc/systemd/system/kodaxweb.service <<EOF
[Unit]
Description=KodaxWeb local Kodak camera UI
After=network-online.target
Wants=network-online.target

[Service]
User=kodaxweb
Group=kodaxweb
WorkingDirectory=$app
ExecStart=$app/.venv/bin/python -m kodaxweb --host 127.0.0.1 --port 8099 --data-dir $app/data --cloud-sink
Restart=on-failure
RestartSec=3
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF

# Browsers only allow live view over HTTPS, and cameras register on port 443.
ip=$(hostname -I | awk '{print $1}')
if [ ! -f /etc/caddy/kodaxweb.crt ]; then
  openssl req -x509 -newkey rsa:2048 -nodes -days 825 \
    -keyout /etc/caddy/kodaxweb.key -out /etc/caddy/kodaxweb.crt \
    -subj "/CN=$ip" -addext "subjectAltName=IP:$ip"
  chmod 640 /etc/caddy/kodaxweb.key
fi

cat > /etc/caddy/Caddyfile <<EOF
# Written by the KodaxWeb installer.
{
	admin off
	auto_https off
	default_sni $ip
	servers {
		protocols h1 h2
	}
}

http:// {
	redir https://{host}{uri} temporary
}

https:// {
	tls /etc/caddy/kodaxweb.crt /etc/caddy/kodaxweb.key {
		ciphers TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384 TLS_ECDHE_RSA_WITH_CHACHA20_POLY1305_SHA256 TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA
	}
	reverse_proxy 127.0.0.1:8099 {
		flush_interval -1
	}
}
EOF

# An unprivileged LXC can't give the caddy user port 443, so Caddy runs as root.
mkdir -p /etc/systemd/system/caddy.service.d
cat > /etc/systemd/system/caddy.service.d/kodaxweb.conf <<EOF
[Service]
User=root
Group=root
AmbientCapabilities=
EOF

systemctl daemon-reload
systemctl enable kodaxweb caddy
systemctl restart kodaxweb caddy

echo "KodaxWeb $version is running. Open https://$ip"
