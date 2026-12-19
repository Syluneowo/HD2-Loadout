"""Session-only HD2 macro updates for the existing Apex 5 v3.1 profile."""

import os
import struct
import time
from itertools import permutations
from pathlib import Path

import hid

from macrolib import BUTTONS, KEYS, REINFORCE, checked_keys

SLOT = 1
PAGE = slice(230, 768)
TARGET_OFFSETS = {13 + 3 * k for k in BUTTONS}


def require(ok, msg):
    if not ok:
        raise RuntimeError(msg)


def u16(b, pos):
    return int.from_bytes(b[pos : pos + 2], "little")


def check_base(data):
    require(len(data) == 840 and data[:3] == b"\x01\x03M", "不支持的板载配置版本")
    require(
        data[770:790].decode("utf-16le", errors="replace").rstrip("\0\uffff") == "HD2",
        "第 2 档名称不是 HD2",
    )
    require(data[230] == 5, "HD2 的 5 个宏键与预期不符，未操作")


def bodies(data):
    check_base(data)
    slots = {}
    end = 236
    for offset in data[231:236]:
        p = 236 + offset * 4
        require(p >= end and p + 4 <= 768, "宏索引异常")
        key, count, kind = struct.unpack_from("<BHB", data, p)
        end = p + 4 + count * 4
        require(
            (key == 4 or key in BUTTONS)
            and key not in slots
            and kind == 1
            and 2 <= count <= 64
            and end <= 768,
            "宏数量、按键或模式不匹配",
        )
        slots[key] = data[p:end]
    triggers = {i for i in range(32) if data[13 + 3 * i] == 32}
    require(4 in slots and triggers == set(slots), "HD2 的 5 个宏键与预期不符，未操作")
    return slots


def directions(body):
    return "".join(str(k) for t, k, e in struct.iter_unpack("<HBB", body[4:]) if e == 1)


def show(data):
    return {k: directions(block) for k, block in bodies(data).items()}


def encode(key, macro):
    out = bytearray(struct.pack("<BHB", key, len(macro.steps), 1))
    tick = 0
    for i, (btn, event, wait) in enumerate(macro.steps):
        require(
            btn in range(4) and wait == (20 if i else 0) and event == 1 - i % 2, "只接受 20 ms 方向键宏"
        )
        tick += wait // 10
        out.extend(struct.pack("<HBB", tick, btn, event))
    return bytes(out)


def mapping(original, triggers):
    """Derive the only allowed key table and macro slots from the session baseline."""
    base = bodies(original)
    require(directions(base[4]) == REINFORCE, "A 键不是增援，已停止")
    keys = set(checked_keys(tuple(k for k in triggers if k != 4))) | {4}
    header = bytearray(original[:231])
    for key in keys ^ set(base):
        offset = 13 + 3 * key
        target, turbo = header[offset : offset + 2]
        require(turbo == 0 and (target in (32, 255) or target < 16), "该按键已有连发或特殊映射，未覆盖")
        # A vacated original macro key returns to its native function. Any other
        # released key already carries its original mapping in this fresh copy.
        header[offset] = 32 if key in keys else 255
    incoming = iter(sorted(keys - set(base)))
    order = [k if k in keys else next(incoming) for k in base]
    return header, order


def fixed_order(data, groups, preferred):
    """7.0.4.5 keeps the five playback addresses until the profile is reloaded.

    Same-slot activation and successful readback do not refresh them. The
    trigger is read from each body, so a short macro can use a smaller slot
    without changing its button. Never borrow space from Reinforce.
    """
    starts = [236 + 4 * n for n in data[231:236]]
    capacity = [end - start for start, end in zip(starts, starts[1:] + [768])]
    movable = [i for i, key in enumerate(preferred) if key != 4]
    for keys in permutations(preferred[i] for i in movable):
        if all(len(groups[k]) <= capacity[i] for i, k in zip(movable, keys)):
            order = preferred.copy()
            for i, k in zip(movable, keys):
                order[i] = k
            return order
    raise RuntimeError("HD2 宏空间不足，未写入。请按使用说明在空间站预留更长的方向宏。")


def replace(data, selected, keys=tuple(KEYS)):
    keys = checked_keys(keys)
    base = bodies(data)
    header, order = mapping(data, keys)
    require(len(selected) == len(set(x.seq for x in selected)) == 4, "必须是四个不同的配备")
    groups = {key: encode(key, macro) for key, macro in zip(keys, selected)}
    groups[4] = base[4]
    if groups == base:
        return data
    out = bytearray(data)
    out[:231] = header
    for offset, key, old in zip(data[231:236], fixed_order(data, groups, order), base.values()):
        start = 236 + 4 * offset
        block = groups[key]
        size = max(len(old), len(block))
        out[start : start + size] = block.ljust(size, b"\xff")
    result = bytes(out)
    require(bodies(result) == groups, "宏写入范围异常")
    validate_edit(data, result)
    return result


