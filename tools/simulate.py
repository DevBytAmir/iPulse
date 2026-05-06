"""Run the iPulse firmware on a PC, with an emulated OLED and a synthetic pulse.

The real MenuController, DisplayManager and HeartRateSensor run unchanged.
Only the hardware is replaced: the ADC reads a synthetic PPG signal at
250 Hz whose rate rises and falls with breathing, the buttons are pressed by
a script, and every frame sent to the OLED is kept. Nothing is uploaded: the network is offline.

    python3 tools/simulate.py --screens out/screens
    python3 tools/simulate.py --frames out/frames --panel blue

--screens saves one PNG per screen of the tour below. --panel picks the
colours: colour (white text, blue lines), blue or white. --frames saves every
frame plus a frames.txt that ffmpeg turns into a video:

    ffmpeg -f concat -i out/frames/frames.txt -vf fps=30 -pix_fmt yuv420p tour.mp4
"""

import argparse
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tests"))

from support import oled_emulator  # noqa: E402
from support.hardware_stubs import (  # noqa: E402
    ensure_import_paths,
    install_fake_clock,
    install_hardware_stubs,
)
from support.synthetic_ppg import BreathingPulse  # noqa: E402


class Simulator:
    """Boots the firmware against fake hardware and records what the OLED shows."""

    def __init__(self, bpm=72.0, name="ALEX", age=34, gender="male"):
        ensure_import_paths()
        install_hardware_stubs()
        oled_emulator.install()
        self._clock = install_fake_clock()
        sys.modules["utime"].localtime = self._localtime
        for module in ("config", "display_manager", "heart_rate_sensor", "menu_controller",
                       "history_manager", "profile_manager"):
            sys.modules.pop(module, None)

        import config
        from display_manager import DisplayManager
        from heart_rate_sensor import HeartRateSensor
        from history_manager import HistoryManager
        from hrv_analysis import HRVAnalyzer
        from menu_controller import MenuController
        from profile_manager import ProfileManager

        self.config = config
        storage = tempfile.mkdtemp(prefix="ipulse_sim_")
        config.PROFILE_FILE = os.path.join(storage, "profile.json")
        config.HISTORY_FILE = os.path.join(storage, "history.json")
        ProfileManager().save(name, age, gender)

        self.pulse = BreathingPulse(config.SAMPLE_RATE_HZ, bpm=bpm)
        self.frames = []          # (time in ms, frame bytes)
        self._speed = 1.0
        self._video_ms = 0.0      # time on the recording, after speed-ups
        self.oled = oled_emulator.SSD1306(config.DISPLAY_WIDTH, config.DISPLAY_HEIGHT,
                                          on_show=self._keep)
        self.display = DisplayManager(self.oled)
        self.display.show_splash()     # main.py draws it before the menu starts
        self.sensor = HeartRateSensor()
        self.menu = MenuController(
            display=self.display,
            sensor=self.sensor,
            hrv=HRVAnalyzer(),
            network=_Offline(),
            history=HistoryManager(),
            kubios=None,
        )

    def _localtime(self, t=None):
        """A wall clock that starts at 18:40 on a weekday evening."""
        seconds = 18 * 3600 + 40 * 60 + int(self._clock[0] // 1000)
        return (2026, 5, 4, seconds // 3600, seconds // 60 % 60, seconds % 60, 0, 124)

    def _keep(self, frame):
        if not self.frames or self.frames[-1][1] != frame:
            self.frames.append((self._video_ms, frame))

    @property
    def state(self):
        return self.menu._state

    def run(self, seconds, speed=1.0):
        """Run the main loop for `seconds` of device time, one tick per 4 ms sample.

        speed > 1 shortens this stretch on the recording, like a time-lapse.
        """
        tick_ms = 1000.0 / self.config.SAMPLE_RATE_HZ
        for _ in range(int(seconds * self.config.SAMPLE_RATE_HZ)):
            self._clock[0] += tick_ms
            self._video_ms += tick_ms / speed
            if self.sensor.is_running:
                self.sensor._fifo.put(self.pulse.next())
            self.menu.tick()

    def _press(self, isr):
        self._clock[0] += self.config.DEBOUNCE_MS + 10
        isr(None)
        self.run(0.4)

    def up(self):
        self._press(self.menu._buttons._isr_up)

    def down(self):
        self._press(self.menu._buttons._isr_down)

    def select(self):
        self._press(self.menu._buttons._isr_select)


class _Offline:
    is_mqtt_connected = False

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


def tour(sim, shot):
    """Boot, measure heart rate, run an HRV analysis, then open its history entry."""
    sim.run(1.5)
    shot("splash")
    sim.run(1.0)
    shot("main-menu")

    sim.select()
    sim.run(1.5)
    shot("hr-instruction")
    sim.select()
    sim.run(12)
    shot("hr-measuring")
    sim.select()
    sim.run(1.5)
    shot("hr-stopped")
    sim.select()
    sim.run(0.6)

    sim.down()
    sim.run(0.6)
    shot("main-menu-hrv")
    sim.select()
    sim.run(1.5)
    shot("hrv-instruction")
    sim.select()
    sim.run(12, speed=4)
    shot("hrv-collecting")
    sim.run(sim.config.HRV_COLLECTION_DURATION_S - 12 + 0.5, speed=4)
    sim.run(3)
    shot("hrv-results")

    sim.select()
    sim.run(0.6)
    sim.down()
    sim.run(0.6)
    sim.select()
    sim.run(1.5)
    shot("history-list")
    sim.select()
    sim.run(3)
    shot("history-detail")
    sim.select()
    sim.run(0.6)
    sim.up()
    sim.run(1.5)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--screens", type=Path, help="save one PNG per screen here")
    parser.add_argument("--frames", type=Path, help="save every frame and frames.txt here")
    parser.add_argument("--scale", type=int, default=6, help="screen pixels per OLED pixel")
    parser.add_argument("--bpm", type=float, default=72.0, help="pulse of the synthetic signal")
    parser.add_argument("--panel", choices=sorted(oled_emulator.PANELS), default="colour",
                        help="colours of the preview")
    args = parser.parse_args()

    sim = Simulator(bpm=args.bpm)
    shots = {}
    tour(sim, lambda name: shots.__setitem__(name, sim.oled.frames[-1]))

    if args.screens:
        args.screens.mkdir(parents=True, exist_ok=True)
        for name, frame in shots.items():
            (args.screens / f"{name}.png").write_bytes(oled_emulator.to_png(frame, scale=args.scale, panel=args.panel))
        print(f"{len(shots)} screens in {args.screens}")

    if args.frames:
        args.frames.mkdir(parents=True, exist_ok=True)
        lines = []
        end_ms = sim._video_ms
        for i, (at_ms, frame) in enumerate(sim.frames):
            name = f"{i:05d}.png"
            (args.frames / name).write_bytes(oled_emulator.to_png(frame, scale=args.scale, panel=args.panel))
            next_ms = sim.frames[i + 1][0] if i + 1 < len(sim.frames) else end_ms
            lines += [f"file '{name}'", f"duration {max(next_ms - at_ms, 1) / 1000:.3f}"]
        lines.append(f"file '{len(sim.frames) - 1:05d}.png'")
        (args.frames / "frames.txt").write_text("\n".join(lines) + "\n")
        print(f"{len(sim.frames)} frames, {end_ms / 1000:.1f} s, in {args.frames}")

    if not (args.screens or args.frames):
        print(f"{len(sim.frames)} frames over {sim._video_ms / 1000:.1f} s; final state {sim.state}")


if __name__ == "__main__":
    main()
