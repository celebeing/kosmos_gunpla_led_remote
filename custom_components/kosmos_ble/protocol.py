"""Authenticated local Tuya BLE v4 session for an already provisioned light."""
import asyncio
import hashlib
import os
import struct
import time
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

WRITE = "00000001-0000-1001-8001-00805f9b07d0"
NOTIFY = "00000002-0000-1001-8001-00805f9b07d0"


def crc16(data):
    crc = 65535
    for b in data:
        crc ^= b
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return crc


def varint(n):
    if not 0 <= n < 1 << 28:
        raise ValueError("Invalid fragment size")
    return bytes([n]) if n < 128 else bytes([128 | (n & 127)]) + varint(n >> 7)


def number(data, pos):
    n = 0
    for shift in range(0, 28, 7):
        if pos >= len(data):
            break
        b = data[pos]
        pos += 1
        n |= (b & 127) << shift
        if b < 128:
            return n, pos
    raise ValueError("Malformed fragment header")


def fragments(blob, size=20):
    index = 0
    while blob:
        header = varint(index)
        if not index:
            header += varint(len(blob)) + b'\x40'
        room = size - len(header)
        if room < 1:
            raise ValueError("Invalid MTU")
        yield header + blob[:room]
        blob = blob[room:]
        index += 1


class Receiver:
    def __init__(self):
        self.index = 0
        self.buffer = bytearray()

    def feed(self, chunk):
        index, pos = number(chunk, 0)
        if index == 0:
            self.length, pos = number(chunk, pos)
            if not 33 <= self.length <= 65569 or pos >= len(chunk) or chunk[pos] >> 4 != 4:
                raise ValueError("Unexpected Tuya BLE version or frame size")
            pos += 1
            self.index = 0
            self.buffer.clear()
        if self.index != index or pos >= len(chunk):
            raise ValueError("Out of order fragment")
        self.index += 1
        self.buffer.extend(chunk[pos:])
        if len(self.buffer) > self.length:
            raise ValueError("Excess frame data")
        if len(self.buffer) == self.length:
            self.index = 0
            return bytes(self.buffer)


def pack_frame(key, flag, sn, ack, cmd, payload):
    raw = struct.pack(">IIHH", sn, ack, cmd, len(payload)) + payload
    raw += struct.pack(">H", crc16(raw))
    raw += bytes(-len(raw) % 16)
    iv = os.urandom(16)
    enc = Cipher(algorithms.AES(key), modes.CBC(iv)).encryptor()
    return bytes([flag]) + iv + enc.update(raw) + enc.finalize()


def unpack_frame(key, blob):
    dec = Cipher(algorithms.AES(key), modes.CBC(blob[1:17])).decryptor()
    raw = dec.update(blob[17:]) + dec.finalize()
    sn, ack, cmd, size = struct.unpack_from(">IIHH", raw)
    end = 12 + size
    if end + 2 > len(raw) or crc16(raw[:end]) != int.from_bytes(raw[end:end+2], "big"):
        raise ValueError("Invalid Tuya frame checksum")
    return sn, ack, cmd, raw[12:end]


def points(data, width=2):
    result = {}
    while data:
        if len(data) < 2+width:
            raise ValueError("Truncated DP header")
        dp, kind = data[:2]
        size = int.from_bytes(data[2:2+width], "big")
        start = 2+width
        if start+size > len(data):
            raise ValueError("Truncated DP")
        result[dp] = (kind, data[start:start+size])
        data = data[start+size:]
    return result


class Session:
    def __init__(self, credentials, write, report, trace=None):
        self.write = write
        self.report = report
        self.trace = trace or (lambda *args: None)
        self.login = credentials["local_key"].encode("ascii")[:6]
        self.identity = credentials["uuid"].encode("ascii")
        self.virtual = credentials["device_id"].encode("ascii")
        if len(self.login) != 6 or len(self.identity) != 16 or len(self.virtual) not in (16,22):
            raise ValueError("Unexpected credential format")
        self.keys = {4: hashlib.md5(self.login).digest()}
        self.sn = 0
        self.dp_sequence = 0
        self.send_lock = asyncio.Lock()
        self.rx = Receiver()
        self.queue = asyncio.Queue(128)

    def notify(self, handle, data):
        self.queue.put_nowait(bytes(data))

    async def send(self, cmd, data=b"", ack=0):
        async with self.send_lock:
            return await self._send(cmd, data, ack)

    async def _send(self, cmd, data, ack):
        self.sn += 1
        flag = 4 if cmd == 0 else 5
        blob = pack_frame(self.keys[flag], flag, self.sn, ack, cmd, data)
        for frag in fragments(blob, 128):
            await self.write(frag)
        return self.sn

    async def receive(self):
        while True:
            frame = self.rx.feed(await self.queue.get())
            if frame:
                break
        if frame[0] not in self.keys:
            raise ValueError("Unsupported security mode")
        sn, ack, cmd, data = unpack_frame(self.keys[frame[0]], frame)
        self.trace("received", hex(cmd), "length", len(data))
        if cmd in (0x8006, 0x8007):
            offset = 7
            if cmd == 0x8007:
                offset += 14 if data[7] == 0 else 5
            values = points(data[offset:])
            self.report(values)
            if not data[5] & 0x80:
                await self.send(cmd, data[:7]+b"\x00", sn)
        elif cmd == 0x8011:
            await self.send(cmd, str(time.time_ns() // 1000000).encode() + struct.pack(">h", time.localtime().tm_gmtoff // 36), sn)
        elif cmd == 3:
            self.trace("status result",data.hex())
        elif cmd == 0x8001:
            self.report(points(data, 1))
            await self.send(cmd, b"\x00", sn)
        return cmd, ack, data

    async def request(self, cmd, data):
        sn = await self.send(cmd, data)

        async def response():
            while True:
                code, ack, reply = await self.receive()
                if code == cmd and ack == sn:
                    return reply

        return await asyncio.wait_for(response(), 8)

    async def connect(self):
        info = await self.request(0, struct.pack(">H", 128))
        if len(info) < 12 or info[2] != 4 or info[5] != 1:
            raise ValueError("Expected an already bound v4 device")
        self.version = tuple(info[2:4])
        self.trace("virtual ID matches",self.virtual in info,"features",hex(info[4]))
        self.trace("protocol", self.version, "bound", bool(info[5]))
        self.keys[5] = hashlib.md5(self.login+info[6:12]).digest()
        status = await self.request(1, (self.identity+self.login+self.virtual).ljust(44,b"\x00"))
        if status not in (b"\x00", b"\x02"):
            raise ValueError("Device rejected session")
        self.trace("session authorized")
        # Drain the login exchange, including the controller's time request,
        # before any DP writes. An early refresh can block the time reply.
        if await self.request(3, b"") != b"\x00":
            raise RuntimeError("Initial status query rejected")

    def next_dp_header(self):
        return struct.pack(">BI", 0, self.dp_sequence + 1)

    async def write_points(self, values):
        header = self.next_dp_header()
        self.dp_sequence += 1
        entries = bytearray()
        for dp, (kind, raw) in values.items():
            entries.extend(struct.pack(">BBH", dp, kind, len(raw)))
            entries.extend(raw)
        await self.send(0x27, header + entries)
        return header