def device_paths():
    return [
        p["path"]
        for p in hid.enumerate(0x37D7, 0x2501)
        if p["usage_page"] == 0xFFA0
        and p["usage"] == 1
        and "APEX5" in str(p["product_string"]).upper().replace(" ", "")
    ]


class Pad:
    def __enter__(self):
        paths = device_paths()
        require(len(paths) == 1, "请连接一只八爪鱼 5（2.4G 或 USB）")
        self.dev = hid.device()
        try:
            self.dev.open_path(paths[0])
            info = self.ask(1)
            require(
                info[6] in (128, 129, 133, 134, 135, 136) and info[16:18] == b"\x70\x45",
                "当前工具只对八爪鱼 5 固件 7.0.4.5 开放同步",
            )
            self.uid = self.ask(4)[6:19]
            require(
                len(self.uid) == 13 and any(self.uid) and self.uid != b"\xff" * 13, "无法确认手柄身份"
            )
            # The live status and the bank read must agree. Cached station
            # files describe the last desktop sync, not the current session.
            self.tag = self.active_version()
            self.guard()
        except Exception:
            self.dev.close()
            raise
        return self

    def __exit__(self, *args):
        self.dev.close()

    def begin(self, cmd, payload=b""):
        require(cmd in (1, 4, 161, 162, 163, 164, 165), "未知命令")
        p = bytes([cmd, len(payload) + 2]) + payload
        buf = (b"\x03\x5a\xa5" + p + bytes([sum(p) & 255])).ljust(32, b"\0")
        for _ in range(120):
            if not self.dev.read(64, 1):
                break
        else:
            raise RuntimeError("手柄通信繁忙")
        require(self.dev.write(buf) == 32, "无法发送配置数据")

    def receive(self, cmd, end):
        while time.monotonic() < end:
            b = bytes(self.dev.read(64, 35))
            if len(b) >= 27 and b[:4] == bytes((4, 90, 165, cmd)):
                return b
            if b[:3] == b"\x04\x5a\xa5" and len(b) > 3 and b[3] in range(162, 176):
                raise RuntimeError("检测到其他配置操作，请暂停飞智空间站编辑")
        raise RuntimeError(f"手柄未应答 ({cmd})，请唤醒后重试")

    def ask(self, cmd, payload=b""):
        self.begin(cmd, payload)
        return self.receive(cmd, time.monotonic() + 0.55)

    def active_version(self):
        status = self.ask(161)
        require(status[6] == SLOT, "请先在手柄上选第 2 档 HD2")
        return u16(status, 9)

    def guard(self):
        require(self.ask(4)[6:19] == self.uid, "手柄已更换")
        require(self.active_version() == self.tag, "手柄档位版本已改变，请重新读取")

    def read(self, validate=True):
        self.guard()
        self.begin(163, bytes([SLOT, 20]))
        end = time.monotonic() + 1.35
        packets = {}
        while len(packets) < 42:
            r = self.receive(163, end)
            require(r[4] == 42 and r[5] < 42 and r[6] == SLOT, "板载档位或版本变化")
            require(packets.get(r[5], r[7:27]) == r[7:27], "配置正在被修改")
            packets[r[5]] = r[7:27]
        data = b"".join(packets[k] for k in range(42))
        self.guard()
        check_base(data)
        require(u16(data, 225) == self.tag, "手柄状态与档位内容不一致，已停止")
        if validate:
            bodies(data)
        return data

    def send_ranges(self, old, new):
        # The Apex 5 uses 20-byte transfer units. Adjacent non-macro bytes are
        # copied verbatim from the most recent guarded read.
        for start, count in runs(old, new):
            self.guard()
            self.ask(164, bytes([SLOT, start, count, 20]))
            for n in range(count):
                self.guard()
                pos = (start + n) * 20
                self.ask(165, bytes([n]) + new[pos : pos + 20])

    def apply_checked(self, before, after):
        self.send_ranges(before, after)
        require(self.read() == after, "传输后回读内容不一致")
        self.activate(after)

    def activate(self, after):
        self.guard()
        self.ask(162, bytes([SLOT]))
        require(self.read() == after, "应用后回读内容不一致")

    def update(self, old, new, *, original=None):
        validate_edit(old, new, original)
        if old == new:
            return False
        require(self.read() == old, "读取后配置发生变化，已停止")
        try:
            self.apply_checked(old, new)
        except Exception as error:
            try:
                now = self.read(validate=False)
                require(partial_match(now, old, new), "检测到其他操作，禁止覆盖")
                if now != old:
                    self.apply_checked(now, old)
            except Exception as recovery:
                raise RuntimeError(f"{error}。未确认恢复，请重启手柄并切回 HD2。{recovery}") from error
            raise RuntimeError(f"{error}，已确认原数据") from error
        return True


