"""Offline checks with synthetic messages and keys."""
import importlib.util
from pathlib import Path
import unittest

spec = importlib.util.spec_from_file_location("protocol", Path(__file__).resolve().parents[1] / "custom_components/kosmos_ble/protocol.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class ProtocolTests(unittest.TestCase):
    def test_crc(self):
        self.assertEqual(p.crc16(b"123456789"), 0x4b37)

    def test_roundtrip(self):
        rx = p.Receiver()
        key = bytes(16)
        for payload in (b"", bytes(7), bytes(range(255)), bytes(3000)):
            frame = p.pack_frame(key, 5, 1, 0, 3, payload)
            chunks = list(p.fragments(frame))
            for chunk in chunks[:-1]:
                self.assertLessEqual(len(chunk), 20)
                self.assertIsNone(rx.feed(chunk))
            self.assertEqual(p.unpack_frame(key,rx.feed(chunks[-1])), (1,0,3,payload))

    def test_truncated(self):
        for raw in [b"\x01", b"\x01\x01\x00\x02\x00"]:
            with self.assertRaises(ValueError):
                p.points(raw)
        with self.assertRaises(ValueError):
            p.Receiver().feed(b"\x01\x00")

    def test_report(self):
        data = bytes.fromhex("01010001000204000107")
        self.assertEqual(p.points(data), {1:(1,b"\x00"),2:(4,b"\x07")})
