"""
Lightweight JSON-backed store to track which emails have been processed,
so we don't classify/reply to the same email twice across restarts.
"""

import json
import os
from datetime import datetime
from utils.logger import get_logger

logger = get_logger(__name__)

STORE_FILE = "processed_emails.json"


class ProcessedEmailStore:
    def __init__(self, path: str = STORE_FILE):
        self.path = path
        self._data: dict = {}
        self._load()

    def _load(self):
        if os.path.exists(self.path):
            try:
                with open(self.path) as f:
                    self._data = json.load(f)
                logger.info(f"Loaded {len(self._data)} processed email IDs from store.")
            except Exception as e:
                logger.warning(f"Could not load store ({e}), starting fresh.")
                self._data = {}

    def _save(self):
        with open(self.path, "w") as f:
            json.dump(self._data, f, indent=2)

    def is_processed(self, msg_id: str) -> bool:
        return msg_id in self._data

    def mark_processed(self, msg_id: str, meta: dict = None):
        self._data[msg_id] = {
            "processed_at": datetime.utcnow().isoformat(),
            **(meta or {}),
        }
        self._save()

    def get_stats(self) -> dict:
        from collections import Counter
        categories = Counter(v.get("category", "unknown") for v in self._data.values())
        return {
            "total_processed": len(self._data),
            "by_category": dict(categories),
        }
