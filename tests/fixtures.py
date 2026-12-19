"""Synthetic controller state. No device IDs, vendor files, screenshots or HID I/O."""

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from apex import Pad, bodies, encode, u16  # noqa: E402
from macrolib import KEYS, REINFORCE, Macro  # noqa: E402


def macro(seq):
    steps = tuple(
        (int(k), ev, 0 if i == 0 and ev == 1 else 20) for i, k in enumerate(seq) for ev in (1, 0)
    )
    return Macro(seq, "支 - Example " + seq, steps)


CODES = ("0121", "110", "20112", "203011", "23201", "1132", "01222", "112312")
LIB = {seq: macro(seq) for seq in (*CODES, REINFORCE)}


def slot(*, packed=None):
    """Build five roomy slots, or pack custom (key, sequence) pairs without gaps."""
    buf = bytearray([255] * 840)
    buf[:3] = b"\x01\x03M"
    for key in range(32):
        buf[13 + 3 * key : 16 + 3 * key] = bytes([255, 0, 0])
    for key, target in enumerate((5, 4, 8, 7), 18):
        buf[13 + 3 * key] = target
    buf[225:227] = struct.pack("<H", 700)
    buf[770:776] = "HD2".encode("utf-16le")
    buf[230] = 5
    p = 236
    entries = packed if packed is not None else zip([*KEYS, 4], [*CODES[:4], REINFORCE])
    for i, (k, s) in enumerate(entries):
        buf[13 + 3 * k] = 32
        buf[231 + i] = (p - 236) // 4
        block = encode(k, macro(s))
        buf[p : p + len(block)] = block
        p += len(block) if packed is not None else 104
    return bytes(buf)


class FakePad(Pad):
    def __init__(self, fail_at=None):
        self.data = bytearray(slot())
        self.uid = bytes(range(13))
        self.tag = u16(self.data, 225)
        self.events = []
        self.fail_at = fail_at
        self.written = 0
        self.active = 1

    def __enter__(self):
        return self

    def __exit__(self, *args):
        pass

    def read(self, validate=True):
        self.guard()
        if validate:
            bodies(self.data)
        return bytes(self.data)

    def ask(self, cmd, payload=b""):
        self.events.append(cmd)
        if cmd == 4:
            return bytes(6) + self.uid
        if cmd == 161:
            return bytes(6) + bytes([self.active, 0, 0]) + self.tag.to_bytes(2, "little")
        if cmd == 164:
            k, self.start, self.limit, n = payload
            packets = set(range(self.start, self.start + self.limit))
            assert k == 1 and n == 20 and packets <= {1, 3, 4, *range(11, 39)}
        elif cmd == 165:
            assert payload[0] < self.limit
            i = (self.start + payload[0]) * 20
            self.data[i : i + 20] = payload[1:]
            self.written += 1
            if self.written == self.fail_at:
                raise RuntimeError("lost ack")
        elif cmd == 162:
            assert payload == bytes([1])
        else:
            raise AssertionError(cmd)
        return bytes(32)
