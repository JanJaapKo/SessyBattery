"""Unit tests for the Sessy Battery plugin."""

import json
import os

import capture_sessy_api
import plugin
import pytest


def test_p1_energy_counter_uses_p1_meter_type(monkeypatch):
    monkeypatch.setattr(plugin, "Devices", {})
    monkeypatch.setattr(plugin.Domoticz, "Units", [])

    plugin.SessyBatteryPlugin().createP1Units("P1")

    energy_unit = next(unit for unit in plugin.Domoticz.Units if unit.Unit == plugin.SessyBatteryPlugin.p1EnergyUnit)
    assert energy_unit.Type == 250
    assert energy_unit.Subtype == 1


def test_p1_energy_counters_use_p1_meter_value_format(monkeypatch):
    updates = []
    monkeypatch.setattr(plugin, "UpdateDevice", lambda *args: updates.append(args))

    plugin.SessyBatteryPlugin().updateP1Units(
        "P1",
        {
            "power_consumed_tariff1": 100,
            "power_consumed_tariff2": 200,
            "power_produced_tariff1": 10,
            "power_produced_tariff2": 20,
            "power_consumed": 50,
            "power_produced": 5,
        },
    )

    assert updates == [
        ("P1", plugin.SessyBatteryPlugin.p1PowerConsumedUnit, 0, "50"),
        ("P1", plugin.SessyBatteryPlugin.p1PowerProducedUnit, 0, "5"),
        ("P1", plugin.SessyBatteryPlugin.p1EnergyUnit, 0, "100;200;10;20;50;5"),
    ]


def test_capture_logs_http_response_without_credentials():
    import io
    import logging

    log_output = io.StringIO()
    logger = logging.getLogger("capture-test")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.StreamHandler(log_output)
    logger.addHandler(handler)

    class Response:
        status_code = 200
        text = ""

        @staticmethod
        def json():
            return {"status": "ok", "power": 123}

    try:
        wrapped_get = capture_sessy_api._logged_get(
            lambda *args, **kwargs: Response(), logger
        )
        response = wrapped_get(
            "http://test-user:test-password@192.0.2.1/api/v1/power/status",
            timeout=6,
        )
    finally:
        logger.removeHandler(handler)

    assert response.status_code == 200
    assert "GET /api/v1/power/status (HTTP 200)" in log_output.getvalue()
    assert '"power": 123' in log_output.getvalue()
    assert "test-user" not in log_output.getvalue()
    assert "test-password" not in log_output.getvalue()


def test_unreachable_p1_does_not_abort_plugin_start(monkeypatch, tmp_path):
    config_path = tmp_path / "config.json"
    config_path.write_text(
        json.dumps(
            {
                "p1meter": [
                    {"name": "P1", "ip": "192.0.2.1", "user": "user", "pwd": "pwd"}
                ],
                "batteries": [],
            }
        ),
        encoding="utf-8",
    )
    errors = []
    monkeypatch.setattr(
        plugin,
        "Parameters",
        {
            "Name": "Test",
            "Mode1": "200",
            "Mode2": "6",
            "Mode3": "2200",
            "Mode4": "Normal",
            "Version": "test",
            "HomeFolder": str(tmp_path) + os.sep,
        },
    )
    monkeypatch.setattr(plugin.logging, "basicConfig", lambda **kwargs: None)
    monkeypatch.setattr(plugin.Domoticz, "Error", errors.append)
    monkeypatch.setattr(plugin.SessyBatteryPlugin, "_init_encryption", lambda self: None)
    monkeypatch.setattr(
        plugin.SessyBatteryPlugin,
        "_get_password_from_config",
        lambda self, config: config["pwd"],
    )
    for method in ("createP1Units", "createSystemUnits", "updateSystemUnits", "updatePowerStrategy"):
        monkeypatch.setattr(plugin.SessyBatteryPlugin, method, lambda *args: None)

    class UnreachableP1:
        name = "P1 meter"

        def __init__(self, config):
            pass

        def getDetails(self):
            raise plugin.requests.exceptions.ConnectTimeout("connection timed out")

    monkeypatch.setattr(plugin, "SessyP1", UnreachableP1)

    instance = plugin.SessyBatteryPlugin()
    instance.onStart()

    assert instance.enabled
    assert errors == ["P1 meter 'P1 meter' is unavailable: connection timed out"]


def test_unreachable_p1_does_not_abort_heartbeat(monkeypatch):
    errors = []
    monkeypatch.setattr(plugin, "Parameters", {"Mode2": "1"})
    monkeypatch.setattr(plugin.Domoticz, "Error", errors.append)

    class UnreachableP1:
        name = "P1 meter"

        def getDetails(self):
            raise plugin.requests.exceptions.ConnectTimeout("connection timed out")

    instance = plugin.SessyBatteryPlugin()
    instance.enabled = True
    instance.runCounter = 1
    instance.p1Counter = 1
    instance.devices_dict = {}
    instance.p1unit = UnreachableP1()
    instance.updateSystemUnits = lambda *args: None
    instance.updatePowerStrategy = lambda *args: None

    instance.onHeartbeat()

    assert errors == ["P1 meter 'P1 meter' is unavailable: connection timed out"]
