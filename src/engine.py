import time

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from apex import Pad, Session, show
from capture import Reader, game
from macrolib import KEYS, library
from vision import Recognizer, Stability, load_image


class Engine(QObject):
    status = Signal(str, str)
    display = Signal(object, str)
    connected = Signal(str)
    state = Signal(bool)
    done = Signal()
    notice = Signal(str)
    ready = Signal(object, int)

    def __init__(self, folder):
        super().__init__()
        self.folder = folder
        self.stable = Stability()
        self.enabled = False
        self.lib = {}
        self.last_seen = None
        self.last_time = -100
        self.reader = Reader()
        self.last_msg = None
        self.can_apply = False
        self.stopping = False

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
            self.session = Session(self.folder / "backups")
            self.reload()
            self.profile()
        except Exception as e:
            self.say("暂时无法读取配置", str(e))
        self.done.emit()

    def reload(self):
        self.lib = library()
        self.detector = Recognizer(self.lib, self.folder / "learned")
        self.ready.emit(self.lib, self.detector.count)

    def profile(self):
        try:
            with Pad() as pad:
                data = pad.read()
            self.connected.emit("八爪鱼 5 已连接")
            mapped = show(data)
            self.display.emit(tuple(mapped[k] for k in KEYS), "手柄当前配置")
            self.say("已读取 HD2", "开始后切回游戏，选满四格并停留约 3 秒，等同步提示。")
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
            self.off()
            if action == "start":
                self.reload()
                self.last_seen = None
                self.last_time = -100
                self.enabled = True
                self.can_apply = True
                self.state.emit(True)
                self.say("正在等待出战画面", "只识别前台游戏中你的配备栏。")
                self.clock.start()
            elif action == "pause":
                self.say("已暂停自动切换", "保留手柄上当前的配备，可随时恢复。")
            elif action == "profile":
                self.reload()
                self.profile()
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
                    d = show(pad.read())
                self.display.emit(tuple(d[k] for k in KEYS), "手柄当前配置")
                self.connected.emit("八爪鱼 5 已连接")
                self.say(
                    "已恢复原配置" if changed else "已经是原配置", "已回读核对。自动切换处于暂停状态。"
                )
        except Exception as e:
            self.off()
            self.say("操作未完成", str(e))
        finally:
            self.done.emit()

    @Slot()
    def tick(self):
        try:
            if not self.enabled or self.stopping or not self.can_apply:
                return
            result = self.reader.frame(self.detector)
            steady = self.stable.feed(result)
            if result.hits and not steady:
                self.display.emit(result, "出战画面")
            if not result.valid:
                self.say(result.reason, "自动切换运行中，未写入新的配备。")
                return
            if not steady:
                self.say("正在核对图标", f"第 {result.column} 列  ·  连续识别 {self.stable.n} / 3")
                return
            now = time.monotonic()
            if self.last_seen == result.seqs and now - self.last_time < 15:
                self.say("当前配备已同步", "相同配备不会重复写入。")
                return
            if now - self.last_time < 2.5 or not game() or not self.can_apply:
                return
            self.say("正在同步八爪鱼 5", "请勿切换档位或编辑飞智空间站。")
            with Pad() as pad:
                if not self.can_apply or not game():
                    self.stable.clear()
                    return
                # A fourth check right before committing handles selection animations.
                last = self.reader.frame(self.detector)
                if (
                    not self.can_apply
                    or not last.valid
                    or (last.column, last.seqs) != (result.column, result.seqs)
                ):
                    self.stable.clear()
                    return
                changed = self.session.apply(pad, [self.lib[s] for s in result.seqs])
            self.last_time = time.monotonic()
            self.last_seen = result.seqs
            self.connected.emit("八爪鱼 5 已连接")
            self.display.emit(result, "手柄已回读")
            self.say("当前配备已同步", "已回读核对，A 键仍为增援。")
            if changed:
                self.notice.emit(
                    "  ·  ".join(
                        k + " " + self.lib[s].name.split(" - ")[-1]
                        for k, s in zip(KEYS.values(), result.seqs)
                    )
                )
        except Exception as e:
            self.off()
            self.connected.emit("同步已暂停")
            self.say("自动切换已暂停", str(e))
            self.notice.emit(str(e))

    @Slot()
    def close(self):
        self.stopping = True
        self.off()
        self.thread().quit()
