"""Unit tests for the Sessy Battery plugin."""

import pytest

import plugin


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
        ("P1", plugin.SessyBatteryPlugin.p1EnergyUnit, 0, "300;0;30;0;50;5"),
    ]
