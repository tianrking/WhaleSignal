"""Tests for configuration loading and validation."""
import json
import os
import tempfile
import pytest
from pydantic import ValidationError

from utils.config import AppConfig, AssetConfig, MonitoringConfig, SystemConfig


def test_asset_config():
    asset = AssetConfig(
        symbol="ETH",
        address="ETH",
        threshold=0.5,
        whales=[{"address": "0xabc", "label": "Test"}]
    )
    assert asset.symbol == "ETH"
    assert asset.threshold == 0.5
    assert len(asset.whales) == 1


def test_app_config_from_dict():
    data = {
        "system": {
            "log_level": "info",
            "database_path": "./data/test.db",
            "demo_mode": False,
            "metrics_interval_blocks": 50
        },
        "rpc": {
            "priority_url": "https://example.com",
            "public_pool": ["https://fallback.com"]
        },
        "notifications": {
            "telegram": {"token": "123", "chat_id": "456"},
            "discord": {"webhook_url": ""}
        },
        "monitoring": {
            "scan_interval_ms": 10000,
            "assets": [
                {
                    "symbol": "ETH",
                    "address": "ETH",
                    "threshold": 1.0,
                    "whales": []
                }
            ]
        }
    }
    config = AppConfig(**data)
    assert config.system.log_level == "info"
    assert config.rpc.priority_url == "https://example.com"
    assert len(config.monitoring.assets) == 1
    assert config.monitoring.assets[0].symbol == "ETH"


def test_config_defaults():
    """Config with minimal fields should use defaults."""
    data = {
        "monitoring": {
            "scan_interval_ms": 10000,
            "assets": []
        }
    }
    config = AppConfig(**data)
    assert config.system.log_level == "info"
    assert config.system.demo_mode is False
    assert config.rpc.priority_url == ""


def test_invalid_threshold():
    with pytest.raises(ValidationError):
        AssetConfig(
            symbol="ETH",
            address="ETH",
            threshold="not_a_number",
            whales=[]
        )


def test_load_config_from_file():
    """Test that load_config works with a valid config file."""
    from utils.config import load_config
    config = load_config()
    assert config.system.log_level == "info"
    assert len(config.monitoring.assets) >= 1
    assert config.monitoring.assets[0].symbol == "ETH"
