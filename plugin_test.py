"""Unit tests for the Sessy Battery plugin."""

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