def validate_edit(old, new, original=None):
    baseline = old if original is None else original
    base = bodies(baseline)
    for previous, data in ((True, old), (False, new)):
        blocks = bodies(data)
        header, order = mapping(baseline, blocks)
        if data[231:236] == baseline[231:236]:
            order = fixed_order(baseline, blocks, order)
        else:
            # A pre-fix backup can be the source of a repair or a restore,
            # never the destination of a new upload.
            require(previous and original is not None, "宏索引异常")
            end = 236
            for offset, block in zip(data[231:236], blocks.values()):
                require(236 + 4 * offset == end, "宏索引异常")
                end += len(block)
            require(data[end:768] == b"\xff" * (768 - end), "宏索引异常")
        require(
            data[:231] == header
            and data[768:] == baseline[768:]
            and list(blocks) == order
            and blocks[4] == base[4],
            "拒绝改变 A、其他设置或宏键顺序",
        )
        for key, block in blocks.items():
            if key == 4:
                continue
            steps = list(struct.iter_unpack("<HBB", block[4:]))
            require(
                len(steps) % 2 == 0
                and all(
                    k < 4
                    and e == 1 - i % 2
                    and (not i % 2 or k == steps[i - 1][1])
                    and (i == 0 or t >= steps[i - 1][0])
                    for i, (t, k, e) in enumerate(steps)
                ),
                "发现非方向键宏，拒绝替换",
            )


def partial_match(now, a, b):
    return len(now) == len(a) == len(b) == 840 and all(
        now[i : i + 20] in (a[i : i + 20], b[i : i + 20]) for i in range(0, 840, 20)
    )


def runs(old, new):
    require(
        len(old) == len(new) == 840
        and old[768:] == new[768:]
        and all(i in TARGET_OFFSETS or old[i] == new[i] for i in range(231)),
        "写入范围异常",
    )
    start = None
    for n in range(43):
        pos = 20 * n
        if old[pos : pos + 20] != new[pos : pos + 20]:
            if start is None:
                start = n
        elif start is not None:
            yield start, n - start
            start = None


class Session:
    """Keep a rollback pair; never restore over changes made by another app."""

    def __init__(self, folder):
        self.folder = Path(folder)
        self.folder.mkdir(parents=True, exist_ok=True)

    def file(self, pad):
        current = self.folder / (pad.uid.hex() + "-session.bin")
        if not current.exists() and any(self.folder.glob("*-session.bin")):
            raise RuntimeError("当前手柄与已有备份不匹配，已停止")
        return current

    def get(self, pad):
        f = self.file(pad)
        if not f.exists():
            return None
        pair = f.read_bytes()
        require(len(pair) == 1680, "备份大小异常")
        orig, last = pair[:840], pair[840:]
        validate_edit(last, orig, original=orig)
        return orig, last

    def save(self, pad, orig, last):
        name = self.file(pad)
        tmp = name.with_suffix(".tmp")
        tmp.write_bytes(orig + last)
        os.replace(tmp, name)

    def apply(self, pad, chosen, *, keys=tuple(KEYS), reactivate=False):
        data = pad.read()
        prev = self.get(pad)
        if prev and data not in prev and u16(data, 225) == u16(prev[0], 225):
            raise RuntimeError("手柄内容由其他程序改动，重启手柄后再试")
        orig = prev[0] if prev and data == prev[1] else data
        target = replace(orig, chosen, keys)
        validate_edit(data, target, orig)
        if data == target:
            if reactivate:
                require(pad.read() == data, "手柄内容已改变，请重新读取")
                pad.activate(target)
            return False
        self.save(pad, orig, target)
        try:
            return pad.update(data, target, original=orig)
        except Exception:
            # Preserve a restore route if the previous RAM value was restored.
            try:
                if pad.read() == data:
                    self.save(pad, orig, data)
            except Exception:
                pass
            raise

    def restore(self, pad):
        prev = self.get(pad)
        require(prev is not None, "没有本工具的切换记录")
        orig, last = prev
        data = pad.read()
        require(data in (orig, last), "配置已在外部变更，未覆盖。可重启手柄回到已保存的配置")
        changed = pad.update(data, orig, original=orig)
        self.save(pad, orig, orig)
        return changed
