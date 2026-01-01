"""
Configuration management for Human Sort.

Configuration hierarchy (highest to lowest priority):
1. Environment variables
2. .env file
3. ~/.<project_name>/settings.yaml
4. Code defaults
"""

import os
from pathlib import Path
from typing import Any

import yaml
from dotenv import load_dotenv


def _load_env():
    """Load .env from current dir or parent."""
    for path in [Path(".env"), Path("../.env")]:
        if path.exists():
            load_dotenv(path)
            break


_load_env()


PROJECT_NAME = "human_sort"
USER_CONFIG_DIR = Path.home() / f".{PROJECT_NAME}"
SETTINGS_PATH = USER_CONFIG_DIR / "settings.yaml"
DATA_DIR = Path(os.getenv("DATA_DIR", str(USER_CONFIG_DIR)))
DATABASE_PATH = DATA_DIR / "database.db"
UPLOADS_DIR = DATA_DIR / "uploads"
EXPORTS_DIR = DATA_DIR / "exports"


def _load_settings() -> dict:
    """Load user settings from YAML file."""
    if SETTINGS_PATH.exists():
        with open(SETTINGS_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}


def _get(key: str, default: Any = None, cast: type = str) -> Any:
    """
    Get config value with priority: env > settings.yaml > default.

    Args:
        key: Config key (e.g., "HOST", "database.path")
        default: Default value if not found
        cast: Type to cast to (str, int, bool, float)
    """
    env_key = key.upper().replace(".", "_")
    env_val = os.getenv(env_key)
    if env_val is not None:
        if cast == bool:
            return env_val.lower() in ("true", "1", "yes")
        return cast(env_val)

    settings = _load_settings()
    parts = key.lower().split(".")
    val = settings
    for part in parts:
        if isinstance(val, dict) and part in val:
            val = val[part]
        else:
            val = None
            break

    if val is not None:
        return cast(val) if not isinstance(val, cast) else val

    return default


# Ensure directories exist
USER_CONFIG_DIR.mkdir(parents=True, exist_ok=True)
DATA_DIR.mkdir(parents=True, exist_ok=True)
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
EXPORTS_DIR.mkdir(parents=True, exist_ok=True)


# Server
HOST: str = _get("host", "0.0.0.0")
PORT: int = _get("port", 8000, int)
DEBUG: bool = _get("debug", False, bool)

# Security
COOKIE_SECURE: bool = _get("cookie_secure", False, bool)

# Session configuration
SESSION_COOKIE_NAME = "session"
SESSION_MAX_AGE_DAYS = 30

# Logging
LOG_LEVEL: str = _get("log_level", "INFO")
