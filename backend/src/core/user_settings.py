import json
from pathlib import Path

from src.core.config import settings


class UserSettings:
    def __init__(self, settings_file: Path):
        self.settings_file = settings_file
        self._settings = self._load_settings()

    def _load_settings(self):
        if self.settings_file.exists():
            with open(self.settings_file, "r") as f:
                return json.load(f)
        return {}

    def _save_settings(self):
        self.settings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.settings_file, "w") as f:
            json.dump(self._settings, f, indent=4)

    def get_setting(self, key: str, default=None):
        return self._settings.get(key, default)

    def set_setting(self, key: str, value):
        self._settings[key] = value
        self._save_settings()


user_settings = UserSettings(settings.USER_SETTINGS_PATH)
