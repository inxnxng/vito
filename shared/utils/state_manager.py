import json
import os
from datetime import datetime
from typing import Any, Dict, Optional

from shared.config import settings as shared_settings


class TaskStateManager:
    """
    A simple file-based state manager to persist task progress and details
    accessible by both Backend and Worker (via shared volume).
    """

    def __init__(self, state_dir: Optional[str] = None):
        self.state_dir = state_dir or str(shared_settings.STATE_DIR)
        os.makedirs(self.state_dir, exist_ok=True)

    def _get_file_path(self, task_id: str) -> str:
        return os.path.join(self.state_dir, f"{task_id}.json")

    def init_task(self, task_id: str, metadata: Dict[str, Any]):
        """Initialize a new task state file."""
        state = {
            "task_id": task_id,
            "status": "pending",
            "progress": 0,
            "steps": {
                "upload": "completed",
                "stt": "pending",
                "llm": "pending",
                "render": "pending",
            },
            "logs": [],
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
            "metadata": metadata,
            "error": None,
        }
        self.save_state(task_id, state)

    def update_state(self, task_id: str, updates: Dict[str, Any]):
        """Update specific fields in the task state."""
        current_state = self.get_state(task_id)
        if not current_state:
            return

        current_state.update(updates)
        current_state["updated_at"] = datetime.now().isoformat()
        self.save_state(task_id, current_state)

    def update_step(self, task_id: str, step: str, status: str):
        """Update a specific workflow step status (e.g., stt -> processing)."""
        current_state = self.get_state(task_id)
        if not current_state:
            return

        if "steps" not in current_state:
            current_state["steps"] = {}

        current_state["steps"][step] = status
        current_state["updated_at"] = datetime.now().isoformat()

        # Also auto-add a log entry
        self.add_log(task_id, f"Step {step.upper()} moved to {status}")
        self.save_state(task_id, current_state)

    def add_log(self, task_id: str, message: str):
        """Append a log message to the task state."""
        current_state = self.get_state(task_id)
        if not current_state:
            return

        if "logs" not in current_state:
            current_state["logs"] = []

        timestamp = datetime.now().strftime("%H:%M:%S")
        current_state["logs"].append(f"[{timestamp}] {message}")
        current_state["updated_at"] = datetime.now().isoformat()
        self.save_state(task_id, current_state)

    def save_state(self, task_id: str, state: Dict[str, Any]):
        """Write state to disk."""
        with open(self._get_file_path(task_id), "w", encoding="utf-8") as f:
            json.dump(state, f, indent=4, ensure_ascii=False)

    def get_state(self, task_id: str) -> Optional[Dict[str, Any]]:
        """Read state from disk."""
        path = self._get_file_path(task_id)
        if not os.path.exists(path):
            return None

        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def delete_state_file(self, task_id: str) -> bool:
        """Delete a task state file from disk."""
        path = self._get_file_path(task_id)
        if not os.path.exists(path):
            return False
        try:
            os.remove(path)
            return True
        except Exception:
            return False

    def get_queue_count(self) -> int:
        """Count how many tasks are in 'pending' or 'processing' state."""
        count = 0
        try:
            for filename in os.listdir(self.state_dir):
                if filename.endswith(".json"):
                    with open(
                        os.path.join(self.state_dir, filename), "r", encoding="utf-8"
                    ) as f:
                        data = json.load(f)
                        if data.get("status") in ["pending", "processing"]:
                            count += 1
        except Exception:
            pass
        return count


task_state_manager = TaskStateManager()
