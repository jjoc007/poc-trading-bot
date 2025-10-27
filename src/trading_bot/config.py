"""Configuration management with .env support."""

import os
from pathlib import Path
from typing import Any, Dict, Optional

import yaml
from dotenv import load_dotenv
from pydantic import Field
from pydantic_settings import BaseSettings


class MT5Config(BaseSettings):
    """MetaTrader 5 connection configuration loaded from .env."""

    login: int = Field(default=0, validation_alias="MT5_LOGIN")
    password: str = Field(default="", validation_alias="MT5_PASSWORD")
    server: str = Field(default="", validation_alias="MT5_SERVER")
    path: str = Field(default="", validation_alias="MT5_PATH")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


class Config:
    """Main configuration class that combines YAML and environment variables."""

    def __init__(self, config_path: str = "config/settings.yaml"):
        # Load .env file at the very beginning
        env_path = Path(".env")
        if env_path.exists():
            load_dotenv(env_path)

        # Load YAML configuration
        with open(config_path, "r") as f:
            self.data: Dict[str, Any] = yaml.safe_load(f)

        # Override MT5 config with environment variables
        mt5_config = MT5Config()
        if mt5_config.login > 0:  # Only override if .env has valid values
            self.data["execution"]["mt5"] = {
                "login": mt5_config.login,
                "password": mt5_config.password,
                "server": mt5_config.server,
                "path": mt5_config.path,
            }

        # Override news API key from environment
        if "news" in self.data and self.data["news"].get("enable"):
            api_key_env_name = self.data["news"].get("api_key_env", "ALPHAVANTAGE_API_KEY")
            api_key = os.getenv(api_key_env_name)
            if api_key:
                self.data["news"]["api_key"] = api_key

    def get(self, key_path: str, default: Any = None) -> Any:
        """Get configuration value using dot notation (e.g., 'risk.rr_target')."""
        keys = key_path.split(".")
        value = self.data
        for key in keys:
            if isinstance(value, dict):
                value = value.get(key)
                if value is None:
                    return default
            else:
                return default
        return value

    def set(self, key_path: str, value: Any) -> None:
        """Set configuration value using dot notation."""
        keys = key_path.split(".")
        target = self.data
        for key in keys[:-1]:
            if key not in target:
                target[key] = {}
            target = target[key]
        target[keys[-1]] = value

    def update(self, updates: Dict[str, Any]) -> None:
        """Update configuration with a dictionary of values."""
        for key_path, value in updates.items():
            self.set(key_path, value)

    @property
    def symbol(self) -> str:
        return self.get("symbol", "EURUSD")

    @property
    def timeframe(self) -> str:
        return self.get("timeframe", "M5")

    @property
    def timezone(self) -> str:
        return self.get("timezone", "Europe/London")

    @property
    def execution_mode(self) -> str:
        return self.get("execution.mode", "backtest")

    @property
    def mt5_config(self) -> Dict[str, Any]:
        return self.get("execution.mt5", {})

    def to_dict(self) -> Dict[str, Any]:
        """Return configuration as dictionary."""
        return self.data.copy()


def load_grid_config(grid_path: str = "config/params_grid.yaml") -> Dict[str, Any]:
    """Load parameter grid for optimization."""
    with open(grid_path, "r") as f:
        return yaml.safe_load(f)
