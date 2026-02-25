from __future__ import annotations

from json import load
from pathlib import Path
from typing import Any


def load_translations(
    key: str,
    sub_key: str,
    file_name: str = "translation.json",
    fallback_key: str = "EN",
) -> dict[str, Any]:
    try:
        path = Path(__file__).with_name(file_name)
        with open(path, "r", encoding="utf-8") as f:
            messages = load(f)
            lang_block = messages.get(key) or messages.get(fallback_key) or {}
            return lang_block.get(sub_key) or {}
    except FileNotFoundError:
        return {}
    except Exception as e:
        return {}
