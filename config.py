import json
import os
import sys

DEFAULT_CONFIG = {
    "jellyfin_url": os.environ.get("JELLYFIN_URL", ""),
    "jellyfin_db_path": os.environ.get("JELLYFIN_DB", ""),
    "secret_key": os.environ.get("SECRET_KEY", ""),
    "port": int(os.environ.get("PORT", "5000")),
    "host": os.environ.get("HOST", "0.0.0.0"),
}

COMMON_DB_PATHS = [
    "data/jellyfin.db",
    "/var/lib/jellyfin/data/jellyfin.db",
    "/config/data/jellyfin.db",
    "/opt/jellyfin/data/jellyfin.db",
    "jellyfin.db",
]


def _find_db():
    for p in COMMON_DB_PATHS:
        if os.path.exists(p):
            return p
    return ""


def load_config():
    cfg = dict(DEFAULT_CONFIG)
    config_file = os.environ.get("CONFIG_FILE", "")
    if not config_file:
        config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    if os.path.exists(config_file):
        try:
            with open(config_file) as f:
                cfg.update(json.load(f))
        except (json.JSONDecodeError, IOError) as e:
            print(f"Warning: Could not load config file: {e}", file=sys.stderr)

    if not cfg["jellyfin_db_path"]:
        cfg["jellyfin_db_path"] = _find_db()

    if cfg["jellyfin_db_path"]:
        cfg["jellyfin_db_path"] = os.path.abspath(cfg["jellyfin_db_path"])

    return cfg
