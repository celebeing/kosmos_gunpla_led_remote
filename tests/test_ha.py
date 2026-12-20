import asyncio

from homeassistant.exceptions import HomeAssistantError
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

from custom_components.kosmos_ble import Hub, config_flow, sensor, button, light
from custom_components.kosmos_ble.profile import Profile, SERVICE, WRITE, NOTIFY, matches, validate_services


class ProfileTests(unittest.TestCase):
    def test_discovery(self):
        info = SimpleNamespace(name="kosmo", service_data={SERVICE:b"x"},connectable=True)
        self.assertTrue(matches(info))
        info.name = "other"
        self.assertFalse(matches(info))

    def test_gatt(self):
        svc = MagicMock()
        chars = [SimpleNamespace(uuid=WRITE, properties=["write-without-response"]),
                 SimpleNamespace(uuid=NOTIFY, properties=["notify"])]
        svc.get_service.return_value.characteristics = chars
        self.assertTrue(validate_services(svc))
        chars.pop()
        self.assertFalse(validate_services(svc))

    def test_profile(self):
        p = Profile(10,11,10,1000,12,[5,6,7,8,9,10])
        self.assertEqual(p.encode(True,0),{10:False})
        self.assertEqual(p.encode(True,255,"Preset 6"),{10:True,11:1000,12:10})
        for i in range(1,256):
            self.assertEqual(p.decode_brightness(p.encode(True,i)[11]), i)
        for args in [(0,), (10,10), (1,2,100,10), (1,None,1,255,3,[1]*6)]:
            with self.assertRaises(ValueError):
                Profile(*args)


class EntityTests(unittest.IsolatedAsyncioTestCase):
    async def test_sidebar_options(self):
        flow = config_flow.Options()
        entry = SimpleNamespace(options={}, runtime_data=SimpleNamespace(credentials_available=True))
        with patch.object(config_flow.Options, "config_entry", entry):
            form = await flow.async_step_init()
            submit = getattr(flow, "async_step_" + form["step_id"])
            result = await submit({"sidebar": False})
            self.assertEqual(result["data"], {"sidebar": False})

    async def test_report_and_write(self):
        hub = MagicMock()
        hub.values, hub.types, hub.timestamps = {}, {}, {}
        hub.profile = Profile(7)
        hub.transport.is_connected = True
        hub.lock = __import__("asyncio").Lock()
        hub.transport.update = AsyncMock()
        listeners = []
        hub.async_add_listener.side_effect = lambda cb: (listeners.append(cb),lambda:listeners.remove(cb))[1]
        hub.async_update_listeners.side_effect = lambda: [cb() for cb in listeners]
        entity = light.StrikeFreedom(hub)
        self.assertFalse(entity.available)
        point = SimpleNamespace(id=7,type=SimpleNamespace(name="DT_BOOL"),timestamp=1,value=False,changed_by_device=False)
        Hub.report(hub,[point])
        self.assertTrue(entity.available)
        self.assertFalse(entity.is_on)
        async def send(changes):
            point.value = changes[7]
            Hub.report(hub,[point])
            self.assertFalse(entity.is_on)
            point.timestamp += 1
            Hub.report(hub,[point])
        hub.transport.set_multiple_values = send
        await entity.async_turn_on()
        self.assertTrue(entity.is_on)
        self.assertFalse(listeners)
        hub.types[7] = "DT_ENUM"
        self.assertFalse(entity.available)
        with self.assertRaises(HomeAssistantError):
            await entity.async_turn_off()


