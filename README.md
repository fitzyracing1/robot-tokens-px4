# robot-tokens-px4

A [robot-tokens](https://github.com/fitzyracing1/robot-tokens) adapter that
turns [PX4](https://github.com/PX4/PX4-Autopilot) battery telemetry into
token spends. Energy used is priced as `electricity` (watt-hours).

This is an unofficial adapter. It is not part of PX4, and nothing here is
submitted to the PX4 project. Messages can be dicts or objects with
BATTERY_STATUS fields; CI does not install PX4, pymavlink, or a simulator.

## Install

```bash
pip install git+https://github.com/fitzyracing1/robot-tokens-px4.git@feat/initial
```

Until the implementation PR is merged, install from the `feat/initial` branch
as shown. Depends on [robot-tokens](https://github.com/fitzyracing1/robot-tokens).

## Usage

```python
from robot_tokens import Wallet
from robot_tokens_px4 import PX4BatteryTokenBridge

wallet = Wallet(balance=100, cap=80)
bridge = PX4BatteryTokenBridge(wallet, capacity_wh=40)
bridge.update(mavlink_battery_status_msg)  # first sample sets the baseline
tick = bridge.update(next_msg)             # spends tokens if energy was used
```

Preferred measurement, in order: an increase in `current_consumed` (mAh),
then `voltage * current * dt`, then a drop in `battery_remaining` against
a known pack capacity. MAVLink units (mV, cA, mAh, `time_boot_ms`) are
converted automatically.

## License

MIT. Copyright (c) 2026 Joshua Almeida
