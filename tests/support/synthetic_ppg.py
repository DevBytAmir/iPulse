"""Synthetic PPG signals, for testing the firmware on a PC without a sensor."""

import math


def ppg_sample(t_seconds: float, bpm: float = 70.0, baseline: int = 32768, amplitude: int = 8000) -> int:
    """One ADC-range sample of a cubed sine wave at `bpm`.

    The cube gives a sharper systolic peak than a plain sine. Keep
    `amplitude` above config.SIGNAL_MIN_RANGE so beat detection engages.
    """
    freq_hz = bpm / 60.0
    wave = math.sin(2 * math.pi * freq_hz * t_seconds)
    return int(baseline + amplitude * wave**3)


def ppg_window(sample_rate_hz: int, seconds: float, bpm: float = 70.0, baseline: int = 32768, amplitude: int = 8000) -> list:
    """A full list of samples for `seconds` at `sample_rate_hz`."""
    n = int(sample_rate_hz * seconds)
    return [
        ppg_sample(i / sample_rate_hz, bpm=bpm, baseline=baseline, amplitude=amplitude)
        for i in range(n)
    ]


class BreathingPulse:
    """A pulse whose rate rises and falls with breathing, like a real heart.

    The rate swings `swing_bpm` either side of `bpm` once per breath
    (respiratory sinus arrhythmia), which gives realistic beat-to-beat
    variation. Call next() once per sample.
    """

    def __init__(self, sample_rate_hz: int, bpm: float = 72.0, swing_bpm: float = 5.0,
                 breaths_per_min: float = 12.0, baseline: int = 32768, amplitude: int = 8000):
        self._dt = 1.0 / sample_rate_hz
        self._bpm, self._swing = bpm, swing_bpm
        self._breath_hz = breaths_per_min / 60.0
        self._baseline, self._amplitude = baseline, amplitude
        self._t = 0.0
        self._phase = 0.0

    def next(self) -> int:
        rate = self._bpm + self._swing * math.sin(2 * math.pi * self._breath_hz * self._t)
        self._phase += rate / 60.0 * self._dt
        self._t += self._dt
        wave = math.sin(2 * math.pi * self._phase)
        return int(self._baseline + self._amplitude * wave**3)
