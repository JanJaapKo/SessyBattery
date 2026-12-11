"""Manually capture the Sessy API responses used by the Domoticz plugin."""

import argparse
from datetime import datetime
import getpass
import json
import logging
from pathlib import Path
import sys
from urllib.parse import urlsplit

import exceptions
import plugin
import requests


ROOT = Path(__file__).resolve().parent


def _device_config(entry):
    config = dict(entry)
    if not config.get("pwd"):
        config["pwd"] = getpass.getpass(
            "Password for {} ({}): ".format(config["name"], config["ip"])
        )
    return config


def _log_response(logger, method, url, response):
    try:
        body = response.json()
    except ValueError:
        body = response.text

    endpoint = urlsplit(str(url)).path
    logger.info(
        "===== %s %s (HTTP %s) =====\n%s",
        method,
        endpoint,
        response.status_code,
        json.dumps(body, indent=2, sort_keys=True, default=str),
    )


def _logged_get(original_get, logger):
    def request_and_log(*args, **kwargs):
        response = original_get(*args, **kwargs)
        url = args[0] if args else kwargs.get("url", "")
        _log_response(logger, "GET", url, response)
        return response

    return request_and_log


def _redact_credentials(message, config):
    for key in ("user", "pwd"):
        secret = str(config.get(key, ""))
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message


def _query(logger, label, endpoint, reader, config):
    logger.info("===== Requesting %s (%s) =====", label, endpoint)
    try:
        reader()
    except (
        exceptions.RequestError,
        exceptions.ScheduleError,
        requests.exceptions.RequestException,
        KeyError,
        ValueError,
    ) as error:
        message = _redact_credentials(str(error), config)
        logger.error("%s failed: %s", label, message)
        print("{} failed: {}".format(label, message), file=sys.stderr)
        return False
    return True


def _capture_p1(logger, entry):
    config = _device_config(entry)
    device = plugin.SessyP1(config)
    return _query(
        logger,
        "{} P1 details".format(device.name),
        device.detailsAPI,
        device.getDetails,
        config,
    )


def _capture_battery(logger, entry):
    config = _device_config(entry)
    device = plugin.SessyBattery(config)
    endpoints = [
        ("power status", device.powerAPI, device.getPowerStatus),
        ("energy status", device.energyAPI, device.getEnergyStatus),
        ("active strategy", device.strategyAPI, device.getPowerStrategy),
        ("dynamic schedule", device.dynamicScheduleAPI, device.getDynamicSchedule),
    ]
    success = True
    for name, endpoint, reader in endpoints:
        if not _query(
            logger,
            "{} {}".format(device.name, name),
            endpoint,
            reader,
            config,
        ):
            success = False
    return success


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Capture read-only Sessy API responses to a local log file."
    )
    parser.add_argument(
        "--config",
        type=Path,
        default=ROOT / "config.json",
        help="Plugin config file (default: config.json next to this script)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=ROOT / "sessy manual test.log",
        help="Output log file (default: sessy manual test.log)",
    )
    args = parser.parse_args(argv)

    try:
        with args.config.open(encoding="utf-8") as config_file:
            config = json.load(config_file)
    except (OSError, json.JSONDecodeError) as error:
        parser.error("cannot read config file: {}".format(error))

    p1_meters = config.get("p1meter")
    batteries = config.get("batteries")
    if not isinstance(p1_meters, list) or not p1_meters:
        parser.error("config must contain at least one p1meter entry")
    if not isinstance(batteries, list):
        parser.error("config must contain a batteries list")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger("sessy_manual_test")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    handler = logging.FileHandler(args.output, encoding="utf-8")
    handler.setFormatter(
        logging.Formatter("%(asctime)s - %(levelname)-8s - %(message)s")
    )
    logger.addHandler(handler)

    original_get = plugin.requests.get
    plugin.requests.get = _logged_get(original_get, logger)
    # The plugin's debug messages include credential-bearing request URLs.
    previous_logging_disable = logging.root.manager.disable
    logging.disable(logging.DEBUG)
    failures = 0
    try:
        logger.info("Starting read-only Sessy API capture")
        for entry in p1_meters:
            if not _capture_p1(logger, entry):
                failures += 1
        for entry in batteries:
            if not _capture_battery(logger, entry):
                failures += 1
        logger.info("Capture finished with %s failed request(s)", failures)
    finally:
        plugin.requests.get = original_get
        logging.disable(previous_logging_disable)
        logger.removeHandler(handler)
        handler.close()

    print("Capture written to {}".format(args.output))
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
