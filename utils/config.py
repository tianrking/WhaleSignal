import json
import os
from typing import List, Optional
from pydantic import BaseModel

class Whale(BaseModel):
    address: str
    label: str

class TokenConfig(BaseModel):
    symbol: str
    address: str
    threshold: float
    whales: List[Whale]

class MonitoringConfig(BaseModel):
    scan_interval_ms: int
    eth: TokenConfig  # ETH 使用 TokenConfig 格式，地址设为 "ETH"
    tokens: List[TokenConfig]

class AppConfig(BaseModel):
    system: dict
    rpc: dict
    notifications: dict
    monitoring: MonitoringConfig

def load_config() -> AppConfig:
    config_path = os.path.join(os.path.dirname(__file__), '../config.json')
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Config file not found at {config_path}")
    
    with open(config_path, 'r') as f:
        data = json.load(f)
        
    return AppConfig(**data)
