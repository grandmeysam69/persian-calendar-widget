"""Small Win32 helpers: click-through, z-order, taskbar hiding.

Pure ctypes so no extra dependency is required.
"""
from __future__ import annotations

import ctypes
import sys

_IS_WIN = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_NOACTIVATE = 0x08000000

HWND_TOPMOST = -1
HWND_NOTOPMOST = -2
HWND_BOTTOM = 1

SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SWP_NOOWNERZORDER = 0x0200

if _IS_WIN:
    _user32 = ctypes.WinDLL("user32", use_last_error=True)
    _user32.SetWindowPos.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
        ctypes.c_int, ctypes.c_int, ctypes.c_uint,
    ]
    _user32.SetWindowPos.restype = ctypes.c_bool
    if hasattr(_user32, "GetWindowLongPtrW"):
        _get_long = _user32.GetWindowLongPtrW
        _set_long = _user32.SetWindowLongPtrW
        _get_long.restype = ctypes.c_ssize_t
        _set_long.restype = ctypes.c_ssize_t
        _get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
        _set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t]
    else:  # pragma: no cover - 32 bit fallback
        _get_long = _user32.GetWindowLongW
        _set_long = _user32.SetWindowLongW
        _get_long.argtypes = [ctypes.c_void_p, ctypes.c_int]
        _set_long.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_long]
else:  # pragma: no cover
    _user32 = None

if _IS_WIN:
    _user32.FindWindowW.restype = ctypes.c_void_p
    _user32.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
    _user32.FindWindowExW.restype = ctypes.c_void_p
    _user32.FindWindowExW.argtypes = [
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p
    ]
    _user32.SetParent.restype = ctypes.c_void_p
    _user32.SetParent.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _user32.SendMessageTimeoutW.restype = ctypes.c_void_p
    _user32.SendMessageTimeoutW.argtypes = [
        ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_size_t,
        ctypes.c_uint, ctypes.c_uint, ctypes.POINTER(ctypes.c_size_t),
    ]
    _user32.EnumWindows.restype = ctypes.c_bool
    _user32.EnumWindows.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    _user32.GetTopWindow.restype = ctypes.c_void_p
    _user32.GetTopWindow.argtypes = [ctypes.c_void_p]
    _user32.GetWindow.restype = ctypes.c_void_p
    _user32.GetWindow.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    _user32.GetParent.restype = ctypes.c_void_p
    _user32.GetParent.argtypes = [ctypes.c_void_p]


def _ex_style(hwnd: int) -> int:
    if not _IS_WIN:
        return 0
    return int(_get_long(ctypes.c_void_p(hwnd), GWL_EXSTYLE))


def _set_ex_style(hwnd: int, style: int) -> None:
    if not _IS_WIN:
        return
    _set_long(ctypes.c_void_p(hwnd), GWL_EXSTYLE, ctypes.c_ssize_t(style))


def set_click_through(hwnd: int, enabled: bool) -> None:
    """Let every mouse event fall through the window to whatever is behind it."""
    if not _IS_WIN or not hwnd:
        return
    style = _ex_style(hwnd)
    new = style | WS_EX_TRANSPARENT | WS_EX_LAYERED if enabled else style & ~WS_EX_TRANSPARENT
    if new != style:
        _set_ex_style(hwnd, new)
    _user32.SetWindowPos(
        ctypes.c_void_p(hwnd), ctypes.c_void_p(0), 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_FRAMECHANGED,
    )


def hide_from_taskbar(hwnd: int) -> None:
    """Add WS_EX_TOOLWINDOW so the window stays out of the taskbar / Alt-Tab."""
    if not _IS_WIN or not hwnd:
        return
    style = _ex_style(hwnd)
    new = style | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE
    if new != style:
        _set_ex_style(hwnd, new)
        _user32.SetWindowPos(
            ctypes.c_void_p(hwnd), ctypes.c_void_p(0), 0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER | SWP_FRAMECHANGED,
        )


