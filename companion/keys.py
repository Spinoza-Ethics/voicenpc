"""Push-to-talk key capture for the companion console.

Arma reads keys as DirectInput scan codes (the keyDown event gives these), so
the table maps Windows virtual-key codes (what GetAsyncKeyState reports) to
DirectInput codes. Extended keys (arrows, right Ctrl/Alt, Ins/Del/...) use the
extended scan codes, e.g. right Ctrl is 0x9D, not 0x1D.

The OS call is injected through a callable so the capture loop is testable
without a keyboard.
"""

from __future__ import annotations

import time
from typing import Callable

VK_ESCAPE = 0x1B

# Virtual-key code -> (DirectInput code, display name). Mouse buttons and Esc are
# deliberately absent: they can't be used as the talk key.
VK_TO_DIK: dict[int, tuple[int, str]] = {
    **{0x41 + i: (dik, chr(ord("A") + i)) for i, dik in enumerate([
        0x1E, 0x30, 0x2E, 0x20, 0x12, 0x21, 0x22, 0x23, 0x17, 0x24, 0x25, 0x26, 0x32,
        0x31, 0x18, 0x19, 0x10, 0x13, 0x1F, 0x14, 0x16, 0x2F, 0x11, 0x2D, 0x15, 0x2C,
    ])},
    **{0x31 + i: (0x02 + i, str(i + 1)) for i in range(9)},  # 1..9
    0x30: (0x0B, "0"),
    **{0x70 + i: (0x3B + i, f"F{i + 1}") for i in range(10)},  # F1..F10
    0x7A: (0x57, "F11"),
    0x7B: (0x58, "F12"),
    0x20: (0x39, "Space"),
    0x09: (0x0F, "Tab"),
    0x0D: (0x1C, "Enter"),
    0x14: (0x3A, "Caps Lock"),
    0x08: (0x0E, "Backspace"),
    0xC0: (0x29, "`"),
    0xA0: (0x2A, "Left Shift"),
    0xA1: (0x36, "Right Shift"),
    0xA2: (0x1D, "Left Ctrl"),
    0xA3: (0x9D, "Right Ctrl"),
    0xA4: (0x38, "Left Alt"),
    0xA5: (0xB8, "Right Alt"),
    0x2D: (0xD2, "Insert"),
    0x2E: (0xD3, "Delete"),
    0x24: (0xC7, "Home"),
    0x23: (0xCF, "End"),
    0x21: (0xC9, "Page Up"),
    0x22: (0xD1, "Page Down"),
    0x25: (0xCB, "Left"),
    0x26: (0xC8, "Up"),
    0x27: (0xCD, "Right"),
    0x28: (0xD0, "Down"),
    **{0x60 + i: (dik, f"Numpad {i}") for i, dik in enumerate(
        [0x52, 0x4F, 0x50, 0x51, 0x4B, 0x4C, 0x4D, 0x47, 0x48, 0x49])},
}

# Keys Arma 3 already binds by default. Choosing one is allowed, but the
# companion warns about it.
ARMA_CONFLICTS = frozenset({"W", "A", "S", "D", "Space", "Enter", "Tab"})


def capture_key(
    get_state: Callable[[int], bool],
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
    timeout: float = 15.0,
) -> tuple[int, str] | None:
    """Return (DirectInput code, name) of the next key pressed, or None.

    Keys already held when the prompt opens are ignored until released, so the
    key used to start the prompt is not picked by accident. Esc cancels.
    """
    deadline = clock() + timeout
    while any(get_state(vk) for vk in VK_TO_DIK):
        if clock() >= deadline:
            return None
        sleep(0.02)
    while clock() < deadline:
        if get_state(VK_ESCAPE):
            return None
        for vk, (dik, name) in VK_TO_DIK.items():
            if get_state(vk):
                return dik, name
        sleep(0.02)
    return None


def key_is_down(vk: int) -> bool:
    """Real keyboard state on Windows. Only called from the console prompt."""
    import ctypes

    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)
