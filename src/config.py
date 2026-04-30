"""All settings for iPulse: pins, timing, network, and signal thresholds.

Edit the WiFi and MQTT values before deploying. Screen layout coordinates
live in display_manager.py; every other number the firmware uses is here.
"""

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

WIFI_SSID               = ""
WIFI_PASSWORD           = ""
WIFI_CONNECT_TIMEOUT_S  = 16

MQTT_BROKER     = ""
MQTT_PORT       = 1883
MQTT_CLIENT_ID  = "ipulse"

MQTT_TOPIC_HR   = "iPulse/heart_rate"
MQTT_TOPIC_HRV  = "iPulse/hrv"

MQTT_TOPIC_KUBIOS_REQUEST   = "kubios/request"
MQTT_TOPIC_KUBIOS_RESPONSE  = "kubios/response"
KUBIOS_RESPONSE_TIMEOUT_MS  = 30_000

MQTT_TOPIC_DB_DEVICES_ADD   = "database/devices/add"
MQTT_TOPIC_DB_PATIENTS_ADD  = "database/patients/add"
MQTT_TOPIC_DB_RECORDS_ADD   = "database/records/add"
MQTT_TOPIC_DB_RESPONSE      = "database/response"
DB_RESPONSE_TIMEOUT_MS      = 5_000

DEVICE_NAME     = "iPulse"

TIMEZONE_OFFSET_H   = 3

SPINNER_STEP_MS     = 200
