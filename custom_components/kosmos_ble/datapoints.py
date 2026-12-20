"""K-SF product nfosurgg v1.0.0. Numbers are raw wire units."""
from dataclasses import dataclass
from itertools import zip_longest
import re

RAW, BOOL, VALUE, ENUM = (0, 1, 2, 4)
PRESETS = {
    "Wing Deployment": 21,
    "Red and Blue Wings": 22,
    "Blue-Green Gradient": 23,
    "Red-Purple Gradient": 24,
}
MODES = ("white", "colour", "scene", "music")


def rgb_bytes(color):
    if not isinstance(color, str) or not re.fullmatch(r"#?[0-9A-Fa-f]{6}", color):
        raise ValueError("Expected RRGGBB")
    return bytes.fromhex(color.lstrip("#"))


def encode_palette(rows):
    if not isinstance(rows, list) or len(rows) != 8 or any(
            not isinstance(row, list) or len(row) != 3 for row in rows):
        raise ValueError("Expected eight rows of three RGB colors")
    return b"".join(rgb_bytes(color) for row in rows for color in row)


DIY_FIELDS = ("single", "mode", "direction", "speed", "brightness", "rgb", "mode2")


def _byte(n):
    if type(n) is not int or not 0 <= n <= 255:
        raise ValueError("Expected an unsigned byte")
    return bytes([n])


def encode_diy(scene):
    if set(scene) != {"id", "records"} or not isinstance(scene["records"], list) or len(scene["records"]) != 4:
        raise ValueError("Expected a K-SF scene ID and four records")
    raw = bytearray(_byte(scene["id"]))
    for record in scene["records"]:
        if not isinstance(record, dict) or set(record) != set(DIY_FIELDS):
            raise ValueError(f"Expected DIY fields: {DIY_FIELDS}")
        for key in DIY_FIELDS:
            raw.extend(rgb_bytes(record[key]) if key == "rgb" else _byte(record[key]))
    return bytes(raw)


def unpack_panel(dp, raw):
    if dp == 103 and len(raw) == 72:
        return [[raw[i:i+3].hex() for i in range(base, base+9, 3)] for base in range(0, 72, 9)]
    if dp == 105 and len(raw) == 37:
        records = []
        for i in range(1, 37, 9):
            values = (*raw[i:i+5], raw[i+5:i+8].hex(), raw[i+8])
            records.append(dict(zip(DIY_FIELDS, values, strict=True)))
        return {"id": raw[0], "records": records}
    return None


@dataclass(frozen=True)
class Field:
    id: int
    code: str
    alias: str
    kind: int
    low: int = 0
    high: int = 0
    scale: int = 0

    @property
    def allowed(self):
        if self.kind == BOOL:
            return "on|off"
        if self.kind == ENUM:
            return "|".join(MODES)
        if self.kind == RAW:
            return "hex (1..128 bytes)"
        return f"{self.low}..{self.high}"

    def encode(self, value):
        if self.kind == BOOL:
            if type(value) is bool:
                return bytes([value])
            if value in ("on", "off"):
                return bytes([value == "on"])
        elif self.kind == ENUM:
            if value in MODES:
                return bytes([MODES.index(value)])
        elif self.kind == VALUE:
            if isinstance(value, str) and value.isascii() and value.isdecimal():
                value = int(value)
            if type(value) is int and self.low <= value <= self.high:
                return value.to_bytes(4, "big", signed=True)
        elif self.id == 103 and isinstance(value, list):
            return encode_palette(value)
        elif self.id == 105 and isinstance(value, dict):
            return encode_diy(value)
        elif self.kind == RAW and isinstance(value, str):
            try:
                raw = bytes.fromhex(value)
            except ValueError:
                raw = b""
            if 1 <= len(raw) <= 128:
                return raw
        raise ValueError(f"{self.alias}: expected {self.allowed}")

    def decode(self, raw):
        if self.kind == BOOL and raw in (b"\x00", b"\x01"):
            return bool(raw[0])
        if self.kind == ENUM and len(raw) == 1 and raw[0] < len(MODES):
            return MODES[raw[0]]
        if self.kind == VALUE and len(raw) == 4:
            n = int.from_bytes(raw, "big", signed=True)
            if self.low <= n <= self.high:
                return n
        if self.kind == RAW and 1 <= len(raw) <= 128:
            return raw.hex()
        raise ValueError(f"Unexpected {self.code} payload")


FIELDS = (
    Field(1, "switch_led", "power", BOOL),
    Field(2, "work_mode", "mode", ENUM),
    Field(3, "bright_value", "brightness", VALUE, 10, 1000),
    Field(51, "dreamlight_scene_mode", "dream", RAW),
    Field(52, "dreamlightmic_music_data", "music-data", RAW),
    Field(101, "product_type", "product", VALUE, 0, 20, 1),
    Field(102, "mic_music", "music", VALUE, 0, 10, 1),
    Field(103, "static_type", "static", RAW),
    Field(104, "yushe_mode", "preset", VALUE, 0, 100, 1),
    Field(105, "diy_data", "diy", RAW),
    Field(106, "all_jinjie", "diy-total", RAW),
    Field(107, "pause_data", "pause", BOOL),
    Field(108, "music_sense", "sensitivity", VALUE, 1, 100, 1),
    Field(109, "datapointrf_refresh", "refresh", BOOL),
    Field(110, "auto_run", "auto", BOOL),
)
BY_ID = {f.id: f for f in FIELDS}
BY_NAME = {name: f for f in FIELDS for name in (str(f.id), f.code, f.alias)}


def lookup(name):
    try:
        return BY_NAME[str(name)]
    except KeyError:
        raise ValueError(f"Unknown DP {name}") from None


def encode_fields(items):
    result = {}
    for name, value in items:
        field = lookup(name)
        if field.id in result:
            raise ValueError(f"Duplicate DP {field.id}")
        result[field.id] = (field.kind, field.encode(value))
    return result


def describe(dp, kind, raw):
    field = BY_ID.get(dp)
    result = dict(dp=dp, kind=kind, hex=raw.hex())
    if field:
        result["name"] = field.alias
        if kind == field.kind:
            try:
                result["value"] = field.decode(raw)
                panel = unpack_panel(dp, raw)
                if panel is not None:
                    result["panel"] = panel
                return result
            except ValueError:
                pass
    result["unrecognized"] = True
    return result


def replay(record):
    field = BY_ID.get(record.get("dp"))
    if not field or record.get("kind") != field.kind:
        raise ValueError("Record does not match K-SF schema")
    raw = bytes.fromhex(record["hex"])
    field.decode(raw)
    return {field.id: (field.kind, raw)}


def differences(a, b):
    return [(i, x, y) for i, (x, y) in enumerate(zip_longest(a, b)) if x != y]
