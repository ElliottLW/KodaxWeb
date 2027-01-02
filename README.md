<p align="center">
  <img src="kodaxweb/static/logo.svg" alt="KodaxWeb logo" width="160">
</p>

<h1 align="center">KodaxWeb</h1>

<p align="center">
  Keep your Kodak Smart Home cameras working after Kodak's cloud shut down.<br>
  A local web app. No account, no subscription.
</p>

<p align="center">
  <a href="https://github.com/ElliottLW/KodaxWeb/releases/latest"><img src="https://img.shields.io/github/v/release/ElliottLW/KodaxWeb" alt="Latest release"></a>
  <a href="LICENSE.md"><img src="https://img.shields.io/badge/licence-PolyForm%20Noncommercial-blue" alt="Licence: PolyForm Noncommercial"></a>
  <img src="https://img.shields.io/badge/python-3.11%2B-blue" alt="Python 3.11 or newer">
</p>

![KodaxWeb camera page, with live view, status, picture, detection and lullaby controls](docs/screenshot.png)

## Features

- **Live view** with sound (1280×720), snapshots and full screen
- **Status** for temperature, humidity, battery, Wi-Fi and SD card, with each camera shown online or offline
- **Controls** for night vision, picture, motion and sound detection, motion zones, SD recording and lullabies
- **Pan and tilt** on models with a motor, with end-stop protection
- **Set up a new or reset camera** without any Kodak server or account

