from decimal import Decimal
from types import SimpleNamespace

from robot_tokens import Wallet

from robot_tokens_px4 import PX4BatteryTokenBridge, parse_px4_battery_status


def test_parse_mavlink_units():
    sample = parse_px4_battery_status(
        {
            "voltages": [22100, 65535],
            "current_battery": 150,  # 1.50 A
            "current_consumed": 800,
            "battery_remaining": 70,
            "time_boot_ms": 2500,
        }
    )
    assert sample.voltage_v == "22.1"
    assert sample.current_a == "1.5"
    assert sample.consumed_mah == 800
    assert sample.remaining_percent == 70
    assert sample.timestamp_s == "2.5"


def test_unmeasured_fields_become_none():
    sample = parse_px4_battery_status(
        {
            "voltages": [65535],
            "current_battery": -1,
            "current_consumed": -1,
            "battery_remaining": -1,
        }
    )
    assert sample.voltage_v is None
    assert sample.current_a is None
    assert sample.consumed_mah is None
    assert sample.remaining_percent is None


def test_consumed_mah_spend_from_px4_message():
    wallet = Wallet(balance=100)
    bridge = PX4BatteryTokenBridge(wallet)
    first = SimpleNamespace(
        voltages=[12000],
        current_battery=0,
        current_consumed=1000,
        battery_remaining=80,
        time_boot_ms=0,
    )
    second = SimpleNamespace(
        voltages=[12000],
        current_battery=0,
        current_consumed=2000,
        battery_remaining=70,
        time_boot_ms=1000,
    )
    assert bridge.update(first) is None
    tick = bridge.update(second)
    assert tick is not None
    assert tick.method == "consumed_mah"
    # 1000 mAh at 12 V = 12 Wh = 12 tokens
    assert tick.tokens == Decimal(12)
    assert wallet.balance == Decimal(88)


def test_attribute_and_dict_inputs_match():
    payload = {
        "voltage_v": "11",
        "current_a": "2",
        "timestamp_s": "0",
        "consumed_mah": 0,
    }
    later = {
        "voltage_v": "11",
        "current_a": "2",
        "timestamp_s": "2",
        "consumed_mah": 0,
    }
    wallet = Wallet(balance=10)
    bridge = PX4BatteryTokenBridge(wallet)
    bridge.update(payload)
    tick = bridge.update(later)
    assert tick is not None
    assert tick.method == "vi_dt"
