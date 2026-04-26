"""Every screen must fit the 128 x 64 OLED. Run with: pytest tests/test_display_manager.py

Text is checked against the lit pixels of MicroPython's own 8 x 8 font, so a
line with a descender (g, j, p, q, y) needs one row more than one without.
"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support import oled_emulator  # noqa: E402
from support.font_petme128_8x8 import FONT  # noqa: E402
from support.hardware_stubs import ensure_import_paths, install_fake_clock  # noqa: E402

WIDTH, HEIGHT = 128, 64


def text_extent(text, x, y):
    """The last lit column and row that framebuf.text() would draw."""
    right = bottom = None
    for i, ch in enumerate(text):
        code = ord(ch) if 32 <= ord(ch) <= 127 else 127
        for col, bits in enumerate(FONT[(code - 32) * 8:(code - 32) * 8 + 8]):
            if bits:
                right = x + 8 * i + col
                bottom = max(bottom or 0, y + bits.bit_length() - 1)
    return right, bottom


class RecordingOled(oled_emulator.SSD1306):
    """An emulated SSD1306 that also records each line of text."""

    def __init__(self):
        super().__init__()
        self.texts = []

    def text(self, s, x, y, c=1):
        self.texts.append((s, x, y))
        self.fb.text(s, x, y, c)


@pytest.fixture
def screen():
    ensure_import_paths()
    install_fake_clock()
    oled_emulator.install()
    sys.modules.pop("display_manager", None)
    import display_manager

    oled = RecordingOled()
    return display_manager.DisplayManager(oled), oled


RESULT = {"mean_hr": 72.4, "mean_ppi": 829.0, "rmssd": 41.3, "sdnn": 48.9}
KUBIOS = dict(RESULT, sns=-0.412, pns=0.857)
ENTRY = dict(RESULT, id=10, timestamp="2026-05-04 18:42:07", name="ALEXANDRA")

SCREENS = {
    "splash": lambda d: d.show_splash(),
    "main_menu": lambda d: d.show_main_menu(4),
    "hr_instruction": lambda d: d.show_hr_instruction(),
    "hr_measuring": lambda d: d.show_hr_measuring(188, [32] * 100),
    "hr_stopped": lambda d: d.show_hr_stopped(188),
    "hrv_instruction": lambda d: d.show_hrv_instruction(),
    "hrv_collecting": lambda d: d.show_hrv_collecting(30, 110),
    "hrv_sending": lambda d: d.show_hrv_sending(),
    "hrv_results": lambda d: d.show_hrv_results(RESULT, heart_state="Excellent"),
    "hrv_results_no_state": lambda d: d.show_hrv_results(RESULT),
    "profile_name": lambda d: d.show_profile_name(list("ABCDEFGHIJKLMNOPQRST"), "DEL"),
    "profile_registering": lambda d: d.show_profile_registering(),
    "profile_age": lambda d: d.show_profile_age(99),
    "profile_age_skip": lambda d: d.show_profile_age(None),
    "profile_gender": lambda d: d.show_profile_gender(1),
    "settings_menu": lambda d: d.show_settings_menu(3),
    "settings_reset_confirm": lambda d: d.show_settings_reset_confirm(),
    "history_empty": lambda d: d.show_history_list([], 0),
    "history_list": lambda d: d.show_history_list([ENTRY] * 10, 9),
    "history_detail": lambda d: d.show_history_detail(ENTRY),
    "kubios_instruction": lambda d: d.show_kubios_instruction(),
    "kubios_collecting": lambda d: d.show_kubios_collecting(30, 110),
    "kubios_sending": lambda d: d.show_kubios_sending(),
    "kubios_results": lambda d: d.show_kubios_results(KUBIOS),
    "wifi_connecting": lambda d: d.show_wifi_connecting(),
    "error": lambda d: d.show_error("Kubios timeout or error."),
}


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_every_line_of_text_fits_the_screen(screen, name):
    display, oled = screen
    SCREENS[name](display)
    assert oled.texts, "the screen drew no text"
    for text, x, y in oled.texts:
        right, bottom = text_extent(text, x, y)
        assert x >= 0 and y >= 0, f"{text!r} starts off the screen"
        if right is not None:
            assert right < WIDTH, f"{text!r} at x={x} runs off the right edge"
            assert bottom < HEIGHT, f"{text!r} at y={y} runs off the bottom"


@pytest.mark.parametrize("name", sorted(SCREENS))
def test_every_screen_is_pushed_to_the_display(screen, name):
    display, oled = screen
    SCREENS[name](display)
    assert oled.frames, "show() was never called"
    assert any(oled.frames[-1]), "the screen is blank"


def test_the_selected_menu_icon_is_drawn_dark_on_the_highlight(screen):
    display, oled = screen
    display.show_main_menu(0)
    frame = oled.frames[-1]
    icon = [frame[y * WIDTH + x] for y in range(13, 21) for x in range(2, 10)]
    assert 0 < sum(icon) < 64, "the icon should show as dark pixels on the white bar"


def test_every_screen_method_is_covered(screen):
    display, _ = screen
    methods = {m for m in dir(display) if m.startswith("show_")}
    covered = {"show_" + n.removesuffix("_empty").removesuffix("_no_state").removesuffix("_skip") for n in SCREENS}
    assert methods <= covered, f"screens without a layout test: {sorted(methods - covered)}"


def test_collection_progress_shows_whole_seconds(screen):
    display, oled = screen
    display.show_hrv_collecting(7, 9)
    assert any(text.startswith("7/") for text, _, _ in oled.texts)


def test_the_waveform_stays_left_of_the_divider(screen):
    """The trace must end before the divider at x=98, clear of the BPM panel."""
    import config

    display, oled = screen
    waveform = [config.PPG_WAVEFORM_Y_TOP, config.PPG_WAVEFORM_Y_BOTTOM] * config.PPG_WAVEFORM_COLS
    display.show_hr_measuring(72, waveform[:config.PPG_WAVEFORM_COLS])
    frame = oled.frames[-1]
    lit = [x for y in range(24, 55) for x in range(99, WIDTH) if frame[y * WIDTH + x]]
    assert lit == [], f"waveform pixels right of the divider at x={sorted(set(lit))}"
