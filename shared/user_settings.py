import json
import os
from pathlib import Path
from typing import Any

from shared.config import settings as shared_settings


class UserSettings:
    def __init__(self, settings_file: Path):
        self.settings_file = settings_file
        self._settings = self._load_settings()

    def _load_settings(self) -> dict[str, Any]:
        if self.settings_file.exists():
            try:
                with open(self.settings_file, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def _save_settings(self) -> None:
        self.settings_file.parent.mkdir(parents=True, exist_ok=True)
        with open(self.settings_file, "w", encoding="utf-8") as f:
            json.dump(self._settings, f, indent=4, ensure_ascii=False)

    def refresh(self) -> None:
        self._settings = self._load_settings()

    def get_setting(self, key: str, default: Any = None) -> Any:
        self.refresh()
        return self._settings.get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        self._settings[key] = value
        self._save_settings()


_default_path = Path(
    os.getenv(
        "USER_SETTINGS_PATH",
        str(shared_settings.SHARED_DIR / "user_settings.json"),
    )
)

user_settings = UserSettings(_default_path)
