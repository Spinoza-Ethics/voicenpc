from keys import ARMA_CONFLICTS, VK_ESCAPE, VK_TO_DIK, capture_key


class Board:
    """Scripted keyboard. Frame i is the set of virtual keys held at that step.

    Every sleep() advances one frame and one second of fake time.
    """

    def __init__(self, *frames):
        self.frames = [set(f) for f in frames]
        self.i = 0
        self.t = 0.0

    def state(self, vk):
        return vk in self.frames[min(self.i, len(self.frames) - 1)]

    def sleep(self, seconds):
        self.i += 1
        self.t += 1.0

    def clock(self):
        return self.t


def run(board, timeout=15.0):
    return capture_key(board.state, sleep=board.sleep, clock=board.clock, timeout=timeout)


def test_table_maps_right_shift_and_f_to_direct_input_codes():
    assert VK_TO_DIK[0xA1] == (0x36, "Right Shift")
    assert VK_TO_DIK[0x46] == (0x21, "F")


def test_extended_keys_use_extended_scan_codes():
    assert VK_TO_DIK[0xA3] == (0x9D, "Right Ctrl")
    assert VK_TO_DIK[0xA5] == (0xB8, "Right Alt")
    assert VK_TO_DIK[0x25] == (0xCB, "Left")


def test_scan_codes_are_unique():
    codes = [dik for dik, _ in VK_TO_DIK.values()]
    assert len(codes) == len(set(codes))


def test_escape_and_mouse_buttons_cannot_be_chosen():
    for vk in (VK_ESCAPE, 0x01, 0x02, 0x04):
        assert vk not in VK_TO_DIK


def test_keys_arma_already_uses_are_flagged():
    assert {"W", "A", "S", "D", "Space", "Enter"} <= ARMA_CONFLICTS


def test_capture_returns_the_pressed_key():
    assert run(Board(set(), {0x46})) == (0x21, "F")


def test_capture_waits_for_held_keys_to_be_released_first():
    # Right Shift is still held from the keypress that opened the prompt, so it
    # must be ignored until it is released; then F is picked.
    assert run(Board({0xA1}, {0xA1}, set(), {0x46})) == (0x21, "F")


def test_escape_cancels_the_capture():
    assert run(Board(set(), {VK_ESCAPE})) is None


def test_capture_gives_up_when_no_key_is_pressed():
    assert run(Board(set()), timeout=3.0) is None


def test_capture_gives_up_when_a_key_is_never_released():
    assert run(Board({0xA1}), timeout=3.0) is None
