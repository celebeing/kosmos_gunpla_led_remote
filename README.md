# KOSMOS Strike Freedom BLE for Home Assistant

Control the KOSMOS **Strike Freedom (K-SF)** Gunpla LED kit from Home Assistant over local Bluetooth. Use a standard light entity for everyday control and the **KOSMOS** sidebar for editing the wings, eyes and animations.

**Experimental · 0.5.1** · Tested with Home Assistant Core 2026.9.0 and a connectable ESPHome Bluetooth proxy. Other KOSMOS controllers may use different commands.

[**Try the interactive demo**](https://celebeing.github.io/kosmos_gunpla_led_remote/) · [Add to HACS](https://my.home-assistant.io/redirect/hacs_repository/?owner=celebeing&repository=kosmos_gunpla_led_remote&category=integration) · [Download the integration](https://github.com/celebeing/kosmos_gunpla_led_remote/releases/latest)

The demo runs in your browser with simulated devices. It needs no account or Bluetooth access.

![Effects catalogue with measured LED strips and background choices](docs/images/effects.png)

> [!WARNING]
> Some effects flash rapidly. Flashing previews are disabled by default. Playing an effect on the physical kit can still produce flashes.

## Before installing

- You need an already provisioned K-SF controller, a working Home Assistant Bluetooth integration and a nearby adapter or proxy that supports **active connections**.
- You need the device's **MAC address, UUID, device ID and 16-character local key**. Obtain these from your own provisioning records before installing. Bluetooth discovery alone provides no key. This project does not provision devices or retrieve credentials.
- Once configured, the integration runs locally without a phone, camera or cloud account. Disconnect the mobile app and any other BLE client using the controller.

## Installation

Choose one method, then complete the setup below.

- **HACS custom repository** — In HACS, open the menu → Custom repositories. Add `https://github.com/celebeing/kosmos_gunpla_led_remote` as an **Integration**, then download **KOSMOS Strike Freedom BLE**.
- **Manual** — Copy the entire `custom_components/kosmos_ble` directory into your Home Assistant configuration directory under `custom_components/`. Keep the JavaScript, JSON and translation files.

### Connect your kit

1. Inside the Home Assistant configuration directory, create a separate `kosmos_ble/` folder next to `custom_components/`. Name the JSON file after your MAC address in lowercase without separators. For the fictional address below the path is `kosmos_ble/020000000001.json`.

   ```json
   {
     "mac": "02:00:00:00:00:01",
     "uuid": "<your-device-uuid>",
     "device_id": "<your-device-id>",
     "local_key": "<your-local-key>"
   }
   ```

2. Replace all four values and the filename. Restrict file access to Home Assistant. Keep the file out of Git, the web-served `www/` folder and issue reports.
3. Restart Home Assistant. Under **Settings → Devices & services**, accept discovery or choose **Add integration → KOSMOS Strike Freedom BLE**. Confirm the address.
4. Open **KOSMOS** in the sidebar. Try **Remote** or use the light entity from a dashboard. If only diagnostics appear, check the filename and access permissions, then reload the integration entry.

## What you can do

| View | Controls |
| --- | --- |
| Remote | Power, wing brightness, independent eyes, speed, pause and favorites |
| Effects | Search by name or ID, filter by motion, compare measured previews and choose a background |
| Studio | Set a solid color, edit animations, paint eight zones or configure the wings separately |
| Playlists | Combine saved designs and factory effects with durations, repeat and shuffle |
| Music | Choose a microphone pattern and sensitivity |

![Remote with a wing diagram and independent controls](docs/images/remote.png)

**Save** stores a design in Home Assistant. **Apply** sends it to the kit. The two wings are linked by default. Master brightness scales the wings and leaves eye brightness alone.

![Studio with the eight-zone editor](docs/images/studio.png)

### Try it without hardware

Run `python3 -I tools/build_demo.py` from the repository root and open `local/ui/KOSMOS.html` in a browser. The demo uses simulated state and embedded previews. Reloading resets it.

## Known limits

- A reconnect can report power alone. Use **Restore** to replay the last acknowledged design. After power-on, automatic restore waits for the configured startup animation duration (10 seconds by default).
- Preview strips use measured light samples. Colors and timing are approximate. Fast flashes can be missed.
- Home Assistant runs the playlist timer. Disconnecting or restarting stops playback progression. End-to-end playlist timing on hardware and microphone response still need verification.

See the [control guide and automation examples](docs/controls.md), [camera measurements and effect index](docs/visual-index.md) and [contributor guide](CONTRIBUTING.md).

## License

[MIT](LICENSE). This independent community project is unaffiliated with KOSMOS, Tuya and Home Assistant.
