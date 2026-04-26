"""All settings for iPulse: pins, timing, and signal thresholds."""

PPG_ADC_PIN         = 26
LED_HEARTBEAT_PIN   = 22

SAMPLE_RATE_HZ      = 250
FIFO_CAPACITY       = 500
ADC_MIDPOINT        = 32768

MIN_BPM                 = 30
MAX_BPM                 = 220
REFRACTORY_PERIOD_MS    = int(60_000 / MAX_BPM)
ENVELOPE_SETTLE_MS      = int(60_000 / MIN_BPM)   # one full pulse at the slowest rate
PEAK_THRESHOLD_RATIO    = 0.65
HYSTERESIS_RATIO        = 0.7
ENVELOPE_DECAY          = 0.9995
BEAT_AVERAGE_COUNT      = 6
SIGNAL_MIN_RANGE        = 500
PPI_BUFFER_MAX          = 256

PPG_WAVEFORM_COLS       = 97     # ends at x=97, left of the divider at x=98
PPG_WAVEFORM_DECIMATION = 10     # samples averaged per column: 97 columns show 3.9 s
PPG_WAVEFORM_Y_TOP      = 16
PPG_WAVEFORM_Y_BOTTOM   = 54

HRV_COLLECTION_DURATION_S   = 30
MIN_PPI_COUNT               = 20

HISTORY_FILE            = "hrv_history.json"
MAX_HISTORY_ENTRIES     = 10
PROFILE_FILE            = "profile.json"
PROFILE_NAME_MAX_LEN    = 20

TIMEZONE_OFFSET_H   = 3

SPINNER_STEP_MS     = 200
