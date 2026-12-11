# Sessy Battery - Domoticz Python plugin
Domoticz plugin for Sessy batteries

Preliminary version, breaking changes to be expected!<br>
reads state and percentage of batteries<br><br>
planned developments:
- implement all measurements per battery
- implement all data from p1 meter (now only basic data)
- implement auto discovery to get rid of config file

## Prerequisites

- Follow the Domoticz guide on [Using Python Plugins](https://www.domoticz.com/wiki/Using_Python_plugins) to enable the plugin framework.

The following Python modules installed
```
sudo apt-get update
sudo apt-get install python3-requests python3-cryptography
```

> 🔐 Passwords are encrypted using Fernet and stored securely in Domoticz configuration (not in plain text).  If `python3-cryptography` is missing, the plugin will fall back to using plaintext passwords.

## Installation

1. Clone repository into your domoticz plugins folder
```
cd domoticz/plugins
git clone https://github.com/JanJaapKo/SessyBattery
```
to update:
```
cd domoticz/plugins/SessyBattery
git pull https://github.com/JanJaapKo/SessyBattery
```
2. Restart domoticz
3. Go to step configuration


## Configuration
First fill the ```config.json``` file in the plugin directory with the connection details for the batteries and the P1 unit.
> **⚠️ Security Note:** The plugin will encrypt and store your passwords safely in Domoticz configuration after the first successful run. **You should remove the `pwd` field from `config.json` afterward to avoid storing plaintext passwords.**
Example:
```
{
	"p1meter": [
        {
            "name": "P1 meter", # give this your own meaningfull name
            "ip": "192.168.1.1", # read from portal
            "user": "ABCDEFGH", # read from sticker
            "pwd": "ABCDEFGH" # read from sticker
        }
    ],
	"batteries":[
		{
			"name": "Sessy 1",  # give this your own meaningfull name
			"ip": "192.168.1.2", # read from portal
			"user": "ABCDEFGH", # read from sticker
			"pwd": "ABCDEFGH" # read from sticker
		}, # repeat this block for each sessy
		{
			"name": "Sessy 2", # give this your own meaningfull name
			"ip": "192.168.1.3", # read from portal
			"user": "ABCDEFGH", # read from sticker
			"pwd": "ABCDEFGH" # read from sticker
		}
	]
}
```
4. Make sure the file contains valid JSON syntax by using online validation tooling or Notepad++'s JSON plugin
5. Go to "Hardware" page and add new item with type "SessyBattery"

The default configuration works, but can be altered when desired.

If the P1 meter times out during startup, the plugin logs the connection error
and continues initializing the batteries. It retries the P1 meter on a later
poll; verify that the IP in `config.json` is correct and reachable from the
Domoticz host.

## Development

Install the test dependencies and run the unit tests from the repository root:

```
python -m pip install -r requirements-dev.txt
python -m pytest
```

GitHub Actions runs the tests and checks Python syntax on branch pushes and pull
requests to `main`; merging a pull request also triggers a run on `main`.
`plugin_test.py` is the pytest unit test module.

### Capturing Sessy API test data

Run the manual capture script from the repository root:

```
python capture_sessy_api.py
```

It reads `config.json`, prompts securely for any missing device passwords, and
uses the plugin's Sessy classes and GET methods to capture P1 details and battery
power, energy, strategy, and dynamic-schedule responses. Like the manual
[GoodWeSEMS telemetry test script](https://github.com/JanJaapKo/domoticz-GoodWeSEMS/blob/master/telemetry_manual_test.py),
it wraps the plugin's `requests.get` call to log each HTTP response body and
status to `sessy manual test.log`. The log contains endpoint paths, not
credential-bearing URLs. You can choose another log path with `--output`.

The log can contain device identifiers and household measurements; review it
before sharing. The script only makes GET requests and does not call the
plugin's POST control endpoints.

## Versioning and releases

Releases use [Semantic Versioning](https://semver.org/) and
[Conventional Commits](https://www.conventionalcommits.org/). Use commit
messages such as `fix: handle battery timeout` for a patch release,
`feat: expose battery temperature` for a minor release, and add `!` or a
`BREAKING CHANGE:` footer for a major release.

After changes are pushed to `main`, release-please opens or updates a release
pull request when the commits require a version bump. Merging that pull request
creates the version tag and GitHub release. The version is tracked in `VERSION`
and automatically synchronized with the Domoticz metadata in `plugin.py`.
Repository settings must allow GitHub Actions to create pull requests.
