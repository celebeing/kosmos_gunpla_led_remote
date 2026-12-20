"""Last acknowledged playback, independent of the live BLE connection."""
from dataclasses import asdict, dataclass, replace

from homeassistant.helpers.storage import Store

from .profile import DOMAIN
from .studio import Studio

DEFAULT_STARTUP_SECONDS = 10


@dataclass(frozen=True)
class Playback:
    field: int = 0
    source: str | int | None = None
    name: str | None = None
    master: int | None = None
    sensitivity: int | None = None
    paused: bool = False

    def choose(self, field, source, name=None):
        return Playback(field, source, name, self.master, self.sensitivity)

    def adjusted(self):
        """Scale only the two wings. Preserve the unused line and eyes byte-for-byte."""
        if self.field not in (105, 106) or self.master in (None, 255):
            return self.source
        raw = bytearray.fromhex(self.source)
        if not raw or len(raw) % 37 or len(raw) > 111:
            raise ValueError("Invalid K-SF scene length")
        for start in range(0, len(raw), 37):
            # One ID byte, nine bytes per record, brightness at offset four.
            for record in (1, 2):
                i = start + 1 + record * 9 + 4
                if raw[i]:
                    raw[i] = max(1, (raw[i] * self.master + 127) // 255)
        return raw.hex()

    def control(self, key, value):
        if key == 104 and value not in (41, 42):
            return self.choose(key, value)
        if key == 102:
            return self.choose(key, value)
        if key == 2:
            return self.choose(key, value)
        if key == 108:
            return replace(self, sensitivity=value)
        if key == 107:
            return replace(self, paused=value)
        if key == 110 and not value and self.field == 106:
            return self.choose(0, None)
        return self


class Memory:
    def __init__(self, hass, entry_id):
        self.store = Store(hass, 1, f"{DOMAIN}.playback.{entry_id}")
        self.studio = Studio(hass, entry_id)
        self.start_until = None
        self.last = Playback()
        self.pending = None

    def cancel(self, *, playlist=False):
        self.start_until = None
        if not playlist:
            self.studio.player.stop()
        if self.pending is not None:
            self.pending()
            self.pending = None

    async def load(self):
        await self.studio.load()
        self.last = Playback(**(await self.store.async_load() or {}))

    async def remember(self, state):
        if state != self.last:
            await self.store.async_save(asdict(state))
            self.last = state