class NativeEntities(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        import asyncio
        from custom_components.kosmos_ble import native, number, select, switch, platforms
        from homeassistant.const import Platform
        hub = self.hub = MagicMock()
        from custom_components.kosmos_ble.playback import Memory
        hub.memory = Memory(MagicMock(), "test")
        hub.memory.store = AsyncMock()
        hub.memory.studio.store = AsyncMock()
        hub.memory.studio.store.async_load.return_value = None
        hub.config_entry.options = {}
        hub.config_entry.entry_id = "fixture"
        hub.address = "fixture"
        from custom_components.kosmos_ble.editor import Library
        hub.library = Library(MagicMock(), "test")
        hub.library.store = AsyncMock()
        hub.credentials_available = True
        hub.types,hub.values,hub.timestamps,hub.assumed = {},{},{},set()
        hub.lock = asyncio.Lock()
        hub.profile = Profile(1,3,10,1000)
        grace = patch.object(native, "REPORT_GRACE", 0)
        grace.start()
        self.addCleanup(grace.stop)
        self.transport = hub.transport = native.Native(hub,{})
        self.transport.is_connected = True
        self.session = self.transport.session = MagicMock()
        header = bytes.fromhex("0000000001")
        self.sent = []
        self.session.next_dp_header.return_value = header

        async def send(payload):
            self.sent.append(payload)
            self.transport.pending.set_result((1,header+b"\x00"))
            return header

        self.session.write_points = send
        entities = []
        entry = SimpleNamespace(runtime_data=hub)
        for platform in [light, number, select, switch, button, sensor]:
            await platform.async_setup_entry(None, entry, entities.extend)
        self.assertIn(Platform.LIGHT, platforms(hub))
        self.assertEqual(len(entities),16)
        self.assertEqual(len({e.unique_id for e in entities}),16)
        self.entities = {e.role:e for e in entities if hasattr(e,"role")}

    async def test_native_controls(self):
        e = self.entities
        lamp = e["light"]
        self.assertTrue(lamp.available)
        self.assertIsNone(lamp.is_on)
        self.assertEqual(lamp.extra_state_attributes["kosmos_group"],"fixture")
        await lamp.async_turn_on(brightness=255)
        self.assertEqual(self.sent[-1],{1:(1,b"\x01"),3:(2,bytes.fromhex("000003e8"))})
        self.assertTrue(lamp.is_on)
        self.assertTrue(lamp.assumed_state)
        self.transport.report({1:(1,b"\x00"),3:(2,bytes.fromhex("0000000a"))})
        self.assertEqual(lamp.brightness,1)
        self.assertFalse(lamp.is_on)
        self.assertFalse(lamp.assumed_state)
        await lamp.async_turn_on(brightness=0)
        self.assertEqual(self.sent[-1],{1:(1,b"\x00")})
        await e["mode"].async_select_option("scene")
        self.assertEqual(self.sent[-1],{2:(4,b"\x02")})
        self.assertEqual(e["mode"].current_option,"scene")
        for role,dp,n in (("preset",104,23),("music",102,10),("sensitivity",108,80)):
            await e[role].async_set_native_value(float(n))
            self.assertEqual(self.sent[-1],{dp:(2,n.to_bytes(4,"big"))})
            self.assertEqual(e[role].native_value,n)
        for role,dp in (("pause",107),("auto",110)):
            await e[role].async_turn_on()
            self.assertTrue(e[role].is_on)
            await e[role].async_turn_off()
            self.assertEqual(self.sent[-1],{dp:(1,b"\x00")})
        await e["refresh"].async_press()
        self.assertEqual(self.sent[-1],{109:(1,b"\x01")})
        self.assertNotIn(109,self.hub.values)

    async def test_missing_ack_blocks_queued_write(self):
        from custom_components.kosmos_ble import native
        transport = self.transport
        started = asyncio.Event()
        async def unconfirmed(payload):
            started.set()
            return b"token"
        self.session.write_points = AsyncMock(side_effect=unconfirmed)
        with patch.object(native, "ACK_TIMEOUT", 0.02):
            first = asyncio.create_task(transport.set_multiple_values({1: True}))
            await started.wait()
            second = asyncio.create_task(transport.set_multiple_values({1: False}))
            outcomes = await asyncio.gather(first, second, return_exceptions=True)
        self.assertIsInstance(outcomes[0], TimeoutError)
        self.assertIsInstance(outcomes[1], HomeAssistantError)
        self.session.write_points.assert_awaited_once()
        self.assertFalse(self.entities["light"].available)
        self.assertTrue(transport._lost.is_set())
        self.assertIsNone(transport.pending)
        self.assertFalse(self.hub.assumed)

    async def test_stalled_report_response_interrupts_command(self):
        from custom_components.kosmos_ble import native
        transport = self.transport
        client = AsyncMock()
        async def stall(*args, **kwargs):
            await asyncio.Event().wait()
        client.write_gatt_char.side_effect = stall
        started = asyncio.Event()
        async def sent(payload):
            started.set()
            return b"token"
        self.session.write_points = sent
        command = asyncio.create_task(transport.set_multiple_values({1: True}))
        await started.wait()
        with patch.object(native, "GATT_TIMEOUT", 0.01):
            with self.assertRaises(ConnectionError):
                await transport._write_chunk(client, transport._lost, b"reply", "test")
        with self.assertRaises(ConnectionError):
            await asyncio.wait_for(command, 0.2)
        self.assertFalse(transport.is_connected)
        with self.assertRaises(ConnectionError):
            await transport._write_chunk(client, transport._lost, b"late", "test")
        client.write_gatt_char.assert_awaited_once()

    async def test_gatt_error_during_send(self):
        from bleak.exc import BleakError
        client = AsyncMock()
        client.write_gatt_char.side_effect = BleakError("GATT 133")
        transport = self.transport
        async def write(payload):
            await transport._write_chunk(client, transport._lost, b"fragment", "test")
        self.session.write_points = write
        with self.assertRaises(HomeAssistantError):
            await self.entities["light"].async_turn_on()
        self.assertFalse(transport.is_connected)
        self.assertIsNone(transport.pending)
        self.assertFalse(self.hub.assumed)

    async def test_old_disconnect_and_device_rejection(self):
        transport = self.transport
        transport._invalidate(asyncio.Event())
        header = self.session.next_dp_header()
        async def rejected(payload):
            transport.pending.set_result((1, header + b"\x01"))
            return header
        self.session.write_points = rejected
        with self.assertRaisesRegex(HomeAssistantError, "not acknowledged"):
            await transport.set_multiple_values({1: True})
        self.assertTrue(transport.is_connected)

    async def test_report_grace_between_commands(self):
        from custom_components.kosmos_ble import native
        with patch.object(native, "REPORT_GRACE", 0.4), \
             patch.object(native.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            await self.transport.set_multiple_values({1: True})
            sleep.assert_not_awaited()
            await self.transport.set_multiple_values({2: "scene"})
            sleep.assert_awaited_once()
            self.assertGreater(sleep.await_args.args[0], 0)

    async def test_rgb_and_pinned_eyes(self):
        lamp = self.entities["light"]
        await lamp.async_turn_on(rgb_color=(12, 129, 55), brightness=128)
        self.assertEqual(lamp.rgb_color, (12, 129, 55))
        self.assertEqual(lamp.brightness, 128)
        await self.entities["eyes"].async_select_option("Shooting")
        await self.entities["eye_level"].async_set_native_value(42)
        await lamp.async_kosmos_studio("keep_eyes", value=True)
        row = dict(single=0,mode=0,direction=0,speed=50,brightness=100,rgb="ff33aa",mode2=2)
        await lamp.async_kosmos_apply({"id":0,"records":[row]*4})
        self.assertIsNone(lamp.rgb_color)
        self.assertEqual(self.entities["eyes"].current_option, "Shooting")
        self.assertEqual(self.entities["eye_level"].native_value, 42)
        await self.entities["speed"].async_set_native_value(23)
        self.assertEqual(self.entities["speed"].native_value, 23)
        actual = self.sent[-1][105][1]
        self.assertEqual((actual[13],actual[22],actual[14],actual[23],actual[32]),(23,23,50,50,42))
        await lamp.async_turn_on(effect="Wing Deployment")
        self.assertFalse(self.entities["eyes"].available)
        with self.assertRaises(HomeAssistantError):
            await lamp.async_kosmos_studio("tune", value={"eyes":1})
        await lamp.async_turn_on(rgb_color=(100, 255, 0))
        self.assertEqual(self.entities["eye_level"].native_value,42)

    async def test_favorites_and_list_validation(self):
        lamp = self.entities["light"]
        design = {"palette":[["ff0000"]*3]*8}
        await lamp.async_kosmos_save("Sun", design)
        await lamp.async_kosmos_studio("favorite",name="Sun",value=True)
        self.assertEqual(lamp.effect_list[0],"Sun")
        self.assertFalse(self.sent)
        for name,seconds in [("Missing",5),("Sun",0),("Sun",86401)]:
            with self.assertRaises(HomeAssistantError):
                await lamp.async_kosmos_studio("save_playlist",name="Test",value={
                    "items":[{"name":name,"seconds":seconds}],"shuffle":False,"repeat":False})
        await lamp.async_kosmos_studio("save_playlist",name="Test",value={
            "items":[{"name":"Sun","seconds":5}],"shuffle":False,"repeat":False})
        self.assertEqual(self.entities["playlist"].options,["Test"])
        with self.assertRaises(HomeAssistantError):
            await lamp.async_kosmos_delete("Sun")
        await lamp.async_kosmos_studio("delete_playlist",name="Test")
        await lamp.async_kosmos_delete("Sun")
        self.assertEqual(self.hub.memory.studio.data["favorites"],[])
        self.assertFalse(self.sent)

    async def test_playlist_pause_end_and_late_callbacks(self):
        lamp, player = self.entities["light"],self.entities["player"]
        await lamp.async_kosmos_save("Sun",{"palette":[["ff0000"]*3]*8})
        await lamp.async_kosmos_studio("save_playlist",name="Demo",value={
            "items":[{"name":"Sun","seconds":10},{"name":"Wing Deployment","seconds":5}],
            "shuffle":False,"repeat":False})
        with patch("custom_components.kosmos_ble.studio.async_call_later",side_effect=lambda *_: MagicMock()) as later:
            await player.async_turn_on()
            self.assertTrue(player.is_on)
            self.assertEqual(lamp.effect,"Sun")
            self.assertEqual(later.call_args.args[1],10)
            stale = later.call_args.args[2]
            await self.entities["pause"].async_turn_on()
            await stale(None)
            self.assertEqual(lamp.effect,"Sun")
            await self.entities["pause"].async_turn_off()
            self.assertGreater(later.call_args.args[1], 0)
            await later.call_args.args[2](None)
            self.assertEqual(lamp.effect,"Wing Deployment")
            self.assertEqual(later.call_args.args[1],5)
            await later.call_args.args[2](None)
            self.assertFalse(player.is_on)
            for stop in ["manual","switch","off","lost"]:
                await player.async_turn_on()
                callback = later.call_args.args[2]
                if stop == "manual":
                    await lamp.async_turn_on(effect="Red and Blue Wings")
                elif stop == "switch":
                    await player.async_turn_off()
                elif stop == "off":
                    await lamp.async_turn_off()
                else:
                    self.transport._invalidate(self.transport._lost)
                count = len(self.sent)
                await callback(None)
                self.assertEqual(len(self.sent),count)
                self.assertFalse(player.is_on)

    async def test_repeat_shuffle_and_music(self):
        lamp = self.entities["light"]
        await lamp.async_kosmos_studio("save_playlist",name="Random",value={
            "items":[{"name":x,"seconds":15} for x in lamp.effect_list[:3]],
            "shuffle":True,"repeat":True})
        with patch("custom_components.kosmos_ble.studio.async_call_later",side_effect=lambda *_: MagicMock()) as later:
            await lamp.async_kosmos_studio("start")
            seen = [lamp.effect]
            for _ in range(3):
                await later.call_args.args[2](None)
                seen.append(lamp.effect)
            self.assertEqual(len(set(seen[:3])),3)
            self.assertNotEqual(seen[-1],seen[-2])
            await lamp.async_kosmos_studio("music",value={"pattern":4,"sensitivity":71})
            self.assertEqual(self.hub.values[102],4)
            self.assertEqual(self.hub.values[108],71)
            self.assertFalse(self.entities["player"].is_on)
            await lamp.async_turn_on(effect="Wing Deployment")
            self.assertEqual(self.hub.values[2],"scene")

    async def test_studio_schema_and_reconnect(self):
        from custom_components.kosmos_ble import editor
        hass = MagicMock()
        editor.register(hass)
        schemas = {c.args[1]:c.args[3] for c in hass.services.async_register.call_args_list}
        for data in [dict(action="favorite", name="Test", value=True),
                     dict(action="start"),dict(action="tune", value={"eyes":1})]:
            schemas["studio"]({"entity_id":"light.model",**data})
        lamp = self.entities["light"]
        await lamp.async_turn_on(rgb_color=(1,2,3))
        self.hub.values.clear()
        self.transport.report({1:(1,b"\x01")})
        self.assertIsNone(lamp.extra_state_attributes["kosmos_active"])
        await lamp.async_turn_on(brightness=99)
        self.assertNotIn(105,self.sent[-1])
        await lamp.async_kosmos_studio("restore")
        self.assertEqual(lamp.rgb_color,(1,2,3))
        self.assertEqual(lamp.brightness,99)

    async def test_initial_refresh(self):
        from custom_components.kosmos_ble import native
        client = AsyncMock()
        client.services = MagicMock()
        session = AsyncMock()
        session.write_points.return_value = b"token"
        session.receive.side_effect = [(0x8006, 0, b""), (0x27, 0, b"token\x00")]
        def end(*args, **kwargs):
            kwargs["disconnected_callback"](client)
            return client
        with patch.object(native.bluetooth, "async_ble_device_from_address", return_value=object()), \
             patch.object(native, "establish_connection", new=AsyncMock(side_effect=end)), \
             patch.object(native, "validate_services", return_value=True), \
             patch.object(native, "Session", return_value=session):
            await self.transport._connect()
        self.assertEqual(session.receive.await_count, 2)
        session.write_points.assert_awaited_once_with({109: (1, b"\x01")})
        self.assertFalse(self.transport.is_connected)
        self.transport.report({1: (1, b"\x00")})
        self.assertFalse(self.entities["light"].assumed_state)

    async def test_editor(self):
        lamp = self.entities["light"]
        row = dict(single=0, mode=0, mode2=0, speed=50, direction=0, brightness=100, rgb="#ff0000")
        design = dict(id=0, records=[row]*4)
        await lamp.async_kosmos_save("Red", design)
        self.assertIn("Red", lamp.effect_list)
        self.assertFalse(self.sent)
        await lamp.async_turn_on(effect="Red")
        self.assertEqual(len(self.sent[-2][105][1]), 37)
        self.assertEqual(self.sent[-1], {2: (4, b"\x02")})
        self.assertEqual(lamp.effect, "Red")
        await lamp.async_kosmos_cycle(["Red"])
        self.assertEqual(self.sent[-2][106][1][0], 1)
        self.assertIn(110, self.sent[-1])
        await lamp.async_kosmos_apply({"palette": [["00ff00"] * 3]*8})
        self.assertEqual(self.sent[-1][103][1], bytes.fromhex("00ff00"*24))
        await lamp.async_kosmos_delete("Red")
        self.assertNotIn("Red", lamp.effect_list)
        before = len(self.sent)
        with self.assertRaises(HomeAssistantError):
            await lamp.async_kosmos_apply(dict(id=0, records=[dict(row, mode2=32)]*4))
        self.assertEqual(len(self.sent), before)

    async def test_master_and_delayed_resume(self):
        lamp = self.entities["light"]
        records = [dict(single=0, mode=0, direction=0, speed=60, brightness=b, rgb="123abc", mode2=3)
                   for b in (100, 80, 40, 20)]
        await lamp.async_kosmos_apply(dict(id=0, records=records))
        original = self.sent[-2][105][1]
        await lamp.async_turn_on(brightness=128)
        expected = bytearray(original)
        expected[14], expected[23] = 40, 20
        self.assertEqual(self.sent[-1][105][1], expected)
        self.assertEqual(lamp.extra_state_attributes["kosmos_scene"], original.hex())
        await lamp.async_turn_on(brightness=255)
        self.assertEqual(self.sent[-1][105][1], original)
        await lamp.async_turn_off()
        self.sent.clear()
        with patch.object(light, "async_call_later") as timer:
            await lamp.async_turn_on()
            self.assertEqual(timer.call_args.args[1], 10)
            await lamp.async_turn_on(brightness=64)
            self.assertEqual(self.sent, [{1: (1,b"\x01")}])
            await timer.call_args.args[2](None)
        expected[14], expected[23] = 20, 10
        self.assertEqual(self.sent[-2][105][1], expected)
        self.assertEqual(lamp.brightness, 64)
        self.assertIsNone(self.hub.memory.pending)

    async def test_remote_power_edge(self):
        lamp = self.entities["light"]
        await lamp.async_turn_on(effect="Wing Deployment")
        self.sent.clear()
        with patch.object(light, "async_call_later") as timer, patch.object(lamp, "async_write_ha_state"):
            for power in (1, 0, 1, 1):
                self.transport.report({1: (1, bytes([power]))})
                lamp._handle_coordinator_update()
                if not power:
                    timer.assert_not_called()
            timer.assert_called_once()
            self.assertFalse(self.sent)
            await timer.call_args.args[2](None)
            self.assertEqual(self.sent, [{104: (2, (21).to_bytes(4, "big"))}])

    async def test_resume_cancelled(self):
        lamp = self.entities["light"]
        await lamp.async_turn_on(effect="Wing Deployment")
        for power_off in [True, False]:
            await lamp.async_turn_off()
            with patch.object(light, "async_call_later") as timer:
                await lamp.async_turn_on()
                if power_off:
                    await lamp.async_turn_off()
                else:
                    await lamp.async_turn_on(effect="Red and Blue Wings")
                timer.return_value.assert_called_once()
                count = len(self.sent)
                await timer.call_args.args[2](None)
                self.assertEqual(len(self.sent), count)

    async def test_cycle_master_and_memory(self):
        lamp = self.entities["light"]
        for n in (30, 70):
            row = dict(single=1, mode=0, direction=0, speed=60, brightness=n, rgb="abcdef", mode2=1)
            await lamp.async_kosmos_save(str(n), dict(id=0,records=[row]*4))
        await lamp.async_kosmos_cycle(["30","70"])
        await lamp.async_turn_on(brightness=128)
        raw = self.sent[-1][106][1]
        self.assertEqual(raw[:37][5::9], bytes([30, 15, 15, 30]))
        self.assertEqual(raw[37:][5::9], bytes([70, 35, 35, 70]))
        self.assertEqual(lamp.extra_state_attributes["kosmos_cycle"], ["30", "70"])
        self.hub.memory.store.async_load.return_value = self.hub.memory.store.async_save.call_args.args[0]
        await self.hub.memory.load()
        self.assertEqual(self.hub.memory.last.master,128)
        await lamp.async_turn_on(brightness=255)
        raw = self.sent[-1][106][1]
        self.assertEqual((raw[14],raw[51]), (30,70))

    async def test_named_effects(self):
        lamp = self.entities["light"]
        self.assertEqual(len(lamp.effect_list), 4)
        for key, name in enumerate(lamp.effect_list, 21):
            await lamp.async_turn_on(effect=name)
            self.assertEqual(self.sent[-1], {104: (2, key.to_bytes(4, "big"))})
            self.assertEqual(lamp.effect, name)
        self.transport.report({104: (2, (42).to_bytes(4, "big"))})
        self.assertIsNone(lamp.effect)
        with self.assertRaises(HomeAssistantError):
            await lamp.async_turn_on(effect="unknown")

    async def test_invalid_and_offline(self):
        e = self.entities
        for n in (-1,3.5,101):
            with self.assertRaises(ValueError):
                await e["preset"].async_set_native_value(n)
        self.transport.report({104:(4,b"\x01")})
        self.assertFalse(e["preset"].available)
        self.assertTrue(e["light"].available)
        with self.assertRaises(HomeAssistantError):
            await e["preset"].async_set_native_value(24)
        self.transport.report({104:(2,bytes.fromhex("00000018"))})
        self.assertEqual(e["preset"].native_value,24)
        self.assertTrue(e["preset"].available)
        self.transport.is_connected = False
        with self.assertRaises(HomeAssistantError):
            await e["light"].async_turn_on()
        self.assertFalse(self.sent)

    async def test_previous_report_during_grace(self):
        from custom_components.kosmos_ble import native
        async def late_report(delay):
            self.transport.report({1: (1, b"\x00")})
        with patch.object(native, "REPORT_GRACE", 0.4), \
             patch.object(native.asyncio, "sleep", side_effect=late_report):
            await self.transport.set_multiple_values({1: False})
            await self.entities["light"].async_turn_on()
        self.assertTrue(self.entities["light"].is_on)
        self.assertIn(1, self.hub.assumed)

    async def test_report_wins_over_ack(self):
        original = self.session.write_points
        async def send(payload):
            self.transport.report({1:(1,b"\x00")})
            return await original(payload)
        self.session.write_points = send
        await self.entities["light"].async_turn_on()
        self.assertFalse(self.entities["light"].is_on)
        self.assertNotIn(1,self.hub.assumed)

    async def test_sidebar_lifecycle(self):
        from custom_components.kosmos_ble import panel
        hass = MagicMock()
        hass.config.components = {"frontend"}
        hass.data = {}
        hass.http.async_register_static_paths = AsyncMock()
        hass.async_add_executor_job = AsyncMock(side_effect=lambda fn: fn())
        unload = []
        from homeassistant.components import frontend
        from pathlib import Path

        for n in ("a", "b"):
            await panel.register(hass, SimpleNamespace(entry_id=n, async_on_unload=unload.append))
        self.assertTrue(frontend.async_panel_exists(hass, panel.PATH))
        hass.http.async_register_static_paths.assert_awaited_once()
        asset, previews = hass.http.async_register_static_paths.await_args.args[0]
        self.assertEqual(asset.url_path, panel.URL)
        self.assertTrue(Path(asset.path).is_file())
        unload[0]()
        self.assertTrue(frontend.async_panel_exists(hass, panel.PATH))
        unload[1]()
        self.assertFalse(frontend.async_panel_exists(hass, panel.PATH))
