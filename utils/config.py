import json
import os
from typing import List, Optional
from pydantic import BaseModel


class Whale(BaseModel):
    address: str
    label: str


class AssetConfig(BaseModel):
    symbol: str
    address: str  # "ETH" for native token, or ERC-20 contract address
    threshold: float
    whales: List[Whale]


class NotificationConfig(BaseModel):
    token: str = ""
    chat_id: str = ""


class DiscordConfig(BaseModel):
    webhook_url: str = ""


class NotificationsConfig(BaseModel):
    telegram: NotificationConfig = NotificationConfig()
    discord: DiscordConfig = DiscordConfig()


class RPCConfig(BaseModel):
    priority_url: str = ""
    public_pool: List[str] = []


class SystemConfig(BaseModel):
    log_level: str = "info"
    database_path: str = "./data/whale_monitor.db"
    demo_mode: bool = False
    metrics_interval_blocks: int = 50


class MonitoringConfig(BaseModel):
    scan_interval_ms: int = 10000
    assets: List[AssetConfig]


class AppConfig(BaseModel):
    system: SystemConfig = SystemConfig()
    rpc: RPCConfig = RPCConfig()
    notifications: NotificationsConfig = NotificationsConfig()
    monitoring: MonitoringConfig


def load_config() -> AppConfig:
    config_path = os.path.join(os.path.dirname(__file__), '..', 'config.json')
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found at {config_path}")

    with open(config_path, 'r') as f:
        data = json.load(f)

    return AppConfig(**data)
