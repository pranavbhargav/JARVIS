"""
JARVIS Voice Agent - Storage Module
Small, dependency-free persistence helpers for local state (reminders).

Design goals:
- Standard library only (json + os), no database and no extra dependency.
- Writes are atomic (temp file + os.replace) so a crash or Ctrl-C in the
  middle of a save cannot leave a half-written file behind.
- Reads are defensive: a missing, empty or corrupted file degrades to an
  empty list instead of crashing the agent at start-up.
"""

import json
import logging
import os
import tempfile
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# Stored next to the user's home directory by default, never inside the
# repository (the file holds personal reminder text).
DEFAULT_STORAGE_PATH = Path.home() / ".jarvis" / "reminders.json"


class ReminderStore:
    """Loads and saves reminders as JSON on disk."""

    def __init__(self, path: Optional[os.PathLike] = None):
        """Create a store bound to ``path``.

        Args:
            path: File to read/write. When None the store is *disabled*:
                it behaves like a no-op and never touches the filesystem
                (the historical in-memory-only behaviour).
        """
        self.path: Optional[Path] = Path(path) if path is not None else None

    @property
    def enabled(self) -> bool:
        """Whether this store reads/writes a file at all."""
        return self.path is not None

    def load(self) -> List[Dict[str, Any]]:
        """Return the stored reminders, or an empty list.

        Never raises: a missing file is normal (first run), and a corrupt
        or unreadable file is logged and treated as empty so a bad file
        cannot stop the assistant from starting.
        """
        if self.path is None:
            return []
        try:
            raw = self.path.read_text(encoding="utf-8")
        except FileNotFoundError:
            logger.debug(f"Reminder file not found (first run?): {self.path}")
            return []
        except OSError as e:
            logger.warning(f"Could not read reminders from {self.path}: {e}")
            return []

        if not raw.strip():
            return []

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as e:
            logger.warning(f"Reminder file is not valid JSON ({self.path}): {e}")
            return []

        if not isinstance(data, list):
            logger.warning(f"Reminder file must contain a list, got {type(data).__name__}")
            return []

        reminders: List[Dict[str, Any]] = []
        for item in data:
            normalized = self._normalize(item)
            if normalized is not None:
                reminders.append(normalized)
        return reminders

    def save(self, reminders: List[Dict[str, Any]]) -> bool:
        """Persist ``reminders`` atomically. Returns True on success."""
        if self.path is None:
            return False
        payload = []
        for reminder in reminders:
            serializable = self._serialize(reminder)
            if serializable is not None:
                payload.append(serializable)

        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            # Named temporary file in the same directory so os.replace()
            # is an atomic rename on the same filesystem.
            fd, tmp_name = tempfile.mkstemp(
                dir=str(self.path.parent), prefix=".reminders-", suffix=".tmp"
            )
            try:
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(payload, handle, ensure_ascii=False, indent=2)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(tmp_name, self.path)
            except BaseException:
                # Clean up the temp file on any failure, then re-raise to
                # the outer handler below (which logs it).
                try:
                    os.unlink(tmp_name)
                except OSError:
                    pass
                raise
        except Exception as e:
            logger.error(f"Could not save reminders to {self.path}: {e}")
            return False

        logger.debug(f"Saved {len(payload)} reminder(s) to {self.path}")
        return True

    @staticmethod
    def _serialize(reminder: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Convert one in-memory reminder into a JSON-safe dict."""
        if not isinstance(reminder, dict):
            return None
        text = reminder.get("text")
        if not isinstance(text, str) or not text.strip():
            return None
        created_at = reminder.get("created_at")
        if isinstance(created_at, datetime):
            created_at = created_at.isoformat()
        return {
            "id": reminder.get("id"),
            "text": text,
            "created_at": created_at,
        }

    @staticmethod
    def _normalize(item: Any) -> Optional[Dict[str, Any]]:
        """Validate one loaded record and restore its ``datetime``."""
        if not isinstance(item, dict):
            return None
        text = item.get("text")
        if not isinstance(text, str) or not text.strip():
            return None

        created_at = item.get("created_at")
        if isinstance(created_at, str):
            try:
                created_at = datetime.fromisoformat(created_at)
            except ValueError:
                logger.debug(f"Ignoring unparseable created_at: {created_at!r}")
                created_at = datetime.now()
        elif not isinstance(created_at, datetime):
            created_at = datetime.now()

        reminder_id = item.get("id")
        if not isinstance(reminder_id, int) or isinstance(reminder_id, bool):
            reminder_id = None

        return {"id": reminder_id, "text": text, "created_at": created_at}
