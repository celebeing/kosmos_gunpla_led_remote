# KOSMOS controls and automation

## Sidebar updates

Since 0.5.1 the manifest version identifies the JavaScript module, custom element and preview URL. Bump the version for every frontend release. After a server update, reload an open HA tab to refresh its panel registration. Check the version next to KOSMOS and open Effects for grouped animations and preview strips.

## Entities in 0.5.1

| HA platform | Controls | Behavior |
| --- | --- | --- |
| Light | Power, brightness, RGB and effects | Static RGB uses linked Steady records. Favorites appear first, followed by factory and saved effects. |
| Number | Animation speed and eye brightness | 1–100, available on confirmed or acknowledged custom layouts. Different wing speeds have no common value until explicitly adjusted. |
| Select | Eye effect and playlist | Six eye modes, plus a separate selector of saved sequences. |
| Switch | Pause animation and playlist playback | Pausing freezes the remaining playlist interval. Stopping a playlist leaves the last track playing. |
| Sensor | BLE connection and last RSSI | The link sensor remains visible while reconnecting. RSSI can be stale. |
| Button | Read status and refresh | Status request and DP 109. |
| Advanced controls | Mode, raw preset number, microphone mode and sensitivity, controller auto cycle | Disabled by default for new entities. Existing entity registry settings may persist. Music in the panel uses the light service. |

Do not combine RGB and effect in one call. Speed and eye edits update only the relevant bytes in the original four-record scene and preserve the master. The master scales nonzero wing channels from the unscaled source, rounded with a minimum of 1, and leaves eyes and the hidden line alone. A regular power-on or observed off-to-on edge restores the last acknowledged selection after **Startup animation duration** (default 10 seconds). The countdown shows the HA timer, not a firmware completion signal. Explicit selections bypass the delay. A first connection report is not an edge. Unavailable layouts do not enable speed or eye controls. After a reconnect, a brightness-only write cannot silently resend a stale animation. Restore the last design explicitly if the device has not reported its layout.

Native mode uses the K-SF profile automatically. The device may acknowledge a status query without sending an initial snapshot. After login it processes the time request and waits for the status reply, then sends DP 109 once to request power. HA controls become available after the matching refresh acknowledgement. Controls accept writes while connected with unknown state. A successful write acknowledgement permits an assumed value until a device report arrives. Concurrent reports take priority. Disconnect clears cached values and marks controls unavailable. Each GATT write, including a protocol reply, has a five-second timeout. After transmission the DP acknowledgement has an eight-second timeout. Either timeout closes the session to new writes immediately. Reconnection starts one second after teardown of an established session, with backoff on connection failures. No command is replayed. A device rejection with a matching DP header leaves the link open. A 400 ms grace period after each DP acknowledgement precedes the next command. Reports during that pause precede the new command’s state snapshot.

## Sidebar and design studio

HA serves only the panel module and measured preview data. The page uses the signed-in user's HA state and service permissions. The device selector uses group and role attributes. The optional connection sensor supplies the light entity ID when unavailable HA states omit custom attributes. Unloading the last participating entry removes the page.

- **Remote** displays playing, estimated, starting and reconnecting states separately from editing. The power button, master, eyes, speed and pause operate on the active controller. Favorites and saved cards start on click. Pinning from the effect catalogue creates a named design if necessary. Library capacity is 32 designs per controller.
- **Effects** groups variants into families with separate background choices. Search by label or menu ID. Click a pattern to edit, or use play to send it immediately. Clicking Change effect from Studio returns the selection to the targeted wing. Flashing previews are opt-in. The real hardware can still flash when a pattern is sent.
- **Studio** holds per-device drafts in memory for the life of the page. A browser refresh loses unsaved edits. Animation and Solid use DP 105. Gradient and Zones use the eight spatial rows of DP 103. Paint by dragging over the wing diagram, or use the eight color controls. Each wing shares one pattern across four blades. Direction is relative to the root. When linked, both wings change. Linking different wings requires choosing a side. Eye lock keeps the last known eye record across custom scene changes. Adjust pinned eyes on Remote. Independent eye-off has no verified command.
- **Apply** plays without saving. **Save** persists without writing BLE. **Revert** restores the starting draft without changing hardware. Live preview is off by default. It waits one second after edits, serializes writes and cancels pending edits on departure, power-off or link loss. An already transmitted write cannot be undone. Explicit playback can stop an active playlist.
- **Playlists** mix named saved designs and factory effects. Save a sequence with per-track durations from 1 to 86400 seconds, optional shuffle and repeat. The HA timer starts after each acknowledged selection. Shuffle avoids an immediate repeat across passes when possible. A stopped, unloaded, disconnected or powered-off controller cancels the timer, as does manual playback. A stale callback checks its identity under the same controller lock before advancing. Lists persist in an HA store. Active timers do not resume after an HA restart. Removing a referenced design requires removing its playlist references first.
- **Music** exposes six microphone patterns and sensitivity. No controlled audio validation was performed. The legacy device cycle action remains available for compatibility. It did not visibly advance on the bench. Server playlists use ordinary scene selection instead.

The existing `kosmos_ble.apply`, `save`, `delete` and `cycle` actions retain their payloads. The new `kosmos_ble.studio` action targets the light. Its action field accepts `favorite` (design name and boolean value), `keep_eyes` (boolean), `tune` (object with speed, eye_level or zero-based eyes), `music` (pattern 1–6 and sensitivity 1–100), `save_playlist`, `select_playlist`, `delete_playlist`, `start`, `stop` and `restore`. Example HA sequence with an existing saved playlist:

```yaml
- action: kosmos_ble.studio
  target:
    entity_id: light.example
  data:
    action: start
    name: Evening
```

For `save_playlist`, pass a name and a value such as `{"repeat":true,"shuffle":false,"items":[{"name":"Wing Deployment","seconds":60}]}`. Turning on Playlist playback starts the currently selected list. No browser, camera or cloud is required. Removing the integration entry deletes its local library, playback memory and studio preferences.

## Measured previews and offline review

The browser reads `previews.json` once. The file contains anonymous base64 byte arrays derived from the [local camera study](visual-index.md). Each frame contains eight sample positions per side, or one visor level. One blade from each side represents that wing. The panel repeats these traces on the schematic and approximately recolors single-color masks. Speed, brightness, background separation and direction are visual approximations. The measured 30 fps clips were resampled to 20 Hz. Do not infer firmware timing, exact colors or strobe frequency. Screenshots, recordings and HA state snapshots stay outside the component.

Run `python3 -I tools/build_demo.py` to generate `local/ui/KOSMOS.html` with the panel, samples and an in-memory simulation. It has no BLE or HA connection.

## Diagnostics and legacy adapter

Without credentials, only diagnostics are available by default. Read status checks the GATT layout and disconnects. RSSI can be stale. An optional [Local Tuya BLE](https://github.com/Wheemer/local-tuya-ble/tree/0.14.1) fallback uses a previously authorized entry for the same address. Its compatibility is unverified. A blank options profile observes reports only. A JSON profile such as `{"power": 1}` enables the legacy light after matching types arrive. Its optional enum scene mapping is incompatible with integer DP 104.