def set_z_order(hwnd: int, mode: str) -> None:
    """mode: 'top' | 'normal' | 'bottom'."""
    if not _IS_WIN or not hwnd:
        return
    target = {"top": HWND_TOPMOST, "normal": HWND_NOTOPMOST, "bottom": HWND_BOTTOM}.get(mode, HWND_TOPMOST)
    _user32.SetWindowPos(
        ctypes.c_void_p(hwnd), ctypes.c_void_p(target), 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
    )


# --------------------------------------------------------------------------- #
#  "desktop layer": one level above the wallpaper, below every application
# --------------------------------------------------------------------------- #
WM_SPAWN_WORKER = 0x052C


_SPAWNED_WORKER = False


def _find_wallpaper_workerw() -> int:
    """Return the classic sibling WorkerW wallpaper host (Win10/Win11-23H2) if present."""
    global _SPAWNED_WORKER
    if not _IS_WIN:
        return 0
    if not _SPAWNED_WORKER:
        _SPAWNED_WORKER = True
        progman = _user32.FindWindowW("Progman", None)
        if progman:
            result = ctypes.c_size_t(0)
            _user32.SendMessageTimeoutW(
                ctypes.c_void_p(progman), WM_SPAWN_WORKER,
                ctypes.c_size_t(0), ctypes.c_size_t(0), 0, 1000, ctypes.byref(result),
            )

    found = ctypes.c_size_t(0)

    @ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)
    def _enum(top, _lparam):
        shell = _user32.FindWindowExW(top, None, "SHELLDLL_DefView", None)
        if shell:
            worker = _user32.FindWindowExW(None, top, "WorkerW", None)
            if worker:
                found.value = worker
        return True

    _user32.EnumWindows(_enum, None)
    return int(found.value)


def attach_to_desktop(hwnd: int) -> bool:
    """Parent the window to the sibling WorkerW wallpaper layer when supported.

    Note: Never parents onto Progman directly (doing so couples our GUI thread's
    Win32 input queue to Explorer and steals focus from app windows on Win11 24H2+).
    """
    if not _IS_WIN or not hwnd:
        return False
    worker = _find_wallpaper_workerw()
    if not worker:
        return False
    cur_parent = int(_user32.GetParent(ctypes.c_void_p(hwnd)) or 0)
    if cur_parent != worker:
        _user32.SetParent(ctypes.c_void_p(hwnd), ctypes.c_void_p(worker))
    _user32.SetWindowPos(
        ctypes.c_void_p(hwnd), ctypes.c_void_p(HWND_BOTTOM), 0, 0, 0, 0,
        SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_NOOWNERZORDER,
    )
    return True


def detach_from_desktop(hwnd: int) -> None:
    if not _IS_WIN or not hwnd:
        return
    if _user32.GetParent(ctypes.c_void_p(hwnd)):
        _user32.SetParent(ctypes.c_void_p(hwnd), None)


def is_attached_to_desktop(hwnd: int) -> bool:
    """Return True when *hwnd* is already parented to the WorkerW wallpaper host."""
    if not _IS_WIN or not hwnd:
        return False
    return bool(_user32.GetParent(ctypes.c_void_p(hwnd)))


def z_order_index(hwnd: int) -> tuple[int, int]:
    """(index of hwnd, index of Progman) walking the top-level z-order."""
    if not _IS_WIN or not hwnd:
        return (-1, -1)
    progman = int(_user32.FindWindowW("Progman", None) or 0)
    order: list[int] = []
    current = _user32.GetTopWindow(None)
    guard = 0
    while current and guard < 5000:
        order.append(int(current))
        current = _user32.GetWindow(ctypes.c_void_p(current), 2)  # GW_HWNDNEXT
        guard += 1
    try:
        return order.index(int(hwnd)), order.index(progman)
    except ValueError:
        return (-1, order.index(progman) if progman in order else -1)
