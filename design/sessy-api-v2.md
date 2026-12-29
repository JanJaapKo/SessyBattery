# Design: Sessy API v2 support

## Pull this branch

To check out the branch from the repository directory:

```bash
git fetch origin
git switch --track origin/janjaapko-sessy-plus-api-v2
```

If you already have the local branch checked out and want its latest changes,
run `git pull origin janjaapko-sessy-plus-api-v2`.

## Status

**Implemented, with grid and solar measurements deferred.** The plugin probes
the v2 power-status endpoint and normalizes battery values and operating state
into its existing update path. Grid and solar structures are not mapped.

## Goal and compatibility requirement

Prefer the Sessy v2 power-status API whenever a device exposes it. Sessy Plus
models are the primary target, and firmware 1.12 also makes the v2 API
available on older models. Continue to support older firmware through v1.

API availability, not the configured model name or a firmware-version
assumption, should select the power-status API. In particular, do not restrict
v2 to Plus models or require a configured firmware version.

## Spec comparison

Compared the current [OpenAPI document](../openAPI/Sessy_api_docs.yaml)
(info version 1.1.0)
with the v1.2.0 revision of that file in commit `47dc999`
(`feat!: support Sessy Plus API v2`).

| Area | Current spec | v1.2.0 spec | Integration impact |
|---|---|---|---|
| Power status | `GET /api/v1/power/status` returns the legacy shape | Keeps v1 and adds `GET /api/v2/power/status` | Select between two response contracts based on device capability. |
| V2 power payload | Not present | Groups data under `sessy`, `grid`, and `solar`; includes per-inverter readings and operating-state flags | Requires a v2-to-plugin normalization layer; it is not a drop-in replacement for the v1 payload. |
| State of charge | V1 is a fraction from 0.0 to 1.0 | V2 says percent, e.g. 100 | Convert v2 percent to the existing fraction convention before sharing downstream handling. |
| Power and setpoints | V1 `sessy.power` and `sessy.power_setpoint` | V2 `sessy.total_power`, nullable `total_setpoint`, nullable per-inverter `strategy_setpoint_power`, and `actual_setpoint_power` | Preserve distinct meanings; do not substitute actual power for a requested/strategy setpoint. |
| Phase / inverter data | V1 has three `renewable_energy_phase*` objects | V2 has grid phase voltages, solar power/current arrays, and individual inverter readings | Map only measurements with matching meaning and units. V2 does not define the same three complete phase objects. |
| Setpoint POST | V1 accepts `{ "setpoint": integer }` | Same v1 route now documents either a total setpoint or a `distributed` list keyed by `inverter_index` | Existing total-setpoint control can remain as-is. Distributed control is a separate capability, not needed to preserve current behavior. |
| Energy status | `GET /api/v1/energy/status` | Same path and response structure; schema names/description are clarified | No route migration is indicated. |
| Dynamic schedule | `GET /api/v2/dynamic/schedule` | Same path and response schema | No change from this spec revision. |
| Network status | Not present | Adds `GET /api/v1/network/status` | Optional future feature; not required for v2 power selection or current Domoticz sensors. |

The new v2 response reports `sessy.total_power` in watts with the same
charge/discharge sign convention as the v1 power field. It reports grid
frequency in millihertz and grid phase voltages in millivolts. Operating state
is represented as booleans (including `error`, `standby`, `empty`, `full`,
`battery_recovery`, and `battery_dead`) rather than v1's single state string.
The response also includes aggregate power limits and individual inverter
power, current, range, and setpoint values.

The spec adds a `basicAuth` security-scheme definition. Confirm how that scheme
is applied by the device firmware before changing the plugin's existing
request authentication; a definition alone does not establish that endpoint
authentication behavior changed.

## Current plugin touchpoints

- [`SessyBattery`](../plugin.py) currently reads power, energy, and strategy
  through v1 routes.
- The polling/update path expects the v1 power response shape and uses its
  state-of-charge, total power, setpoint, system-state, frequency, and phase
  values to update existing Domoticz devices.
- Strategy and setpoint commands use v1 routes.
- Dynamic schedule polling already uses `/api/v2/dynamic/schedule`.
- The existing P1 class uses `/api/v2/p1/details`; that endpoint is outside the
  compared Sessy battery API spec changes and is not part of this proposal.

## Proposed design

### 1. Discover support by probing the v2 power endpoint

At battery initialization, request `GET /api/v2/power/status`.

1. If the endpoint returns a successful response with a valid v2 payload,
   select v2 for this battery and remember that choice for subsequent polls.
2. If it returns HTTP 404, treat v2 as unavailable and select
   `GET /api/v1/power/status`. This covers older firmware while allowing older
   hardware on firmware 1.12 to use v2.
