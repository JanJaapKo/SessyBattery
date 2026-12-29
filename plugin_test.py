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


def test_update_system_units_handles_no_batteries(monkeypatch):
    updates = []
    monkeypatch.setattr(plugin, "UpdateDevice", lambda *args: updates.append(args))

    instance = plugin.SessyBatteryPlugin()
    instance.devices_dict = {}
    instance.systemPercent = 0
    instance.systemPower = 0
    instance.systemPowerDelivered = 0
    instance.systemPowerStored = 0
    instance.systemEnergyDelivered = 0
    instance.systemEnergyStored = 0
    instance.powerSetpoint = 0
    instance.updateSystemUnits("Sessy system", 0)

    assert ("Sessy system", plugin.SessyBatteryPlugin.batPercentageUnit, 0, "0") in updates


def test_update_power_strategy_handles_no_batteries(monkeypatch):
    updates = []
    errors = []
    monkeypatch.setattr(plugin, "UpdateDevice", lambda *args: updates.append(args))
    monkeypatch.setattr(plugin.Domoticz, "Error", lambda message: errors.append(message))

    instance = plugin.SessyBatteryPlugin()
    instance.devices_dict = {}
    instance.updatePowerStrategy(instance.system_name, "")

    assert updates == [
        ("Sessy system", plugin.SessyBatteryPlugin.batStrategyUnit, 70, "70")
    ]
    assert errors


def test_sessy_status_uses_v2_without_mapping_grid_or_solar_data(monkeypatch):
    battery = plugin.SessyBattery({
        "name": "Plus",
        "ip": "192.0.2.1",
        "user": "user",
        "pwd": "password",
    })
    requested = []
    v2_status = {
        "sessy": {
            "state_of_charge": 63.5,
            "total_power": 1200,
            "total_setpoint": None,
            "operating_state": {
                "initialising": False,
                "error": False,
                "standby": False,
                "empty": False,
                "full": False,
                "grid_directives_active": False,
                "battery_recovery": False,
                "battery_dead": False,
            },
            "strategy_overridden": False,
            "inverters": [
                {"strategy_setpoint_power": 600},
                {"strategy_setpoint_power": 700},
            ],
        },
    }

    def get_data(api):
        requested.append(api)
        return v2_status

    monkeypatch.setattr(battery, "GetDataFromDevice", get_data)

    status = battery.getPowerStatus()

    assert requested == [plugin.SessyBattery.powerAPIv2]
    assert status["_api_version"] == 2
    assert status["sessy"]["state_of_charge"] == 63.5
    assert status["sessy"]["power"] == 1200
    assert status["sessy"]["power_setpoint"] == 1300
    assert status["sessy"]["system_state"] == "SYSTEM_STATE_RUNNING_SAFE"
    assert status["sessy"]["system_state_details"] == "all ok"
    assert "renewable_energy_phase1" not in status


def test_v2_active_operating_states_use_other_state_and_details(monkeypatch):
    battery = plugin.SessyBattery({
        "name": "Sessy",
        "ip": "192.0.2.4",
        "user": "user",
        "pwd": "password",
    })
    operating_state = {
        "initialising": False,
        "error": True,
        "standby": False,
        "empty": True,
        "full": False,
        "grid_directives_active": False,
        "battery_recovery": False,
        "battery_dead": False,
    }
    v2_status = {
        "sessy": {
            "state_of_charge": 40,
            "total_power": 0,
            "operating_state": operating_state,
            "inverters": [],
        },
    }
    monkeypatch.setattr(battery, "GetDataFromDevice", lambda api: v2_status)

    status = battery.getPowerStatus()

    assert status["sessy"]["system_state"] == "SYSTEM_STATE_OTHER"
    assert status["sessy"]["system_state_details"] == "Error, Battery empty"


def test_v2_invalid_operating_state_flags_are_rejected(monkeypatch):
    battery = plugin.SessyBattery({
        "name": "Sessy",
        "ip": "192.0.2.5",
        "user": "user",
        "pwd": "password",
    })
    v2_status = {
        "sessy": {
            "state_of_charge": 40,
            "total_power": 0,
            "operating_state": {"error": "false"},
            "inverters": [],
        },
    }
    monkeypatch.setattr(battery, "GetDataFromDevice", lambda api: v2_status)

    with pytest.raises(plugin.exceptions.RequestError, match="invalid operating-state data"):
        battery.getPowerStatus()


def test_legacy_battery_falls_back_to_v1_status(monkeypatch):
    battery = plugin.SessyBattery({
        "name": "Legacy",
        "ip": "192.0.2.2",
        "user": "user",
        "pwd": "password",
    })
    requested = []
    legacy_status = {"sessy": {"state_of_charge": 0.5}}

    def get_data(api):
        requested.append(api)
        if api == plugin.SessyBattery.powerAPIv2:
            raise plugin.exceptions.RequestError(404, "not found")
        return legacy_status

    monkeypatch.setattr(battery, "GetDataFromDevice", get_data)

    assert battery.getPowerStatus() == legacy_status
    assert requested == [
        plugin.SessyBattery.powerAPIv2,
        plugin.SessyBattery.powerAPIv1,
    ]
    assert battery.power_api_version == 1


def test_sessy_plus_does_not_hide_v2_server_errors(monkeypatch):
    battery = plugin.SessyBattery({
        "name": "Plus",
        "ip": "192.0.2.3",
        "user": "user",
        "pwd": "password",
    })
    requested = []

    def get_data(api):
        requested.append(api)
        raise plugin.exceptions.RequestError(500, "server error")

    monkeypatch.setattr(battery, "GetDataFromDevice", get_data)

    with pytest.raises(plugin.exceptions.RequestError) as error:
        battery.getPowerStatus()

    assert error.value.code == 500
    assert requested == [plugin.SessyBattery.powerAPIv2]
    assert battery.power_api_version is None


def test_update_battery_units_keeps_v2_soc_as_percentage(monkeypatch):
    updates = []
    monkeypatch.setattr(plugin, "UpdateDevice", lambda *args: updates.append(args))
    instance = plugin.SessyBatteryPlugin()
    instance.systemPercent = 0
    instance.systemPower = 0
    instance.systemPowerDelivered = 0
    instance.systemPowerStored = 0
    instance.systemEnergyDelivered = 0
    instance.systemEnergyStored = 0
    instance.powerSetpoint = 0

    instance.updateBatteryUnits(
        "Plus",
        {
            "_api_version": 2,
            "sessy": {
                "state_of_charge": 63.5,
                "power": 1200,
                "power_setpoint": 1300,
            },
        },
        {"sessy_energy": {"export_wh": 300, "import_wh": 200}},
    )

    assert ("Plus", instance.batPercentageUnit, 63.5, "63.5") in updates
    assert ("Plus", instance.batPowerSetpointUnit, 1300, "1300") in updates
    assert (
        "Plus",
        instance.batPowerUnit,
        0,
        "200;0;300;0;1200;0",
    ) in updates


def test_update_battery_units_converts_v1_soc_fraction(monkeypatch):
    updates = []
    monkeypatch.setattr(plugin, "UpdateDevice", lambda *args: updates.append(args))
    instance = plugin.SessyBatteryPlugin()
    instance.systemPercent = 0

    instance.updateBatteryUnits(
        "Legacy",
        {"sessy": {"state_of_charge": 0.635}},
        {},
    )

    assert ("Legacy", instance.batPercentageUnit, 63.5, "63.5") in updates
