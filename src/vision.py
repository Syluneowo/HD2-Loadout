"""Recognise the user's own card on the Chinese loadout page."""

from dataclasses import dataclass

import cv2
import numpy as np

import reference
from macrolib import ASSETS, selectable

cv2.setNumThreads(2)
W, H = 2560, 1440
CENTERS = (126, 240, 353, 466)
PITCH = 614
SHAPE = 52
T_SCORE = 0.845
T_GAP = 0.035


def load_image(path, mode=cv2.IMREAD_COLOR):
    data = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), mode)
    if data is None:
        raise ValueError("无法读取图片，请选 PNG 或 JPG 格式")
    return data


def text_mask(bgr):
    return np.clip((bgr.min(axis=2).astype("float32") - 115) * 1.9, 0, 255).astype("uint8")


def find_text(area, tpl):
    if area.shape[0] < tpl.shape[0] or area.shape[1] < tpl.shape[1]:
        return 0, 0, 0
    scores = cv2.matchTemplate(text_mask(area), tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, (x, y) = cv2.minMaxLoc(scores)
    return score, x, y


def features(bgr):
    # Keep the two inks separate, removing the small backpack marker.
    im = cv2.resize(bgr, (94, 94), interpolation=cv2.INTER_AREA)
    peak = im.max(axis=2)
    depth = peak - im.min(axis=2)
    ink = (depth > 33) & (peak >= 93)
    white = (im.min(axis=2) > 147) & (depth < 54)
    n, labels, stats, centers = cv2.connectedComponentsWithStats(np.uint8(ink | white))
    for j, (x, y, w, h, area) in enumerate(stats[1:], 1):
        if area < 4 or (x > 69 and y < 13 and w < 17 and h <= 21):
            ink[labels == j] = False
            white[labels == j] = False
    mask = ink | white
    x, y, w, h = cv2.boundingRect(np.uint8(mask))
    if w < 24 or h < 16 or ink.sum() < 75 or not 390 <= mask.sum() <= 6200:
        return None
    if x == 0 or x + w >= 94 or y == 0 or y + h >= 94:
        if np.count_nonzero(mask[[0, -1], :]) + np.count_nonzero(mask[:, [0, -1]]) > 18:
            return None
    color = int(np.median(im[ink], axis=0).argmax())
    layers = np.stack((ink, white), axis=2).astype("float32")[y : y + h, x : x + w]
    layers = cv2.resize(layers, (SHAPE, SHAPE), interpolation=cv2.INTER_AREA)
    layers = cv2.GaussianBlur(layers, (5, 5), 0.78)
    detail = layers - cv2.GaussianBlur(layers, (11, 11), 2.3)
    # Preserve the small symbols inside white shields and backpack emblems.
    vec = np.hstack([layers.ravel(), (1.65 * detail).ravel()])
    vec /= np.sqrt(np.dot(vec, vec)) + 1e-7
    return color, vec, float(np.log(w / h))


@dataclass
class Hit:
    seq: str = ""
    score: float = 0
    gap: float = 0
    alt: str = ""
    clarity: float = 0

    @property
    def ok(self):
        return bool(
            self.seq
            and self.score >= T_SCORE
            and (self.gap >= T_GAP or (self.score >= 0.90 and self.gap >= 0.011 and self.clarity >= 0.46))
        )


@dataclass
class Scan:
    reason: str
    column: int = 0
    hits: tuple = ()
    patches: tuple = ()

    @property
    def seqs(self):
        return tuple(h.seq for h in self.hits)

    @property
    def valid(self):
        return len(self.hits) == 4 and all(h.ok for h in self.hits) and len(set(self.seqs)) == 4


class Recognizer:
    def __init__(self, lib, learned=None):
        self.lib = lib
        name = reference.nickname(learned.parent) if learned else ""
        self.player = self.name = self.head = None
        if name:
            from player_match import PlayerMatch

            self.player = PlayerMatch(name)
        elif name == "":
            self.name = load_image(ASSETS / "user.png", 0) if (ASSETS / "user.png").is_file() else None
            self.head = (
                load_image(ASSETS / "header.png", 0) if (ASSETS / "header.png").is_file() else None
            )
        self.templates = [[] for _ in range(3)]
        paths = sorted((ASSETS / "wiki").glob("*.png"))
        paths += sorted((ASSETS / "icons").glob("*.png"))
        if learned:
            paths += [
                learned.parent / "wiki" / "icons" / (seq + ".png")
                for seq, macro in lib.items()
                if macro.wiki_title and (learned.parent / "wiki" / "icons" / (seq + ".png")).is_file()
            ]
            paths += sorted(learned.glob("*.png"))
        self.skipped = []
        for p in paths:
            seq = p.stem.split("-")[0]
            if seq not in lib or not selectable(lib[seq]):
                continue
            try:
                f = features(load_image(p))
            except (OSError, ValueError, cv2.error):
                self.skipped.append(seq)
                continue
            if f is None:
                self.skipped.append(seq)
                continue
            color, vec, ar = f
            self.templates[color].append((seq, vec, ar))
        self.count = len(set(t[0] for group in self.templates for t in group))
        self.matrices = [np.asarray([feat for _, feat, ratio in group]) for group in self.templates]

    def icon(self, patch):
        desc = features(patch)
        if desc is None:
            return Hit()
        color, vec, ar = desc
        group = self.templates[color]
        if len(group) < 2:
            return Hit()
        score = np.einsum("ij,j->i", self.matrices[color], vec)
        best = {}
        variants = {}
        for s, (seq, ref, ratio) in zip(score, group):
            val = float(s) - min(0.22, abs(ar - ratio) * 0.28)
            if val > best.get(seq, -1.0):
                best[seq] = val
                variants[seq] = ref
        if len(best) < 2:
            return Hit()
        (a, x), (b, y) = sorted(best.items(), key=lambda a: -a[1])[:2]
        separation = max(0.001, 1 - float(np.dot(variants[a], variants[b])))
        return Hit(a, min(1, x), x - y, b, (x - y) / separation)

    def scan(self, frame):
        if frame is None or frame.size == 0:
            return Scan("没有收到画面")
        h, w = frame.shape[:2]
        if not (1.70 <= w / h <= 1.85 and h >= 700):
            return Scan("请使用 16∶9 完整出战画面")

        # Only sample small strips. All coordinates below are in reference units.
        def roi(x, y, x2, y2):
            part = frame[round(y * h / H) : round(y2 * h / H), round(x * w / W) : round(x2 * w / W), :3]
            return cv2.resize(part, (x2 - x, y2 - y), interpolation=cv2.INTER_LINEAR)

        return self.scan_roi(roi)

    @property
    def ready(self):
        if self.player:
            return bool(self.count and self.player.header and self.player.templates)
        return bool(self.count and self.name is not None and self.head is not None)

    def by_sample(self, roi):
        head = roi(394, 93, 666, 202)
        v, tx, ty = find_text(head, self.head)
        if v < 0.61:
            return Scan("等待「武装配置」页面")
        candidates = []
        names = roi(124, 239, 374 + 3 * PITCH, 338)
        for i in range(4):
            anchor = 181 + i * PITCH
            strip = names[:, i * PITCH : i * PITCH + 250]
            score, x, y = find_text(strip, self.name)
            candidates.append((score, i, anchor + x - 57, y + 239))
        candidates.sort(reverse=True)
        s, i, x, y = candidates[0]
        if s < 0.62 or s - candidates[1][0] < 0.10:
            return Scan("未定位到你的玩家名")
        return i, x - 181, y - 275

    def scan_roi(self, roi):
        if not self.ready:
            return Scan("请先设置游戏昵称或定位样本")
        if self.player:
            location = self.player.locate(roi)
            if location is None:
                return Scan(
                    "未定位到你的玩家名" if self.player.on_loadout(roi) else "等待「武装配置」页面"
                )
        else:
            location = self.by_sample(roi)
            if isinstance(location, Scan):
                return location
        i, dx, dy = location
        # The client can be a couple pixels smaller than an uploaded screenshot.
        row = roi(dx + 79, 1123 + dy, dx + 513, 1217 + dy)
        patches = tuple(row[:, cx - 126 : cx - 32].copy() for cx in CENTERS)
        hits = tuple(self.icon(p) for p in patches)
        if not all(h.seq for h in hits):
            reason = "等待选满 4 个战略配备"
        elif not all(h.ok for h in hits):
            reason = "图标不够明确，保留原配置"
        elif len(set(h.seq for h in hits)) != 4:
            reason = "识别到重复配备，保留原配置"
        else:
            reason = "已识别 4 个配备"
        return Scan(reason, i + 1, hits, patches)


class Stability:
    def __init__(self):
        self.clear()

    def clear(self):
        self.key = None
        self.n = 0

    def feed(self, result):
        if not result.valid:
            self.clear()
            return False
        key = (result.column, result.seqs)
        self.n = self.n + 1 if self.key == key else 1
        self.key = key
        return self.n >= 3
