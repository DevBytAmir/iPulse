"""Pytest tests for NetworkManager with WiFi and the MQTT broker faked.

Run with: pytest tests/test_network_manager.py
"""
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from support.hardware_stubs import ensure_import_paths, install_fake_clock  # noqa: E402

MAC = bytes([0xA1, 0xB2, 0xC3, 0xD4, 0xE5, 0xF6])


class FakeWlan:
    def __init__(self, *args):
        self.connected = True

    def active(self, *args):
        pass

    def isconnected(self):
        return self.connected

    def connect(self, *args):
        pass

    def config(self, key):
        return MAC


class FakeBroker:
    """An MQTT client that records traffic and answers requests on check_msg()."""

    instances = []

    def __init__(self, client_id, server, port=0):
        self.published = []
        self.subscribed = []
        self.callback = None
        self.reply = None
        self.fail_publish = 0
        self.fail_subscribe = False
        FakeBroker.instances.append(self)

    def connect(self):
        pass

    def set_callback(self, callback):
        self.callback = callback

    def subscribe(self, topic):
        if self.fail_subscribe:
            raise OSError("broker gone")
        self.subscribed.append(topic)

    def publish(self, topic, payload):
        if self.fail_publish:
            self.fail_publish -= 1
            raise OSError("broker gone")
        self.published.append((topic, json.loads(payload)))

    def check_msg(self):
        if self.reply is not None:
            topic, message = self.reply
            self.callback(topic, json.dumps(message).encode())


@pytest.fixture
def net(monkeypatch):
    ensure_import_paths()
    clock_ms = install_fake_clock()
    sys.modules["utime"].sleep_ms = lambda ms: clock_ms.__setitem__(0, clock_ms[0] + ms)

    network = types.ModuleType("network")
    network.STA_IF = 0
    network.WLAN = FakeWlan
    ntptime = types.ModuleType("ntptime")
    ntptime.settime = lambda: None
    umqtt = types.ModuleType("lib.umqtt.simple")
    umqtt.MQTTClient = FakeBroker
    for name, module in (("network", network), ("ntptime", ntptime), ("lib.umqtt.simple", umqtt)):
        monkeypatch.setitem(sys.modules, name, module)
    sys.modules.pop("network_manager", None)
    FakeBroker.instances = []

    import network_manager

    manager = network_manager.NetworkManager()
    assert manager.connect_wifi()
    assert manager.connect_mqtt()
    return manager, FakeBroker.instances[-1]


def kubios_reply(status="ok", mac="A1B2C3D4E5F6"):
    return ("kubios/response", {
        "mac": mac,
        "data": {"status": status, "analysis": {
            "mean_hr_bpm": 71.94, "mean_rr_ms": 834.04, "rmssd_ms": 40.26,
            "sdnn_ms": 47.71, "sns_index": -0.41234, "pns_index": 0.85678,
        }},
    })


def test_the_mac_address_is_upper_case_hex(net):
    manager, _ = net
    assert manager.get_mac_str() == "A1B2C3D4E5F6"


def test_heart_rate_is_published_with_the_patient(net):
    manager, broker = net
    manager.publish_hr(72, patient_name="AB")
    assert broker.published == [("iPulse/heart_rate", {"patient": "AB", "bpm": 72})]


def test_nothing_is_sent_while_offline(net):
    manager, broker = net
    manager._mqtt_ok = False
    manager.publish_hr(72)
    manager.publish_hrv({"mean_hr": 70})
    manager.db_add_record({"mean_hr": 70})
    assert broker.published == []
    assert manager.kubios_analyze([800] * 30) is None
    assert manager.db_register_patient("AB") is None


def test_a_record_carries_optional_fields_only_when_present(net):
    manager, broker = net
    manager.db_add_record({"mean_hr": 70, "rmssd": 41.0, "sns": 0.5}, patient_id=7)
    topic, payload = broker.published[-1]
    assert topic == "database/records/add"
    assert payload["patient_id"] == 7 and payload["rmssd"] == 41.0 and payload["sns"] == 0.5
    assert "sdnn" not in payload and "pns" not in payload


def test_kubios_results_are_parsed_and_rounded(net):
    manager, broker = net
    broker.reply = kubios_reply()
    result = manager.kubios_analyze([812.6, 840.2, 799.9])
    assert broker.published[0][1]["data"] == [812, 840, 799]
    assert result == {"mean_hr": 71.9, "mean_ppi": 834.0, "rmssd": 40.3,
                      "sdnn": 47.7, "sns": -0.412, "pns": 0.857}


def test_a_failed_kubios_analysis_gives_none(net):
    manager, broker = net
    broker.reply = kubios_reply(status="error")
    assert manager.kubios_analyze([800] * 30) is None


def test_a_reply_for_another_device_times_out(net):
    manager, broker = net
    broker.reply = kubios_reply(mac="000000000000")
    ticks = []
    assert manager.kubios_analyze([800] * 30, progress_callback=lambda: ticks.append(1)) is None
    assert ticks, "the spinner should keep moving while it waits"


def test_patient_registration_returns_the_new_id(net):
    manager, broker = net
    broker.reply = ("database/response", {"mac": "A1B2C3D4E5F6", "message": "OK", "data": 42})
    assert manager.db_register_patient("AB") == 42
    assert broker.published[0] == ("database/patients/add", {"mac": "A1B2C3D4E5F6", "patient_name": "AB"})


def test_a_dropped_broker_during_a_request_gives_none(net):
    manager, broker = net
    broker.fail_subscribe = True
    assert manager.kubios_analyze([800] * 30) is None
    assert manager.db_register_patient("AB") is None
    assert not manager.is_mqtt_connected


def test_publishing_reconnects_once_after_a_dropped_connection(net):
    manager, broker = net
    broker.fail_publish = 1
    manager.publish_hr(70)
    reconnected = FakeBroker.instances[-1]
    assert reconnected is not broker
    assert reconnected.published == [("iPulse/heart_rate", {"patient": "Patient", "bpm": 70})]


def test_the_kubios_client_needs_wifi_and_mqtt(net):
    from kubios_client import KubiosClient

    manager, _ = net
    client = KubiosClient(network=manager)
    assert client.is_available()
    manager._mqtt_ok = False
    assert not client.is_available()


def test_the_kubios_client_passes_the_request_through(net):
    from kubios_client import KubiosClient

    manager, broker = net
    broker.reply = kubios_reply()
    result = KubiosClient(network=manager).analyze([800, 810, 790])
    assert result["rmssd"] == 40.3
    assert broker.published[0][0] == "kubios/request"
