"""Read three small screen regions. No process memory or synthetic inputs."""

import ctypes as c
from ctypes import wintypes as w
from pathlib import Path

import cv2
import numpy as np
from mss import MSS

from vision import H, Scan, W

u = c.WinDLL("user32", use_last_error=True)
k = c.WinDLL("kernel32", use_last_error=True)
u.GetForegroundWindow.restype = w.HWND
u.GetWindowThreadProcessId.argtypes = [w.HWND, c.POINTER(w.DWORD)]
u.GetClientRect.argtypes = [w.HWND, c.POINTER(w.RECT)]
u.ClientToScreen.argtypes = [w.HWND, c.POINTER(w.POINT)]
u.IsIconic.argtypes = [w.HWND]
k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
k.OpenProcess.restype = w.HANDLE
k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, c.POINTER(w.DWORD)]
k.CloseHandle.argtypes = [w.HANDLE]


def game():
    hwnd = u.GetForegroundWindow()
    if not hwnd or u.IsIconic(hwnd):
        return None
    pid = w.DWORD()
    if not u.GetWindowThreadProcessId(hwnd, c.byref(pid)):
        return None
    proc = k.OpenProcess(0x1000, False, pid)
    if not proc:
        return None
    try:
        buf = c.create_unicode_buffer(2048)
        n = w.DWORD(len(buf))
        if (
            not k.QueryFullProcessImageNameW(proc, 0, buf, c.byref(n))
            or Path(buf.value).name.lower() != "helldivers2.exe"
        ):
            return None
    finally:
        k.CloseHandle(proc)
    rect = w.RECT()
    pt = w.POINT(0, 0)
    if not u.GetClientRect(hwnd, c.byref(rect)) or not u.ClientToScreen(hwnd, c.byref(pt)):
        return None
    if rect.right < 1 or rect.bottom < 1:
        return None
    return (hwnd, pt.x, pt.y, rect.right, rect.bottom)


class Reader:
    def __init__(self):
        self.sct = None

    def close(self):
        if self.sct is not None:
            self.sct.close()
            self.sct = None

    def frame(self, detector):
        state = game()
        if not state:
            return Scan("等待游戏回到前台")
        hwnd, left, top, width, height = state
        if not (1.70 <= width / height <= 1.85 and height >= 700):
            return Scan("当前画面非 16∶9，已暂停识别")
        if self.sct is None:
            self.sct = MSS()

        def roi(x1, y1, x2, y2):
            if u.GetForegroundWindow() != hwnd:
                raise InterruptedError
            area = (
                left + round(x1 * width / W),
                top + round(y1 * height / H),
                left + round(x2 * width / W),
                top + round(y2 * height / H),
            )
            pix = np.asarray(self.sct.grab(area))
            return cv2.resize(pix, (x2 - x1, y2 - y1), interpolation=cv2.INTER_LINEAR)[:, :, :3].copy()

        try:
            found = detector.scan_roi(roi)
            return found if state == game() else Scan("等待游戏回到前台")
        except InterruptedError:
            return Scan("等待游戏回到前台")
