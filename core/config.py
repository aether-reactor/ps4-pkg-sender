import json
import os

CONFIG_PATH = os.path.join(os.path.expanduser("~"), ".pkg_sender.json")
DEFAULT_CONFIG = {
    "ps4_host": "192.168.1.100",
    "ps4_port": 12801,
    "server_port": 8000,
    "delay": 1.0,
    "max_concurrent": 1,
    "show_log": False,
}


def load_config():
    config = dict(DEFAULT_CONFIG)
    try:
        with open(CONFIG_PATH) as f:
            config.update(json.load(f))
    except (OSError, ValueError):
        pass
    return config


def save_config(config):
    try:
        with open(CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
    except OSError:
        pass
