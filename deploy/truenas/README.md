# KodaxWeb on TrueNAS SCALE

Contributed by [Anthony Main](https://github.com/anthonycmain). Needs TrueNAS SCALE 24.10 or newer.

1. Create a dataset for the app's data, for example `/mnt/tank/apps/kodaxweb`.
2. Copy [truenas.yaml](truenas.yaml) and change the two lines marked `CHANGE ME` to your dataset's path.
3. Go to **Apps > Discover Apps > ⋮ > Install via YAML** and paste it in.
4. Open `https://<truenas-ip>:30443`. The first start downloads the app, so give it a few minutes. The certificate is self-signed, so your browser warns you.

There is **no login**: keep it on your home network and never port-forward it.

## New or reset cameras

You need the DNS records in the [main README](../../README.md#run-it-as-your-own-camera-server). Cameras also register on port 443, so move the TrueNAS web interface off it, then change `30443` to `443` in the `https` section of the YAML.

## Upgrading

Change `KODAX_VERSION` to the release you want and save.