For Home Assistant, see the companion [KodaxHA](https://github.com/ElliottLW/KodaxHA) integration.

## Requirements

- Python 3.11 or newer
- A Kodak Smart Home (Hubble / CIN platform) camera
- For a new or reset camera: a laptop with Wi-Fi, and control of your network's DNS

## Quick start

For cameras already on your Wi-Fi:

```bash
py -m pip install -r requirements.txt
py -m kodaxweb
```

Run it from this folder, open <http://localhost:8099> and add each camera by its IP address. A DHCP reservation in your router stops the address changing.

| Option | Default | |
|--------|---------|--|
| `--host` | `127.0.0.1` | `0.0.0.0` reaches it from other devices. There is **no login**, so trusted networks only |
| `--port` | `8099` | |
| `--data-dir` | `data/` | Camera list, settings and keys |
| `--cloud-sink` | off | Stand in for Kodak's servers (see below) |
| `--cloud-sink-port` | `8894` | |
| `--debug` | off | Verbose logging |

Live view needs `https://` or `http://localhost`, so put the app behind HTTPS on a server.

## Run it on a server

[deploy/](deploy/README.md) has ready-made setups for TrueNAS SCALE and for Proxmox or Debian. Thanks to [Anthony Main](https://github.com/anthonycmain) for contributing the TrueNAS one.

## Run it as your own camera server

Do this to set up new or reset cameras, and to stop existing ones depending on Kodak.

**1. DNS.** On your router (UniFi, Pi-hole, AdGuard), point these at the machine running KodaxWeb:

```
api-t01-r3.perimetersafe.com
mqtt-t01-r1.perimetersafe.com
mqtt-t01-r2.perimetersafe.com
mqtt-t01-r3.perimetersafe.com
```

The cameras must use your router for DNS.

**2. HTTPS on port 443.** Cameras register over HTTPS and only offer older ciphers. With Caddy, in front of the app:

```
https:// {
    tls /path/to/cert.pem /path/to/key.pem {
        ciphers TLS_ECDHE_RSA_WITH_AES_128_GCM_SHA256 TLS_ECDHE_RSA_WITH_AES_256_GCM_SHA384 TLS_ECDHE_RSA_WITH_AES_128_CBC_SHA TLS_ECDHE_RSA_WITH_AES_256_CBC_SHA
    }
    reverse_proxy 127.0.0.1:8099
}
```

A self-signed **RSA** certificate is enough, for example the `cloud-sink.pem` and `cloud-sink.key` the app writes to its data folder.

**3. Start the app**

```bash
py -m kodaxweb --cloud-sink
```

The app answers each camera's registration with made-up keys and accepts its connection on port 8894. Don't expose ports 443 or 8894 to the internet.

## Set up a new or reset camera

Do the server steps above first. A camera in pairing mode only talks to devices on its own Wi-Fi, so this runs on a laptop.

**Once:** copy `assets/public.pem` out of the official Kodak Smart Home Android `.apk` (it is a zip file; get it from your own phone) and save it as `data/public.pem`. It isn't included here.

1. Hold the camera's **pair** button until the first beep. The light blinks blue and red.
2. Connect the laptop to the `KodakCam-…` network.
3. Run the command and enter your **2.4 GHz** Wi-Fi name and password:

   ```bash
   py -m kodaxweb.setup
   ```

   A successful run looks like this (made-up camera and network):

   ```text
   Looking for a camera in pairing mode...
   Found camera AABBCC000001 (firmware 03.03.92) at 192.168.222.1.

   Camera hotspot: KodakCam-C006000001
   Your Wi-Fi name (2.4 GHz): Home-WiFi
   Wi-Fi password (hidden):
   Time zone: Europe/London  (change with --timezone)

   Send these details to the camera? (y/n) [y]: y
     Contact camera: done
     Set server addresses: done
     Set mains frequency: done
     Exchange encryption key: done
     Set UTC offset: done
     Set timezone: done
     Send Wi-Fi details: done
     Restart camera: done

   Setup finished. The camera is restarting onto 'Home-WiFi'.
   Losing the KodakCam-... network is normal. Wait about a minute, reconnect
   this laptop to your home Wi-Fi, then add the camera on the server (its MAC address is AABBCC000001, which helps find it in your router).
   ```

4. Reconnect the laptop to your Wi-Fi. When the light turns solid blue, add the camera in the web app by its IP address.

`py -m kodaxweb.setup --help` lists the options. The web app's **Set up new camera** page does the same if it runs on that laptop.

## Troubleshooting

| Symptom | Check |
|---------|-------|
| Light blinks blue once a second | It can't reach your Wi-Fi: password, 2.4 GHz, range |
| Setup log shows `1_FailToConnServer` | The DNS records and HTTPS on 443 |
| Slow or stuttering video | Power cable and adapter, then Wi-Fi signal |
| "Setup failed" from the official Kodak app | Use `kodaxweb.setup` instead |

A camera's setup log is at `http://<camera-ip>/?req=get_setup_log`. `500_MobileAppNotConnectedTo` is normal.

## Good to know

- Developed with model 006 (firmware 03.03.56 and 03.03.92). Pan and tilt: models 006, 008 and 018.
- A camera serves one live session at a time.
- 550 kbps is the recommended video quality; higher makes the camera skip more frames.
- On connect the app restores your video quality and turns off background Wi-Fi scanning, which reduces stalls.
- `--cloud-sink` does not bring back the Kodak phone app.

## Research tools

Not needed to use KodaxWeb; kept for fault finding.

| | |
|--|--|
| `python -m kodaxweb.cloud_relay` | Record a camera's registration against Kodak's server, or `--local` for ours |
| `tools/get_cloud_token.py`, `tools/probe_cloud_api.py` | Explore Kodak's service while it lasts |
| `kodaxweb.setup --cloud-host`, `--cloud-token` | Point a camera at the relay |

Captures contain tokens and Wi-Fi details; keep them out of git.

`kodaxweb/vlvl.py` is shared with KodaxHA; keep the two copies in step. Protocol details are in that repo's `CAMERA_API.md`.

## Disclaimer

KodaxWeb is an independent project. It is not affiliated with, endorsed by or supported by Kodak or the camera's manufacturer. "Kodak" is a trademark of its owner and is used here only to say which cameras this works with. Use it only with cameras you own, on your own network.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE.md): free to use, modify and share for any non-commercial purpose; selling it or using it commercially isn't permitted. It comes as is, with no warranty. The licence covers only this project's own code and docs; see [NOTICE](NOTICE).
