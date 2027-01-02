# KodaxWeb on Proxmox

A small Debian container running the app as a service, with Caddy providing HTTPS. The same script works on any fresh Debian 12 machine.

## 1. Create the container

In the Proxmox web interface, **Create CT** with:

| Setting | Value |
|---------|-------|
| Template | Debian 12 |
| Unprivileged | yes |
| Cores / memory / disk | 1 / 512 MB / 4 GB |
| Network | the same network as the cameras, with a static IP or DHCP reservation |

Start it.

## 2. Install

In the container's console, as root:

```bash
apt-get update && apt-get install -y curl
curl -fsSLO https://raw.githubusercontent.com/ElliottLW/KodaxWeb/main/deploy/proxmox/install.sh
bash install.sh
```

Open `https://<container-ip>`. The certificate is self-signed, so your browser warns you the first time.

There is **no login**: keep it on your home network and never port-forward it. If you use the Proxmox firewall, allow TCP 80 and 443 from your network and TCP 8894 from the cameras.

To set up new or reset cameras you also need the DNS records in the [main README](../../README.md#run-it-as-your-own-camera-server).

## Upgrading

Run the script again with the release you want. Cameras and keys in `/opt/kodaxweb/data` are kept.

```bash
bash install.sh v1.2.0
```

If the container's IP address changes, delete `/etc/caddy/kodaxweb.crt` and run the script again.
