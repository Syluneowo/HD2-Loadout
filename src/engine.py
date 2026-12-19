import logging
import time

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from apex import Pad, Session, bodies, encode, require, show, validate_edit
from capture import Reader, game
from macrolib import KEYS, checked_keys, library
from presets import Loadout, complete
from vision import Recognizer, Stability, load_image


class Engine(QObject):
    status = Signal(str, str)
    display = Signal(object, str)
    connected = Signal(str)
    state = Signal(bool)
    done = Signal()
    notice = Signal(object)
    ready = Signal(object, int)
    busy = Signal(bool)

    def __init__(self, folder, keyboard=False):
        super().__init__()
        self.folder = folder
        self.keyboard = keyboard
        self.session = None
        self.stable = Stability()
        self.enabled = False
        self.lib = {}
        self.last_seen = None
        self.last_time = -100
        self.reader = Reader()
        self.last_msg = None
        self.can_apply = False
        self.stopping = False
        self.verified = None
        self.auto_keys = tuple(KEYS)

    def say(self, title, detail=""):
        msg = (title, detail)
        if msg != self.last_msg:
            self.status.emit(*msg)
            self.last_msg = msg

    @Slot()
    def init(self):
        self.clock = QTimer(self)
        self.clock.setInterval(440)
        self.clock.timeout.connect(self.tick)
        try:
            self.open_mode()
        except Exception as e:
            self.say("暂时无法读取配置", str(e))
        self.done.emit()

    def open_mode(self):
        self.reload()
        if self.keyboard:
            self.say("键鼠模式已就绪", "选择四件配备或开始自动识别，启用快捷键前请核对游戏键位。")
        else:
            if self.session is None:
                self.session = Session(self.folder / "backups")
            self.profile()

    def reload(self):
        # Publish the two together so a failed refresh keeps the old matcher
        # and the exact set of selectable codes it was built with.
        lib = library(base=None, local=self.folder) if self.keyboard else library(local=self.folder)
        detector = Recognizer(lib, self.folder / "learned")
        self.lib, self.detector = lib, detector
        self.ready.emit(lib, detector.count)

    def choices(self, seqs):
        require(complete(seqs, self.lib), "请为四个按键选择不同的有效配备")
        return [self.lib[s] for s in seqs]

    def commit(self, pad, seqs, reactivate, keys=tuple(KEYS)):
        keys = checked_keys(keys)
        chosen = self.choices(seqs)
        changed = self.session.apply(pad, chosen, keys=keys, reactivate=reactivate)
        expected = pad.read()
        validate_edit(expected, expected)
        group = bodies(expected)
        require(all(group[k] == encode(k, m) for k, m in zip(keys, chosen)), "四键宏与选项不一致")
        return (pad.uid, pad.tag, expected), changed

    def verify(self, token):
        # Confirm working memory survives releasing and opening the HID handle.
        uid, tag, expected = token
        time.sleep(0.32)
        with Pad() as other:
            require(other.uid == uid and other.tag == tag, "设备或档位已切换，未确认结果")
            require(other.read() == expected, "重新连接后配置有变化，请检查其他改键程序")
        self.verified = {k: v for k, v in show(expected).items() if k != 4}
        self.connected.emit("八爪鱼 5 已连接")
        logging.info("HD2 profile bytes verified after reconnect")

    def load_manual(self, seqs, keys=tuple(KEYS)):
        self.say("正在载入四键配备", "正在核对 HD2 档位，请不要切换手柄配置。")
        with Pad() as pad:
            token, changed = self.commit(pad, seqs, True, keys)
        self.verify(token)
        self.display.emit(self.verified, "手柄当前配置")
        self.say(
            "手柄配置已回读" if changed else "手柄配置未变化",
            "A 键保留增援。游戏中先按住呼叫键，等菜单出现后再按配备键。",
        )

    def profile(self):
        try:
            with Pad() as pad:
                data = pad.read()
                saved = self.session.get(pad)
            if saved and data == saved[1] and saved[0][231:236] != data[231:236]:
                self.verified = None
                self.connected.emit("八爪鱼 5 已连接")
                self.display.emit({}, "手柄当前配置")
                self.say("旧版宏位置已改变", "部分按键可能失效。请先点「恢复原配置」，再重新载入。")
                return
            self.connected.emit("八爪鱼 5 已连接")
            self.verified = {k: v for k, v in show(data).items() if k != 4}
            self.display.emit(self.verified, "手柄当前配置")
            self.say("已读取 HD2", "点按键改绑定，点图标选配备，拖动图标交换位置。")
        except Exception as e:
            self.connected.emit("手柄未就绪")
            self.say("等待连接 HD2", str(e))

    def off(self):
        self.enabled = False
        self.can_apply = False
        self.clock.stop()
        self.stable.clear()
        self.reader.close()
        self.state.emit(False)

    @Slot(str, object)
    def run(self, action, arg):
        try:
            if self.stopping:
                return
            if action == "refresh":
                self.reload()
                return
            self.off()
            if action == "mode":
                self.keyboard = bool(arg)
                self.open_mode()
                return
            if self.keyboard and action in ("profile", "apply", "restore"):
                return
            if action == "start":
                if not self.keyboard:
                    self.auto_keys = checked_keys(arg if arg is not None else tuple(KEYS))
                self.reload()
                if not self.detector.ready:
                    raise ValueError("请在「使用说明」的「自动识别」页设置游戏昵称或定位样本。")
                self.last_seen = None
                self.last_time = -100
                self.enabled = True
                self.can_apply = True
                self.state.emit(True)
                self.say("正在等待出战画面", "只识别前台游戏中你的配备栏。")
                self.clock.start()
            elif action == "pause":
                if self.keyboard:
                    self.say("已暂停自动识别", "保留上一次确认的四格，快捷键可单独开关。")
                    return
                if self.verified:
                    self.display.emit(self.verified, "手柄当前配置")
                self.say("已暂停自动切换", "保留手柄上当前的配备，可随时恢复。")
            elif action == "profile":
                self.reload()
                self.profile()
            elif action == "apply":
                if not isinstance(arg, Loadout):
                    raise ValueError("配置文件格式错误")
                self.load_manual(arg.seqs, arg.keys)
            elif action in ("preview", "array"):
                self.reload()
                img = load_image(arg) if action == "preview" else arg
                result = self.detector.scan(img)
                self.display.emit(result, "截图预览")
                self.say(
                    "截图匹配完成" if result.valid else result.reason,
                    f"第 {result.column} 列 · 仅预览，未写入手柄。"
                    if result.column
                    else "请使用未裁剪的中文武装配置截图。",
                )
            elif action == "restore":
                with Pad() as pad:
                    changed = self.session.restore(pad)
                    token = pad.uid, pad.tag, pad.read()
                self.verify(token)
                self.display.emit(self.verified, "手柄当前配置")
                self.connected.emit("八爪鱼 5 已连接")
                self.say(
                    "已恢复原配置" if changed else "已经是原配置", "已回读核对。自动切换处于暂停状态。"
                )
        except Exception as e:
            if action != "refresh":
                self.off()
            logging.warning("%s failed (%s)", action, type(e).__name__)
            self.say("操作未完成", str(e))
        finally:
            self.done.emit()

    def confirmed(self, result):
        # Final frame check runs before either backend changes the active loadout.
        last = self.reader.frame(self.detector)
        if (
            not self.can_apply
            or not last.valid
            or (last.column, last.seqs) != (result.column, result.seqs)
        ):
            self.stable.clear()
            return False
        return True

    @Slot()
    def tick(self):
        try:
            if not self.enabled or self.stopping or not self.can_apply:
                return
            result = self.reader.frame(self.detector)
            steady = self.stable.feed(result)
            if result.hits and not steady and not self.keyboard:
                self.display.emit(result, "出战画面")
            if not result.valid:
                self.last_seen = None
                self.say(
                    result.reason,
                    "自动识别中，保留上一次确认的四格。"
                    if self.keyboard
                    else "自动切换运行中，未写入新的配备。",
                )
                return
            if not steady:
                self.say("正在核对图标", f"第 {result.column} 列  ·  连续识别 {self.stable.n} / 3")
                return
            now = time.monotonic()
            if self.keyboard:
                if self.last_seen == result.seqs:
                    self.say("已匹配四格配备", "识别只更新四格，快捷键状态请看右上角。")
                    return
                if not game() or not self.confirmed(result):
                    return
                self.choices(result.seqs)
                self.last_seen = result.seqs
                self.display.emit(result, "已匹配四格配备")
                self.say("已匹配四格配备", "识别只更新四格，快捷键状态请看右上角。")
                return
            if self.last_seen == result.seqs and now - self.last_time < 15:
                self.say("手柄配置已回读", "相同配备不会重复写入。")
                return
            if now - self.last_time < 2.5 or not game() or not self.can_apply:
                return
            self.busy.emit(True)
            self.say("正在同步八爪鱼 5", "请勿切换档位或编辑飞智空间站。")
            with Pad() as pad:
                if not self.can_apply or not game():
                    self.stable.clear()
                    return
                if not self.confirmed(result):
                    return
                token, changed = self.commit(
                    pad, result.seqs, self.last_seen != result.seqs, self.auto_keys
                )
            self.verify(token)
            self.last_time = time.monotonic()
            self.last_seen = result.seqs
            self.connected.emit("八爪鱼 5 已连接")
            self.display.emit(result, "手柄已回读")
            self.say("手柄配置已回读", "A 键保留增援。游戏中先按住呼叫键，等菜单出现后再按配备键。")
            if changed:
                self.notice.emit(result.seqs)
        except Exception as e:
            self.off()
            logging.warning("automatic switch stopped (%s)", type(e).__name__)
            self.connected.emit("同步已暂停")
            self.say("自动切换已暂停", str(e))
            self.notice.emit(str(e))
        finally:
            self.busy.emit(False)

    @Slot()
    def close(self):
        self.stopping = True
        self.off()
        self.thread().quit()
