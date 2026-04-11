"""Pytest tests for HeartRateSensor beat detection. Run with: pytest tests/test_heart_rate_sensor.py"""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support.hardware_stubs import (  # noqa: E402
    ensure_import_paths,
    install_fake_clock,
    install_hardware_stubs,
)
from support.synthetic_ppg import ppg_sample  # noqa: E402


@pytest.fixture
def rig():
    ensure_import_paths()
    install_hardware_stubs()
    clock_ms = install_fake_clock()
    sys.modules.pop("heart_rate_sensor", None)

    import config
    import heart_rate_sensor

    sensor = heart_rate_sensor.HeartRateSensor()
    period_ms = 1000.0 / config.SAMPLE_RATE_HZ

    def feed(seconds, bpm=70.0, amplitude=8000):
        for _ in range(int(config.SAMPLE_RATE_HZ * seconds)):
            clock_ms[0] += period_ms
            sample = ppg_sample(clock_ms[0] / 1000.0, bpm=bpm, amplitude=amplitude)
            sensor._update_envelope(sample)
            sensor._update_waveform(sample)
            sensor._detect_beat(sample)

    return sensor, feed, config


@pytest.mark.parametrize("bpm", [50, 70, 120])
def test_bpm_follows_the_signal(rig, bpm):
    sensor, feed, _ = rig
    feed(10, bpm=bpm)
    assert abs(sensor.current_bpm - bpm) <= 2


def test_intervals_match_the_beat_period(rig):
    sensor, feed, _ = rig
    feed(10, bpm=60)
    intervals = sensor.get_ppi_list()[2:]
    assert intervals
    assert all(abs(p - 1000) <= 8 for p in intervals)


def test_a_flat_signal_gives_no_beats(rig):
    sensor, feed, _ = rig
    feed(5, amplitude=100)
    assert sensor.beat_count == 0
    assert sensor.current_bpm == 0
    assert sensor.get_ppi_list() == []


def test_beat_count_is_one_more_than_the_intervals(rig):
    sensor, feed, _ = rig
    feed(6, bpm=70)
    assert sensor.beat_count == len(sensor.get_ppi_list()) + 1


def test_clear_ppi_resets_the_count_and_the_intervals(rig):
    sensor, feed, _ = rig
    feed(5)
    sensor.clear_ppi()
    assert sensor.beat_count == 0
    assert sensor.get_ppi_list() == []


def test_the_interval_list_stays_bounded(rig, monkeypatch):
    sensor, feed, config = rig
    monkeypatch.setattr(config, "PPI_BUFFER_MAX", 20)
    feed(30, bpm=120)
    assert len(sensor.get_ppi_list()) == 20


def test_intervals_are_exact_when_samples_are_processed_in_bursts(rig):
    """On the device the FIFO is drained in bursts after each screen redraw.
    Beat timing must come from the sample count, not from when a burst runs."""
    sensor, _, config = rig
    burst = []
    for i in range(config.SAMPLE_RATE_HZ * 10):
        burst.append(ppg_sample(i / config.SAMPLE_RATE_HZ, bpm=75.0))
        if len(burst) == 60:
            for sample in burst:
                sensor._fifo.put(sample)
            sensor.process()
            burst = []
    intervals = sensor.get_ppi_list()[2:]
    assert intervals
    assert all(abs(p - 800) <= 8 for p in intervals)


def _peaks(ys):
    """Columns where the trace tops out (smallest y), ignoring the smaller
    dicrotic bump that follows each systolic peak."""
    top, span = min(ys), max(ys) - min(ys)
    found = []
    for i in range(1, len(ys) - 1):
        if ys[i] < ys[i - 1] and ys[i] <= ys[i + 1] and ys[i] <= top + span // 4:
            if not found or i - found[-1] > 8:
                found.append(i)
    return found


def test_the_waveform_spans_several_beats(rig):
    """97 columns at 25 per second show 3.9 s, so a 75 BPM pulse shows about 5 beats."""
    sensor, feed, config = rig
    feed(8, bpm=75)
    ys = sensor.waveform
    assert len(ys) == config.PPG_WAVEFORM_COLS
    assert all(config.PPG_WAVEFORM_Y_TOP <= y <= config.PPG_WAVEFORM_Y_BOTTOM for y in ys)
    assert 4 <= len(_peaks(ys)) <= 6


def test_the_waveform_is_flat_with_no_finger(rig):
    sensor, feed, config = rig
    feed(3, amplitude=100)
    assert len(set(sensor.waveform)) == 1


@pytest.mark.parametrize("bpm", [55, 72, 110])
def test_no_interval_is_skewed_while_the_envelope_settles(rig, bpm):
    """start() resets the envelope, so the first crossing comes early in the
    pulse. Every interval recorded after a start must still match the pulse."""
    sensor, _, config = rig
    sensor.start()
    sensor.clear_ppi()
    period_ms = 60_000 / bpm
    for i in range(config.SAMPLE_RATE_HZ * 12):
        sensor._fifo.put(ppg_sample(0.37 + i / config.SAMPLE_RATE_HZ, bpm=bpm))
        sensor.process()
    intervals = sensor.get_ppi_list()
    assert len(intervals) >= 8
    assert all(abs(p - period_ms) <= 8 for p in intervals), intervals
    assert sensor.beat_count == len(intervals) + 1


def test_breathing_variation_comes_through_in_the_intervals(rig):
    """A pulse swinging 67 to 77 BPM with each breath must show that swing
    in its intervals, or HRV analysis would have nothing to measure."""
    from support.synthetic_ppg import BreathingPulse

    sensor, _, config = rig
    pulse = BreathingPulse(config.SAMPLE_RATE_HZ, bpm=72.0, swing_bpm=5.0)
    for _ in range(config.SAMPLE_RATE_HZ * 30):
        sensor._fifo.put(pulse.next())
        sensor.process()
    intervals = sensor.get_ppi_list()
    assert len(intervals) >= 30
    assert all(60_000 / 78 - 8 <= p <= 60_000 / 66 + 8 for p in intervals)
    assert max(intervals) - min(intervals) >= 80
