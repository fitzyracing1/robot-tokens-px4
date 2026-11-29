"""Parse PX4 BATTERY_STATUS-shaped messages and spend tokens for energy used."""

from __future__ import annotations

from typing import Any, Mapping, Optional, Union

from robot_tokens import Wallet
from robot_tokens.amount import AmountLike
from robot_tokens.battery import BatterySample, BatteryTokenBridge, EnergyTick
from robot_tokens.prices import PriceList

# PX4 / MAVLink BATTERY_STATUS sentinel values (see mavlink common.xml).
UINT16_MAX = 65535
UNMEASURED_CURRENT = -1
UNMEASURED_CONSUMED = -1
UNMEASURED_REMAINING = -1


def _attr(message: Union[Mapping[str, Any], Any], *names: str, default: Any = None) -> Any:
    for name in names:
        if isinstance(message, Mapping) and name in message:
            return message[name]
        if hasattr(message, name):
            return getattr(message, name)
    return default


def _first_voltage_v(message: Union[Mapping[str, Any], Any]) -> Optional[AmountLike]:
    millivolts = _attr(message, "voltages")
    if millivolts:
        first = millivolts[0]
        if first not in (None, UINT16_MAX, 0):
            return (first / 1000) if isinstance(first, int) else first
    volts = _attr(message, "voltage_v", "voltage", default=None)
    return volts


def parse_px4_battery_status(message: Union[Mapping[str, Any], Any]) -> BatterySample:
    """Build a BatterySample from a PX4 BATTERY_STATUS-like object or dict.

    Units match MAVLink common ``BATTERY_STATUS``:

    * ``voltages[0]`` in millivolts (UINT16_MAX if unmeasured)
    * ``current_battery`` in centiamperes (10 mA), -1 if unmeasured
    * ``current_consumed`` in milliamp-hours, -1 if unmeasured
    * ``battery_remaining`` in percent, -1 if unmeasured

    A already-converted ``voltage_v`` / ``current_a`` pair is also accepted.
    This function does not import pymavlink.
    """
    voltage_v = _first_voltage_v(message)
    current_raw = _attr(message, "current_battery", "current_a", default=None)
    current_a: Optional[AmountLike] = None
    if current_raw is not None and current_raw != UNMEASURED_CURRENT:
        # centiamperes when the field is current_battery; amps when current_a.
        if isinstance(message, Mapping):
            has_ca = "current_battery" in message
        else:
            has_ca = hasattr(message, "current_battery") and not (
                hasattr(message, "current_a") and _attr(message, "current_a") is current_raw
            )
        if has_ca and _attr(message, "current_battery") is current_raw:
            current_a = current_raw / 100  # cA -> A
        else:
            current_a = current_raw

    consumed = _attr(message, "current_consumed", "consumed_mah", default=None)
    if consumed == UNMEASURED_CONSUMED:
        consumed = None
    remaining = _attr(message, "battery_remaining", "remaining_percent", default=None)
    if remaining == UNMEASURED_REMAINING:
        remaining = None
    timestamp = _attr(message, "time_boot_ms", "timestamp_s", default=None)
    timestamp_s: Optional[AmountLike] = None
    if timestamp is not None:
        if isinstance(message, Mapping):
            has_ms = "time_boot_ms" in message
        else:
            has_ms = hasattr(message, "time_boot_ms")
        if has_ms and _attr(message, "time_boot_ms") is timestamp:
            timestamp_s = timestamp / 1000
        else:
            timestamp_s = timestamp

    # voltage_v from millivolts became a float. Convert via string to avoid
    # passing a float into robot-tokens amount parsing.
    def as_amount(value: Optional[AmountLike]) -> Optional[str]:
        if value is None:
            return None
        if isinstance(value, float):
            return format(value, ".12g")
        return str(value) if not isinstance(value, int) else value

    return BatterySample(
        voltage_v=as_amount(voltage_v),
        current_a=as_amount(current_a),
        remaining_percent=as_amount(remaining),
        consumed_mah=as_amount(consumed),
        timestamp_s=as_amount(timestamp_s),
    )


class PX4BatteryTokenBridge:
    """Spend electricity tokens as PX4 battery telemetry reports energy use."""

    def __init__(
        self,
        wallet: Wallet,
        *,
        capacity_wh: Optional[AmountLike] = None,
        good: str = "electricity",
        prices: Optional[PriceList] = None,
        reason: str = "px4 battery energy",
    ) -> None:
        self.inner = BatteryTokenBridge(
            wallet,
            capacity_wh=capacity_wh,
            good=good,
            prices=prices,
            reason=reason,
        )
        self.wallet = wallet

    def reset(self) -> None:
        self.inner.reset()

    def update(self, message: Union[Mapping[str, Any], Any, BatterySample]) -> Optional[EnergyTick]:
        if isinstance(message, BatterySample):
            sample = message
        else:
            sample = parse_px4_battery_status(message)
        return self.inner.update(sample)
