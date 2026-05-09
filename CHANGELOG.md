# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [1.0.0] - 2026-05-09

### Added

- PPG sampling at 250 Hz from the RP2040 PIO timer, with an interrupt-safe FIFO between the timer and the main loop.
- Beat detection with an adaptive envelope, hysteresis, a refractory period and a settling window, timed by sample count, with a rolling BPM, a heartbeat LED and a scrolling waveform buffer.
- Local HRV analysis: mean PPI, mean HR, RMSSD and SDNN.
- Heart state from RMSSD against the age and gender norms of Nunan et al. (2010): Excellent, Good, Normal, Stressed or Fatigued.
- User profile (name, age, gender and patient ID) stored on the device.
- History of the last 10 measurements, stored as JSON with timestamps.
- OLED screens for every part of the device, with bitmap icons, a scrolling menu and a live waveform, checked pixel by pixel against MicroPython's own font.
- WiFi, NTP and MQTT: heart rate and HRV publishing, patient registration and records through the database topics, and Kubios analysis through the MQTT proxy.
- Menu state machine with rotary encoder and button input: heart rate, HRV analysis, history, Kubios, first-boot profile setup and settings, still working offline when the network is down.
- Robot Framework acceptance tests for the heart rate, HRV and history flows.
- Benchmarks for the per-sample signal processing and the HRV analysis, against time budgets taken from the sample rate.
- `tools/simulate.py`, which runs the firmware on a PC with an emulated OLED and a synthetic pulse, and saves its screens and frames.
- `upload.sh` and `project.toml` for deploying to the Pico W with mpremote.
- GitHub Actions workflow that compiles, lints with pyflakes and runs every test suite on push and pull request.
- README covering the hardware, wiring, configuration, signal processing, HRV metrics, MQTT topics, tests and the simulator.

[Unreleased]: https://github.com/DevBytAmir/iPulse/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/DevBytAmir/iPulse/releases/tag/v1.0.0
