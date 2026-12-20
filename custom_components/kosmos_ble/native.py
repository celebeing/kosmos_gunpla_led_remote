"""One authenticated session per config entry, using HA's connectable proxies."""
import asyncio
import json
import logging
from pathlib import Path
import time

from bleak.exc import BleakError
from bleak_retry_connector import BleakClientWithServiceCache, establish_connection
from homeassistant.components import bluetooth
from homeassistant.exceptions import HomeAssistantError

from .datapoints import BY_ID, encode_fields
from .profile import NAME, validate_services
from .protocol import NOTIFY, WRITE, Session

_LOGGER = logging.getLogger(__name__)
GATT_TIMEOUT = 5
ACK_TIMEOUT = 8
REPORT_GRACE = 0.4
KINDS = ("DT_RAW", "DT_BOOL", "DT_VALUE", "DT_STRING", "DT_ENUM", "DT_BITMAP")


def load_credentials(path, address):
    file = Path(path)
    if not file.exists():
        return None
    data = json.loads(file.read_text())
    if (data["mac"].upper() != address or len(data["local_key"]) != 16
            or data.get("product_id", "nfosurgg") != "nfosurgg"):
        raise ValueError("Check KOSMOS device address and local credentials")
    return {k: data[k] for k in ("local_key", "uuid", "device_id")}


class Native:
    def __init__(self, hub, credentials):
        self.hub = hub
        self.credentials = credentials
        self.is_connected = False
        self.session = None
        self.pending = None
        self._tx = asyncio.Lock()
        self._lost = asyncio.Event()
        self._ready_at = 0.0

    def _invalidate(self, lost):
        lost.set()
        if lost is not self._lost or not self.is_connected:
            return
        self.is_connected = False
        if self.pending and not self.pending.done():
            # Disconnect can precede a write exception, leaving no waiter.
            self.pending.set_result(None)
        self.hub.memory.cancel()
        self.hub.async_update_listeners()

    async def _write_chunk(self, client, lost, chunk, stage):
        if lost.is_set():
            raise ConnectionError("KOSMOS disconnected")
        try:
            async with asyncio.timeout(GATT_TIMEOUT):
                await client.write_gatt_char(WRITE, chunk, response=True)
        except (TimeoutError, BleakError, OSError) as exc:
            _LOGGER.warning("KOSMOS GATT write failed during %s (%s)", stage, type(exc).__name__)
            self._invalidate(lost)
            raise ConnectionError("KOSMOS GATT write failed") from exc

    async def _ready(self, session):
        # Allow reports and their mandatory responses to follow the DP ACK.
        delay = self._ready_at - time.monotonic()
        if delay > 0:
            await asyncio.sleep(delay)
        if not self.is_connected or session is not self.session:
            raise HomeAssistantError("KOSMOS disconnected")

    def report(self, values):
        for dp, (kind, raw) in values.items():
            field = BY_ID.get(dp)
            if field is None:
                continue
            self.hub.assumed.discard(dp)
            self.hub.timestamps[dp] = time.monotonic_ns()
            try:
                if field.kind != kind:
                    raise ValueError("Unexpected type")
                self.hub.values[dp] = field.decode(raw)
                self.hub.types[dp] = KINDS[kind]
            except ValueError:
                self.hub.types[dp] = "INVALID"
                self.hub.values.pop(dp, None)
        if 1 in values and self.hub.values.get(1) is False:
            self.hub.memory.cancel()
        self.hub.async_update_listeners()

    async def run(self):
        self.retry_delay = 5
        while True:
            try:
                await self._connect()
            except Exception as exc:
                _LOGGER.warning("KOSMOS session ended (%s), reconnect in %s s",
                                type(exc).__name__, self.retry_delay)
            await asyncio.sleep(self.retry_delay)
            self.retry_delay = min(self.retry_delay * 2, 120)

    async def _connect(self):
        hub = self.hub
        device = bluetooth.async_ble_device_from_address(hub.hass, hub.address, True)
        if device is None:
            raise ConnectionError("Controller not advertised")
        lost = self._lost = asyncio.Event()
        reader = None
        client = await establish_connection(
            BleakClientWithServiceCache, device, NAME, max_attempts=2,
            disconnected_callback=lambda _: self._invalidate(lost))
        try:
            if not validate_services(client.services):
                raise ValueError("Wrong service layout")
            hub.gatt = True

            async def write(chunk):
                stage = "startup"
                if reader is not None:
                    stage = "protocol reply" if asyncio.current_task() is reader else "command"
                await self._write_chunk(client, lost, chunk, stage)

            session = Session(self.credentials, write, self.report)
            await client.start_notify(NOTIFY, session.notify)
            await asyncio.sleep(0.35)
            await session.connect()
            # A status query alone does not produce a power report. Wait for
            # the refresh ACK before exposing a writable session to HA.
            header = await session.write_points(encode_fields([(109, True)]))
            async with asyncio.timeout(ACK_TIMEOUT):
                while True:
                    cmd, _, payload = await session.receive()
                    if cmd == 0x27:
                        if payload != header + b"\x00":
                            raise ConnectionError("Startup refresh rejected")
                        break
            if lost.is_set():
                return
            self.retry_delay = 1
            self._ready_at = time.monotonic() + REPORT_GRACE
            self.session = session
            self.is_connected = True
            hub.async_update_listeners()
            reader = asyncio.create_task(self._read(session))
            reader.add_done_callback(lambda _: self._invalidate(lost))
            await lost.wait()
            if reader.done():
                reader.result()
        finally:
            self._invalidate(lost)
            self.session = None
            hub.memory.cancel()
            hub.assumed.clear()
            hub.types.clear()
            hub.values.clear()
            hub.timestamps.clear()
            hub.async_update_listeners()
            if reader is not None:
                reader.cancel()
                await asyncio.gather(reader, return_exceptions=True)
            await client.disconnect()

    async def _read(self, session):
        # A report can require a GATT response. Never cancel it on an idle timer.
        while True:
            cmd, ack, payload = await session.receive()
            if (cmd == 0x27 and self.pending and not self.pending.done()
                    and payload[:5] == self._expected):
                self.pending.set_result((ack, payload))

    async def update(self):
        session = self.session
        async with self._tx:
            await self._ready(session)
            await session.send(3)

    async def set_multiple_values(self, changes):
        session = self.session
        async with self._tx:
            await self._ready(session)
            payload = encode_fields(changes.items())
            before = self.hub.timestamps.copy()
            lost = self._lost
            self._expected = session.next_dp_header()
            self.pending = asyncio.get_running_loop().create_future()
            try:
                header = await session.write_points(payload)
                async with asyncio.timeout(ACK_TIMEOUT):
                    result = await self.pending
                if result is None or lost.is_set():
                    raise ConnectionError("KOSMOS disconnected")
                self._ready_at = time.monotonic() + REPORT_GRACE
                if result[1] != header + b"\x00":
                    raise HomeAssistantError("KOSMOS command not acknowledged")
            except TimeoutError:
                _LOGGER.warning("KOSMOS DP acknowledgement timeout (DPs %s)", list(payload))
                self._invalidate(lost)
                raise
            except (ConnectionError, asyncio.CancelledError):
                self._invalidate(lost)
                raise
            finally:
                self.pending = None
            # Reports received during the grace period belong to older writes.
            # Only reports concurrent with this command override its ACK.
            for key, value in changes.items():
                if key != 109 and self.hub.timestamps.get(key) == before.get(key):
                    self.hub.values[key] = value
                    self.hub.assumed.add(key)
            self.hub.async_update_listeners()
