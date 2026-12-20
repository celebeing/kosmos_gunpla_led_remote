"""Model-specific validation and conversions. No default write addresses."""
from dataclasses import dataclass

DOMAIN = "kosmos_ble"
NAME = "KOSMOS Strike Freedom"
SERVICE = "0000fd50-0000-1000-8000-00805f9b34fb"
WRITE = "00000001-0000-1001-8001-00805f9b07d0"
NOTIFY = "00000002-0000-1001-8001-00805f9b07d0"


def matches(info):
    return info.name == "kosmo" and SERVICE in info.service_data and info.connectable


def validate_services(services):
    service = services.get_service(SERVICE)
    if service is None:
        return False
    props = {c.uuid.lower(): set(c.properties) for c in service.characteristics}
    return bool(props.get(WRITE, set()) & {"write", "write-without-response"}) and (
        "notify" in props.get(NOTIFY, set())
    )


@dataclass(frozen=True)
class Profile:
    power: int
    brightness: int | None = None
    low: int = 1
    high: int = 255
    scene: int | None = None
    presets: tuple[int, ...] = ()

    def __post_init__(self):
        ids = [self.power] + [n for n in (self.brightness, self.scene) if n is not None]
        if len(set(ids)) != len(ids) or any(type(n) is not int or not 1 <= n <= 255 for n in ids):
            raise ValueError("Invalid or overlapping datapoints")
        if not 0 <= self.low < self.high <= 2**31 - 1:
            raise ValueError("Invalid brightness range")
        if self.scene is not None:
            if len(set(self.presets)) != 6 or any(type(n) is not int or not 0 <= n <= 255 for n in self.presets) or len(self.presets) != 6:
                raise ValueError("Expected six distinct enum values")
        elif self.presets:
            raise ValueError("Missing scene datapoint")

    @property
    def types(self):
        result = {self.power: "DT_BOOL"}
        if self.brightness is not None:
            result[self.brightness] = "DT_VALUE"
        if self.scene is not None:
            result[self.scene] = "DT_ENUM"
        return result

    @property
    def effects(self):
        return {f"Preset {i}": value for i, value in enumerate(self.presets, 1)}

    def encode(self, on, brightness=None, effect=None):
        if not on or brightness == 0:
            return {self.power: False}
        result = {self.power: True}
        if brightness is not None:
            if self.brightness is None or not 1 <= brightness <= 255:
                raise ValueError("Unsupported brightness")
            result[self.brightness] = self.low + round((brightness-1)*(self.high-self.low)/254)
        if effect is not None:
            if effect not in self.effects:
                raise ValueError("Unknown preset")
            result[self.scene] = self.effects[effect]
        return result

    def decode_brightness(self, value):
        if value is None or not self.low <= value <= self.high:
            return None
        return 1 + round((value-self.low)*254/(self.high-self.low))
