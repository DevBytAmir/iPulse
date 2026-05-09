<div align="center">

# iPulse

### Heart rate and HRV monitor for the Raspberry Pi Pico W

[![Release](https://img.shields.io/github/v/release/DevBytAmir/iPulse?style=for-the-badge&color=FF8C00&labelColor=1a1a1a)](https://github.com/DevBytAmir/iPulse/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-3DDC97?style=for-the-badge&labelColor=1a1a1a)](LICENSE)
[![Tests](https://img.shields.io/github/actions/workflow/status/DevBytAmir/iPulse/tests.yml?branch=main&style=for-the-badge&label=Tests&labelColor=1a1a1a)](https://github.com/DevBytAmir/iPulse/actions/workflows/tests.yml)
<br/>
[![Platform](https://img.shields.io/badge/Platform-Raspberry%20Pi%20Pico%20W-455A64?style=for-the-badge&labelColor=1a1a1a)](#hardware-requirements)
[![Runtime](https://img.shields.io/badge/Runtime-MicroPython-2f6f9f?style=for-the-badge&labelColor=1a1a1a)](#deployment)
[![Sampling](https://img.shields.io/badge/Sampling-250%20Hz-1f7a5a?style=for-the-badge&labelColor=1a1a1a)](#signal-processing)

A standalone heart rate and Heart Rate Variability (HRV) monitor built on the Raspberry Pi Pico W. iPulse samples a PPG sensor at 250 Hz using the RP2040 PIO hardware timer, detects heartbeats in real time, and displays a live waveform on an SSD1306 OLED display. Results are classified against clinical reference data and optionally uploaded to an MQTT broker or Kubios Cloud for advanced analysis.

<img src="media/tour.gif" width="512" alt="The iPulse OLED: splash, main menu, live heart rate with a scrolling pulse waveform, a 30-second HRV recording, its results, and the history entry it saved">

<sub>The firmware running unchanged in <a href="#simulator">the PC simulator</a>, with a synthetic pulse, with white text and blue lines. The HRV recording is sped up 4×.</sub>

</div>

> **Not a medical device.** iPulse is a personal/educational hardware project. It is not certified, cleared, or intended for medical diagnosis, treatment, or monitoring of any health condition. Readings should not be relied on for clinical decisions.


## Table of Contents

1. [Features](#features)
2. [Hardware Requirements](#hardware-requirements)
3. [Wiring](#wiring)
4. [Project Structure](#project-structure)
5. [Configuration](#configuration)
6. [Deployment](#deployment)
7. [Usage](#usage)
8. [Signal Processing](#signal-processing)
9. [HRV Metrics](#hrv-metrics)
10. [Heart State Interpretation](#heart-state-interpretation)
11. [Kubios Cloud Integration](#kubios-cloud-integration)
12. [Network & MQTT](#network--mqtt)
13. [Testing](#testing)
14. [Architecture Notes](#architecture-notes)


## Features

**Measuring**
- Interrupt-driven PPG sampling at 250 Hz from the RP2040 PIO timer, through a FIFO to the main loop
- Live BPM with a scrolling pulse waveform, and an LED that blinks with each beat (GP22, PWM-dimmable)
- 30-second HRV analysis on the device: mean PPI, mean HR, RMSSD and SDNN
- Heart state from RMSSD against age and gender norms: Excellent, Good, Normal, Stressed or Fatigued

**On the device**
- OLED menu with bitmap icons and a scrollbar: Measure HR, HRV Analysis, History, Kubios, Settings
- Rotary encoder with push-to-select, plus a three-button fallback
- Profile (name, age, gender, patient ID) set up on first boot and editable field by field
- History of the last 10 measurements with NTP timestamps, kept in JSON
- Splash screen with a contrast fade-in, and a full device reset in Settings

**Connected (optional)**
- WiFi with heart rate and HRV results published over MQTT
- Patient registration and records through MQTT database topics
- Kubios Cloud analysis with the SNS and PNS autonomic indices
- Works fully offline when the network is unavailable


## Hardware Requirements

| Component | Specification |
|-----------|---------------|
| Raspberry Pi Pico W | MicroPython firmware ≥ 1.20 |
| PPG sensor | Analog output (e.g. Crowtail Pulse Sensor) |
| SSD1306 OLED | 128 × 64 pixels, I2C interface |
| LED | Any colour; requires external 220 Ω current-limiting resistor |
| Push buttons | 3 × normally-open momentary; internal pull-ups used |
| Rotary encoder | Quadrature A/B outputs with integrated push switch; internal pull-ups used |


## Wiring

```
Pico W Pin    Signal             Connected to
-----------   ----------------   --------------------------------
GP26 (ADC0)   PPG analog input   PPG sensor signal output
GP14 (SDA)    I2C data           OLED SDA
GP15 (SCL)    I2C clock          OLED SCL
GP7           Button UP          Push button → GND
GP9           Button DOWN        Push button → GND
GP8           Button SELECT      Push button → GND
GP10          Rotary A           Encoder A → GND switching
GP11          Rotary B           Encoder B → GND switching
GP12          Rotary PUSH        Encoder push switch → GND
GP22          LED heartbeat      LED anode (cathode → 220 Ω → GND)
3V3           VCC                OLED VCC, PPG sensor VCC
GND           Ground             Common ground
```

> All pin assignments can be changed in `src/config.py` without modifying any other file.


## Project Structure

```
iPulse/
├── boot.py                       MicroPython early-boot (adds /src to sys.path)
├── main.py                       Application entry point (Application class)
├── upload.sh                     One-command deployment script (mpremote)
├── tools/simulate.py             Runs the firmware on a PC with an emulated OLED
├── requirements-dev.txt          Dev dependencies (pytest, pytest-benchmark, robotframework, pyflakes)
├── project.toml                  Project metadata and mpremote deploy manifest
├── CHANGELOG.md                  Release changelog
│
├── src/
│   ├── config.py                 Pins, timing, thresholds, WiFi and MQTT settings
│   ├── icons.py                  MONO_HLSB bitmap data (heart, wave, clock, cloud, gear, logo)
│   ├── profile_manager.py        Persistent name/age/gender/patient ID profile (profile.json)
│   ├── hrv_interpreter.py        RMSSD heart state classifier (Nunan 2010 norms)
│   ├── display_manager.py        All OLED screen rendering (23 screen methods)
│   ├── heart_rate_sensor.py      PPG acquisition and beat detection
│   ├── hrv_analysis.py           Local HRV calculations (mean PPI, mean HR, RMSSD, SDNN)
│   ├── history_manager.py        JSON measurement history, up to 10 entries
│   ├── network_manager.py        WiFi, NTP, MQTT, Kubios proxy, database API
│   ├── kubios_client.py          Kubios Cloud MQTT proxy wrapper
│   └── menu_controller.py        Application state machine, 21 states
│
├── lib/
│   ├── fifo.py                   Interrupt-safe circular buffer (ISR ↔ main loop)
│   ├── led.py                    PWM-dimmable LED driver
│   ├── piotimer.py               RP2040 PIO-based hardware timer (250 Hz)
│   ├── ssd1306.py                SSD1306 OLED driver (I2C + SPI)
│   └── umqtt/
│       └── simple.py             Lightweight MQTT client for MicroPython
│
├── tests/
│   ├── test_heart_rate_sensor.py     Unit tests for beat detection and BPM
│   ├── test_hrv_analyzer.py          Unit tests for HRVAnalyzer
│   ├── test_hrv_interpreter.py       Unit tests for HRVInterpreter
│   ├── test_profile_manager.py       Unit tests for ProfileManager
│   ├── test_history_manager.py       Unit tests for HistoryManager
│   ├── test_network_manager.py       Unit tests for MQTT, Kubios and database messages
│   ├── test_display_manager.py       Checks that every screen fits the 128 x 64 OLED
│   ├── test_performance_benchmark.py Timing-budget benchmarks for the signal-processing hot path
│   ├── test_simulator.py             Smoke test for tools/simulate.py
│   ├── support/                      Hardware stubs, emulated OLED and synthetic PPG shared across suites
│   └── robot/                        Robot Framework acceptance suite for the HR/HRV flows
│
└── .github/workflows/tests.yml   CI: runs the full test suite on every push and pull request
```


## Configuration

Edit `src/config.py` before deploying. Site-specific values:

```python
# WiFi credentials
WIFI_SSID     = "your_network_name"
WIFI_PASSWORD = "your_password"

# MQTT broker (local IP of your broker)
MQTT_BROKER   = "192.168.x.x"

# Device identity used in database registration
DEVICE_NAME   = "iPulse"
```

Patient identity is collected on device during first boot and stored in `profile.json`, together with optional age, gender, and database patient ID. All hardware pin numbers, sampling rate, HRV thresholds, MQTT topics, timeout values, and timing constants are centrally controlled from `config.py` using named constants.


## Deployment

Connect the Pico W via USB, then run:

```bash
./upload.sh
```

This creates the required directories, uploads all files in the correct order, and resets the device. Requires [`mpremote`](https://docs.micropython.org/en/latest/reference/mpremote.html) installed on the host.


## Usage

### Input Reference

All navigation is available through the rotary encoder. The three tactile buttons provide the same controls as a fallback.

| Input | Context | Action |
|-------|---------|--------|
| Rotary clockwise | Menus and selectors | Move cursor down / next item / increase where applicable |
| Rotary counter-clockwise | Menus and selectors | Move cursor up / previous item / back where applicable |
| Rotary push | Menus and prompts | Confirm / enter / start |
| UP button | Menus and prompts | Move up / go back / cancel |
| DOWN button | Menus and prompts | Move down / next item |
| SELECT button | Menus and prompts | Confirm / enter / start |
| Rotary push, SELECT, or UP | Heart-rate measurement | Stop measurement |
| UP button or rotary counter-clockwise | HRV/Kubios collection | Cancel collection |
| Rotary push, SELECT, or UP | Results screen | Return to main menu |

During name entry, the rotary encoder is the primary control: turn to scroll through `A-Z`, space, `DEL`, and `OK`; push to add the highlighted character or select the command.

### Main Menu

Navigate with the rotary encoder or UP/DOWN buttons. A scrollbar on the right indicates when more items are available below.

| # | Option | Description |
|---|--------|-------------|
| 1 | Measure HR | Continuous heart rate with live scrolling PPG waveform |
| 2 | HRV Analysis | 30-second collection → local metrics + heart state |
| 3 | History | Browse up to 10 past HRV measurements |
| 4 | Kubios | 30-second collection → cloud analysis with SNS/PNS indices |
| 5 | Settings | Edit profile or perform full device reset |

### First Boot

On first power-up (or after a full reset), the device prompts for a user profile:

1. **Name screen**: rotate to select letters, space, `DEL`, or `OK`; press the encoder or SELECT to add a character or confirm. Names are stored up to 20 characters.
2. **Age screen**: rotate or use UP/DOWN to scroll from 15 to 99. Select the top "Skip" item to leave age and gender unset. Press the encoder or SELECT to confirm.
3. **Gender screen**: rotate or press DOWN to toggle Male/Female. Press the encoder or SELECT to confirm. UP skips gender while preserving the saved name and age.

The profile is used for MQTT payloads, history labels, database patient registration, and personalised heart state interpretation. The device works without age or gender, using population-average reference values for HRV classification when those fields are missing.


## Signal Processing

All signal processing runs in the main loop after draining the interrupt-driven FIFO. No computation occurs inside the ISR.

### Adaptive Amplitude Envelope

The peak-to-peak signal range is tracked continuously with a leaky max/min follower. The decay constant α = 0.9995 per sample at 250 Hz gives a time constant of τ = 1 / ((1 − α) × f_s) = 1 / (0.0005 × 250) **≈ 8 seconds**, which follows slow baseline drift without suppressing heartbeat peaks.

```
sig_max[n] = sample[n]                               if sample[n] > sig_max[n-1]
           = α·sig_max[n-1] + (1-α)·sample[n]       otherwise

sig_min[n] = sample[n]                               if sample[n] < sig_min[n-1]
           = α·sig_min[n-1] + (1-α)·sample[n]       otherwise

where α = 0.9995,  f_s = 250 Hz
```

The envelope is considered valid only when `Δ = sig_max − sig_min > 500` (raw ADC units). Below this threshold, no finger is assumed to be present.

### Beat Detection

A systolic peak is detected using a dual-threshold (hysteresis) comparator plus a hard refractory period:

```
Δ              = sig_max − sig_min          (signal amplitude range)
high_threshold = sig_min + Δ × 0.65        (rising-edge trigger)
low_threshold  = sig_min + Δ × 0.455       (falling-edge reset = 0.65 × 0.7)

Refractory period = ⌊60,000 / 220⌋ = 272 ms  (enforces MAX_BPM = 220)
```

A beat is registered when:
1. The signal rises **above** `high_threshold`,
2. At least 272 ms have elapsed since the previous beat, and
3. At least 2 s have passed since sampling started (one full pulse at `MIN_BPM = 30`).

The third rule matters because `start()` resets the envelope. Until it has seen a whole pulse, the threshold sits too low, the first peak fires early, and the first interval would come out up to 150 ms too long. One such interval is enough to push RMSSD from 3 ms to 27 ms on a perfectly steady pulse.

The detector resets only when the signal falls **below** `low_threshold`, preventing a single broad systolic peak from being counted twice.

### Rolling BPM

Each confirmed beat records the time elapsed since the previous beat as a peak-to-peak interval (PPI). The time comes from counting samples, not from the clock, so an interval is exact to one sample (4 ms) even when the main loop drains the FIFO in a burst after a screen redraw:

```
PPI_n = (i_n − i_{n-1}) × 1000 / 250   (ms between the sample indices of consecutive beats)
BPM   = 60,000 / mean(PPI_{last 6})    (rolling average over BEAT_AVERAGE_COUNT = 6)
```

The result is accepted only when `30 ≤ BPM ≤ 220`.

### Waveform Pixel Mapping

Every 10 samples are averaged into one column, so the 97 columns show the last 3.9 seconds, about five beats at rest. Each column is scaled to the 97 × 38-pixel display strip (x = 0 to 97, y = 16 to 54), left of the BPM panel and above the footer:

```
display_range = y_bottom − y_top = 54 − 16 = 38 pixels
y = y_bottom − ⌊(sample − sig_min) × display_range / Δ⌋
  = 54 − ⌊(sample − sig_min) × 38 / Δ⌋

clamped to [16, 54]
```

When no finger is detected (Δ < 500), all samples are mapped to the midpoint y = 35.


## HRV Metrics

All HRV calculations run locally on the Pico W with no cloud dependency. Let **N** denote the number of PPI values collected.

| Metric | Formula | Description |
|--------|---------|-------------|
| Mean PPI | PPĪ = (1/N) Σ PPI_i | Arithmetic mean of all PPI values (ms) |
| Mean HR | HR = 60,000 / PPĪ | Mean heart rate (BPM) |
| RMSSD | √( (1/(N−1)) Σ (PPI_{i+1} − PPI_i)² ) | Root mean square of successive differences, the primary short-term variability and stress indicator |
| SDNN | √( (1/N) Σ (PPI_i − PPĪ)² ) | Standard deviation of all PPI intervals, overall variability |

```
RMSSD = sqrt( mean( (PPI[1]-PPI[0])², (PPI[2]-PPI[1])², …, (PPI[N-1]-PPI[N-2])² ) )

SDNN  = sqrt( mean( (PPI[0]-PPĪ)², (PPI[1]-PPĪ)², …, (PPI[N-1]-PPĪ)² ) )
```

A minimum of **N = 20** PPI values (~20 seconds at 60 BPM) is required for a valid result. The collection window is 30 seconds.

---

## Heart State Interpretation

After an HRV Analysis, the results screen displays a heart state label derived from RMSSD using age- and gender-specific reference thresholds from **Nunan et al. (2010)** normative database.

| Label | Meaning |
|-------|---------|
| **Excellent** | Very high HRV, strong recovery and parasympathetic activity |
| **Good** | Above-average HRV, well-rested and low physiological stress |
| **Normal** | HRV within the expected range for your age and gender |
| **Stressed** | Below-average HRV, possible fatigue or elevated sympathetic activity |
| **Fatigued** | Low HRV, consider rest; may indicate overtraining or illness |

Thresholds are personalised when age and gender are set. Without age and gender, the device falls back to 36–45 year male population averages.

### RMSSD Reference Thresholds

| Age | Gender | Fatigued | Stressed | Normal | Good | Excellent |
|-----|--------|----------|----------|--------|------|-----------|
| 15–25 | Male | < 20 ms | 20–34 | 35–54 | 55–79 | ≥ 80 |
| 15–25 | Female | < 25 ms | 25–39 | 40–59 | 60–84 | ≥ 85 |
| 26–35 | Male | < 18 ms | 18–29 | 30–49 | 50–74 | ≥ 75 |
| 26–35 | Female | < 23 ms | 23–34 | 35–54 | 55–79 | ≥ 80 |
| 36–45 | Male | < 15 ms | 15–24 | 25–44 | 45–69 | ≥ 70 |
| 36–45 | Female | < 20 ms | 20–29 | 30–49 | 50–74 | ≥ 75 |
| 46–60 | Male | < 12 ms | 12–19 | 20–34 | 35–54 | ≥ 55 |
| 46–60 | Female | < 17 ms | 17–24 | 25–39 | 40–59 | ≥ 60 |
| 61+ | Male | < 10 ms | 10–16 | 17–29 | 30–44 | ≥ 45 |
| 61+ | Female | < 15 ms | 15–21 | 22–34 | 35–49 | ≥ 50 |

*Source: Nunan D, Sandercock GR, Brodie DA. A quantitative systematic review of normal values for short-term heart rate variability in healthy adults. Pacing Clin Electrophysiol. 2010.*


## Kubios Cloud Integration

The Kubios option performs a full frequency-domain analysis via a broker-hosted MQTT proxy:

1. Collects 30 seconds of PPI data.
2. Publishes a request to `kubios/request` (JSON with MAC address, PPI array, analysis type).
3. Waits up to 30 seconds for a response on `kubios/response` (MAC-matched).
4. Displays: mean HR, mean PPI, RMSSD, SDNN, **SNS index**, **PNS index**.
5. Saves the result to local history.

**SNS index** (Sympathetic Nervous System): higher values indicate more stress or activation.
**PNS index** (Parasympathetic Nervous System): higher values indicate more relaxation or recovery.

Requires an active WiFi and MQTT connection. If the request times out, the device shows an error and returns to the main menu without losing data.


## Network & MQTT

### Topics published by the device

| Topic | Payload | When |
|-------|---------|------|
| `iPulse/heart_rate` | `{"patient": "...", "bpm": N}` | Every BPM update during HR measurement |
| `iPulse/hrv` | `{"patient": "...", "mean_hr": N, ...}` | After each HRV analysis |
| `kubios/request` | `{"mac": "...", "type": "RRI", "data": [...]}` | Kubios analysis request |
| `database/devices/add` | `{"mac": "...", "device_name": "iPulse"}` | Once on startup |
| `database/patients/add` | `{"mac": "...", "patient_name": "..."}` | When a named profile is saved while MQTT is connected |
| `database/records/add` | `{"mac": "...", "timestamp": N, "mean_hr": N, ...}` | After HRV or Kubios analysis |

### Topics consumed by the device

| Topic | Payload | When |
|-------|---------|------|
| `kubios/response` | Kubios proxy response matched by MAC address | During Kubios analysis |
| `database/response` | Database response matched by MAC address | During patient registration |


## Testing

Every test suite runs on a PC with no hardware attached. `machine` and `utime` are stubbed, the network and broker are faked, and the OLED is emulated pixel for pixel with MicroPython's own drawing code and font.

```bash
pip install -r requirements-dev.txt
```

### Unit tests

Run every unit test and benchmark with pytest:

```bash
pytest tests/
```

| Test file | What it covers |
|-----------|---------------|
| `test_heart_rate_sensor.py` | BPM at 50, 70 and 120 BPM, exact intervals when samples arrive in bursts, no skewed interval while the envelope settles, breathing variation coming through, the waveform window, flat signals, the bounded interval list |
| `test_hrv_analyzer.py` | RMSSD/SDNN formulas, mean HR, rounding, minimum count enforcement |
| `test_hrv_interpreter.py` | All 10 age/gender bands, every threshold boundary, fallback paths, edge RMSSD values |
| `test_profile_manager.py` | Save/load/reset, boundary ages, None fields, corrupt/empty JSON, multi-instance persistence |
| `test_history_manager.py` | Newest-first ordering, cap enforcement, unique IDs, sns/pns passthrough, persistence, corrupt file handling |
| `test_network_manager.py` | MQTT payloads, Kubios parsing, timeouts, patient registration, offline mode, reconnects, a broker that drops mid-request |
| `test_display_manager.py` | Every screen draws, is pushed to the display, and keeps every lit pixel of its text inside 128 x 64, checked against MicroPython's own font |

### Performance benchmarks

```bash
pytest tests/test_performance_benchmark.py -v
```

Benchmarks the signal-processing hot path (`HeartRateSensor` per-sample processing and `HRVAnalyzer.compute()`) against time budgets derived from `config.SAMPLE_RATE_HZ` and the main loop's tick cadence, not arbitrary numbers.

### Acceptance tests

```bash
robot tests/robot/
```

Drives the full `MenuController` state machine through the HR measurement, local HRV analysis and history flows with hardware stubbed, verifying real state transitions end to end. It also checks that a steady pulse gives near-zero variability, that the waveform redraws at 20 frames a second while BPM is published once a second, and that the collection screen redraws only when its numbers change. See `tests/robot/AppLibrary.py` for the keyword library.

### Simulator

`tools/simulate.py` boots the real firmware on a PC: `MenuController`, `DisplayManager` and `HeartRateSensor` run unchanged, the ADC reads a synthetic pulse whose rate rises and falls with breathing, and a script presses the buttons. Every frame sent to the OLED is kept.

```bash
python3 tools/simulate.py --screens out/screens   # one PNG per screen
python3 tools/simulate.py --frames out/frames     # every frame, plus frames.txt for ffmpeg
python3 tools/simulate.py --screens out/blue --panel blue   # colour (default), blue or white
ffmpeg -f concat -i out/frames/frames.txt -vf fps=30 -pix_fmt yuv420p tour.mp4
```

| | | |
|:-:|:-:|:-:|
| ![Main menu with Measure HR highlighted](media/screens/main-menu.png) | ![Live heart rate at 72 BPM with five beats of waveform](media/screens/hr-measuring.png) | ![HRV recording 12 of 30 seconds in, 12 beats counted](media/screens/hrv-collecting.png) |
| ![HRV results: HR 72, PPI 831 ms, RMSSD 39.1, SDNN 39.4, state Normal](media/screens/hrv-results.png) | ![The saved history entry with the same numbers](media/screens/history-detail.png) | ![Splash screen](media/screens/splash.png) |

---

## Architecture Notes

### Interrupt-driven sampling

The PIO timer ISR fires at exactly 250 Hz. The handler does only two things: reads the ADC and calls `FIFO.put()`. All signal processing (envelope tracking, beat detection, BPM calculation) happens in the main loop by draining the FIFO.

### Non-blocking main loop

`MenuController.tick()` is called every ~4 ms. Sampling never waits on anything else: the timer interrupt keeps filling the FIFO whatever the main loop is doing. The only waits are network requests, which poll with a timeout and keep a spinner moving. Display refreshes are throttled: the live waveform every 50 ms, spinners every 200 ms, and collection screens only when the elapsed seconds or the beat count change. BPM goes out over MQTT at most once per second.

### State machine

21 discrete states in `MenuController._State`. Every state has a registered handler. Transitions are explicit and every state has a path back to `MAIN_MENU`, no dead ends.

### Graceful degradation

WiFi and MQTT are optional. The device operates fully offline for HR measurement, local HRV analysis, and history browsing. Network failures are non-fatal and silently skipped.

### Code conventions

- Every pin, timing and signal threshold is a named constant in `config.py`; only screen coordinates live in `display_manager.py`.
- All state in instance attributes, no module-level variables.
- Private methods and attributes prefixed with `_`.
- ISR handlers contain only flag writes or FIFO puts, no allocation, no I/O.

## License

This project is licensed under the **MIT License**.
See the [LICENSE](LICENSE) file for details.