3. Do not fall back on timeouts, connection failures, authentication errors,
   server errors, or an invalid successful response. Those outcomes do not
   demonstrate that v2 is unsupported; report them as errors rather than
   disguising a broken or incompatible v2 response as a legacy device.
4. Cache the selected API per battery for the plugin run. A restart retries
   discovery. Do not probe both APIs on every poll.

The spec does not define a firmware-version or capability endpoint. Endpoint
probing is therefore the smallest reliable device-based capability check. If
device testing shows that unsupported v2 routes return a status other than
404, adjust the fallback condition based on that evidence.

### 2. Normalize v2 into the existing update contract

Keep the Domoticz update path independent of the wire format. The v1 response
can continue through the existing handling; a dedicated v2 adapter should
produce the existing internal fields only where the meanings match.

| Existing value / device | V2 source and treatment |
|---|---|
| Battery state of charge | `sessy.state_of_charge`; divide percent by 100 if the common update contract remains a fraction. |
| Battery charge/discharge power | `sessy.total_power`; preserve the documented sign convention and existing conversion to Domoticz conventions. |
| Battery voltage | `sessy.pack_voltage` is in millivolts, matching the existing unit conversion. |
| Grid frequency and phase voltage | Leave unmapped for now; these belong to the deferred grid structure. |
| Strategy-overridden flag | `sessy.strategy_overridden`. |
| Operating state | Map no active v2 operating-state flags to `SYSTEM_STATE_RUNNING_SAFE`. If any flags are active, map the general state to `SYSTEM_STATE_OTHER`. |
| Detailed state text | Show the readable names of all active operating-state flags; show `all ok` when none are active. |
| Grid, solar, and legacy per-phase measurements | Leave these structures unmapped for now. Do not map v2 grid/PV data to the legacy phase sensors. |
| Inverter current / power | Leave unmapped for now. Per-inverter detail display is a possible later enhancement, not required for initial v2 compatibility. |
| Setpoint display | Keep strategy target and applied setpoint distinct. `total_setpoint` may be null; when it is, the strategy target may be represented by the per-inverter strategy setpoints. `actual_setpoint_power` is after limits/overrides and is not interchangeable with the strategy target. Confirm the existing Domoticz sensor's intended meaning before mapping either value. |

Missing or nullable fields should remain unavailable rather than receiving
misleading zero values. Validate required battery, inverter, and operating
state data before normalization; malformed v2 data should be surfaced as an
API response error. Grid and solar structures are not required for plugin
normalization.

### 3. Keep commands and other endpoints stable

- Continue to use v1 active-strategy GET/POST and energy-status GET; the spec
  does not add v2 alternatives for these operations.
- Continue to use the total form of the existing v1 setpoint POST for current
  Domoticz controls. The `setpoint` request object remains supported, and
  current controls represent a total battery setpoint. Do not switch to the
  distributed form unless per-inverter control is deliberately added.
- Keep the existing dynamic schedule endpoint; its path and schema are
  unchanged in the compared revision.
- Treat network status as out of scope for this compatibility change.

## Error behavior and observability

Log the selected power API per device at discovery. Log and surface v2 probe
failures other than 404, invalid v2 responses, and failures of the selected
API. Never silently change APIs after a transient polling failure. This keeps
firmware compatibility fallback distinct from connectivity, authentication,
and response-contract problems.

## Acceptance checks for a later implementation

1. A v2-capable Sessy Plus uses v2 power status and is not polled through v1 for
   power status.
2. An older model with firmware 1.12 that exposes v2 also uses v2, independent
   of its model name.
3. A device without the v2 endpoint (404) uses v1 power status and keeps
   existing sensor behavior.
4. Authentication failures, timeouts, 5xx responses, and malformed v2 success
   responses are reported and do not trigger v1 fallback.
5. V2 state of charge, power signs, and strategy override are converted
   consistently with existing Domoticz units.
6. Strategy, total-setpoint, energy, and dynamic-schedule operations retain
   their current routes and behavior.
7. Test fixtures cover a v1 response and a representative v2 response,
   including nullable setpoints, multiple active operating-state flags, and
   invalid/missing phase data.

## Review questions

- Confirm on representative devices that an unsupported
  `/api/v2/power/status` returns 404, and that v2 is available on older models
  at firmware 1.12.
- Confirm the intended Domoticz meaning for the existing power-setpoint
  sensor: strategy target or post-limit applied target.
- Confirm whether phase voltage/current/power sensors should display v2
  grid/PV/inverter data where only partial or differently defined measurements
  exist, or remain unchanged/unavailable.
- Confirm whether detailed state and per-inverter values should be a later
  sensor enhancement rather than part of initial compatibility support.
