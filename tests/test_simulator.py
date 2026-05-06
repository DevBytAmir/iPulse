"""Smoke test for tools/simulate.py. Run with: pytest tests/test_simulator.py"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))

import simulate  # noqa: E402
from support import oled_emulator  # noqa: E402


@pytest.fixture(autouse=True)
def restore_modules():
    """The simulator reloads the firmware modules; put the originals back."""
    saved = dict(sys.modules)
    yield
    sys.modules.clear()
    sys.modules.update(saved)


def test_the_simulator_boots_and_measures_heart_rate():
    sim = simulate.Simulator(bpm=72.0)
    sim.run(2.5)
    assert sim.state == "main_menu"

    sim.select()
    sim.select()
    sim.run(6)
    assert sim.state == "hr_measuring"
    assert abs(sim.sensor.current_bpm - 72) <= 6
    assert len(sim.frames) > 50


def test_a_frame_saves_as_a_png():
    sim = simulate.Simulator()
    _, frame = sim.frames[-1]
    png = oled_emulator.to_png(frame, scale=2)
    assert png.startswith(b"\x89PNG\r\n\x1a\n")


def _first_pixel_of_rows(png, rows):
    import zlib
    start = png.index(b"IDAT") + 4
    length = int.from_bytes(png[start - 8:start - 4], "big")
    pixels = zlib.decompress(png[start:start + length])
    stride = 1 + 128 * 3
    return [tuple(pixels[r * stride + 1:r * stride + 4]) for r in rows]


def test_text_and_lines_get_their_own_colours():
    blue, white = oled_emulator.PANELS["colour"]
    for kind, colour in ((1, blue), (2, white)):
        frame = bytes([kind]) * (128 * 64)
        assert _first_pixel_of_rows(oled_emulator.to_png(frame, scale=1), [0, 40]) == [colour, colour]


def test_text_is_marked_apart_from_lines():
    fb = oled_emulator.FrameBuffer(None, 128, 64, oled_emulator.MONO_VLSB)
    fb.vline(127, 0, 64, 1)
    fb.text("72", 0, 10, 1)
    assert {fb.pixels[y * 128 + 127] for y in range(64)} == {1}
    assert {fb.pixels[y * 128 + x] for y in range(10, 18) for x in range(16)} - {0} == {2}
