"""
Agent Memory — session (in-memory) + persistent (file-backed) storage.

Session memory: fast, per-session, stores room analysis / recommendations / prefs.
Persistent memory: JSON file-backed, per-user profiles and history.
Firestore adapter: optional async bridge for Firebase-backed persistence.
Conversation summary: tracks key turns for context compression.
"""

import json
import logging
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

logger = logging.getLogger("roomix.agent.memory")

MEMORY_DIR = Path(__file__).resolve().parent.parent / "data" / "memory"
MEMORY_DIR.mkdir(parents=True, exist_ok=True)


# ─── Session Memory ─────────────────────────────────────────────────

class SessionMemory:
    """In-memory per-session context store.  Fast, ephemeral."""

    def __init__(self):
        self._sessions: dict[str, dict[str, Any]] = {}

    def _ensure(self, session_id: str) -> dict:
        if session_id not in self._sessions:
            self._sessions[session_id] = {
                "room_analysis": None,
                "recommendations": None,
                "culture": None,
                "theme": None,
                "preferences": [],
                "conversation_turns": 0,
                "conversation_summary": [],
                "last_intent": None,
                "last_tools": [],
                "created_at": time.time(),
            }
        return self._sessions[session_id]

    def get(self, session_id: str, key: str) -> Any:
        return self._ensure(session_id).get(key)

    def set(self, session_id: str, key: str, value: Any):
        self._ensure(session_id)[key] = value
        logger.debug("Session %s… set %s", session_id[:8], key)

    def get_all(self, session_id: str) -> dict:
        return dict(self._ensure(session_id))

    def increment_turns(self, session_id: str):
        s = self._ensure(session_id)
        s["conversation_turns"] = s.get("conversation_turns", 0) + 1

    def add_summary_entry(self, session_id: str, role: str, content: str, intent: str | None = None):
        """Track key conversation turns for context compression."""
        s = self._ensure(session_id)
        summary = s.get("conversation_summary", [])
        summary.append({
            "role": role,
            "content": content[:200],  # truncate for memory efficiency
            "intent": intent,
            "turn": s.get("conversation_turns", 0),
            "timestamp": time.time(),
        })
        # Keep last 20 summary entries
        s["conversation_summary"] = summary[-20:]

    def get_conversation_summary(self, session_id: str) -> list[dict]:
        return self._ensure(session_id).get("conversation_summary", [])

    def cleanup_old(self, max_age_seconds: int = 7200):
        """Remove sessions older than max_age_seconds (default 2h)."""
        now = time.time()
        expired = [
            sid for sid, data in self._sessions.items()
            if now - data.get("created_at", 0) > max_age_seconds
        ]
        for sid in expired:
            del self._sessions[sid]
            logger.info("Cleaned up expired session %s…", sid[:8])


# ─── Persistent Memory ──────────────────────────────────────────────

class PersistentMemory:
    """File-based persistent user memory.

    Stores user preferences, design history, and past session summaries.
    Thread-safe via per-user file locking.
    """

    def __init__(self, storage_dir: Path = MEMORY_DIR):
        self._dir = storage_dir
        self._dir.mkdir(parents=True, exist_ok=True)
        self._locks: dict[str, threading.Lock] = {}
        self._global_lock = threading.Lock()

    def _get_lock(self, user_id: str) -> threading.Lock:
        with self._global_lock:
            if user_id not in self._locks:
                self._locks[user_id] = threading.Lock()
            return self._locks[user_id]

    def _user_file(self, user_id: str) -> Path:
        safe_id = "".join(c for c in user_id if c.isalnum() or c in "-_")[:64]
        if not safe_id:
            safe_id = "anonymous"
        return self._dir / f"{safe_id}.json"

    def _load(self, user_id: str) -> dict:
        path = self._user_file(user_id)
        if path.exists():
            try:
                return json.loads(path.read_text())
            except (json.JSONDecodeError, OSError):
                logger.warning("Corrupt memory for %s, resetting", user_id[:16])
                return self._default_profile()
        return self._default_profile()

    def _save(self, user_id: str, data: dict):
        """Atomic save: write to temp file then rename to prevent corruption."""
        path = self._user_file(user_id)
        data["updated_at"] = time.time()
        fd, tmp_path = tempfile.mkstemp(dir=str(self._dir), suffix=".tmp")
        try:
            with open(fd, "w") as f:
                json.dump(data, f, indent=2, default=str)
            Path(tmp_path).replace(path)
        except Exception:
            try:
                Path(tmp_path).unlink(missing_ok=True)
            except OSError:
                pass
            raise

    @staticmethod
    def _default_profile() -> dict:
        return {
            "preferences": {},
            "dislikes": [],
            "history": [],
            "chat_summaries": [],
            "last_culture": None,
            "last_theme": None,
            "created_at": time.time(),
            "updated_at": time.time(),
        }

    # ── Read ──

    def get_preferences(self, user_id: str) -> dict:
        return self._load(user_id).get("preferences", {})

    def get_profile(self, user_id: str) -> dict:
        return self._load(user_id)

    def get_history(self, user_id: str, limit: int = 10) -> list[dict]:
        return self._load(user_id).get("history", [])[-limit:]

    def get_dislikes(self, user_id: str) -> list[str]:
        return self._load(user_id).get("dislikes", [])

    def get_chat_summaries(self, user_id: str, limit: int = 5) -> list[dict]:
        return self._load(user_id).get("chat_summaries", [])[-limit:]

    # ── Write ──

    def save_preference(self, user_id: str, key: str, value: Any):
        with self._get_lock(user_id):
            data = self._load(user_id)
            data["preferences"][key] = value
            self._save(user_id, data)
        logger.info("Saved preference for %s…: %s", user_id[:8], key)

    def save_preferences_bulk(self, user_id: str, prefs: dict[str, Any]):
        with self._get_lock(user_id):
            data = self._load(user_id)
            data["preferences"].update(prefs)
            self._save(user_id, data)

    def add_dislike(self, user_id: str, dislike: str):
        with self._get_lock(user_id):
            data = self._load(user_id)
            if "dislikes" not in data:
                data["dislikes"] = []
            if dislike not in data["dislikes"]:
                data["dislikes"].append(dislike)
                data["dislikes"] = data["dislikes"][-30:]
            self._save(user_id, data)

    def add_history_entry(self, user_id: str, entry: dict):
        with self._get_lock(user_id):
            data = self._load(user_id)
            data["history"].append({**entry, "timestamp": time.time()})
            data["history"] = data["history"][-50:]
            self._save(user_id, data)

    def add_chat_summary(self, user_id: str, session_id: str, summary: str):
        """Save a conversation summary for long-term recall."""
        with self._get_lock(user_id):
            data = self._load(user_id)
            if "chat_summaries" not in data:
                data["chat_summaries"] = []
            data["chat_summaries"].append({
                "session_id": session_id,
                "summary": summary[:500],
                "timestamp": time.time(),
            })
            data["chat_summaries"] = data["chat_summaries"][-20:]
            self._save(user_id, data)

    def set_last_design(self, user_id: str, culture: str | None, theme: str | None):
        with self._get_lock(user_id):
            data = self._load(user_id)
            if culture:
                data["last_culture"] = culture
            if theme:
                data["last_theme"] = theme
            self._save(user_id, data)


# ─── Firestore Memory Adapter ───────────────────────────────────────
# Optional: syncs persistent memory to Firestore when firebase-admin is available.
# This runs in the background and never blocks the main agent flow.

class FirestoreMemoryAdapter:
    """Async sync adapter for Firestore — write-through from PersistentMemory.

    Requires firebase-admin to be configured. Falls back silently if unavailable.
    """

    def __init__(self):
        self._available = False
        self._db = None
        try:
            import firebase_admin
            from firebase_admin import firestore
            # Only initialize if default app exists
            firebase_admin.get_app()
            self._db = firestore.client()
            self._available = True
            logger.info("Firestore memory adapter: CONNECTED")
        except Exception:
            logger.info("Firestore memory adapter: disabled (firebase-admin not configured)")

    @property
    def available(self) -> bool:
        return self._available

    def sync_preferences(self, user_id: str, preferences: dict):
        if not self._available:
            return
        try:
            self._db.collection("user_preferences").document(user_id).set(
                {"preferences": preferences, "updated_at": time.time()},
                merge=True,
            )
        except Exception as e:
            logger.warning("Firestore sync failed for %s: %s", user_id[:8], e)

    def sync_history_entry(self, user_id: str, entry: dict):
        if not self._available:
            return
        try:
            self._db.collection("user_preferences").document(user_id).collection("history").add(entry)
        except Exception as e:
            logger.warning("Firestore history sync failed: %s", e)

    def load_preferences(self, user_id: str) -> dict | None:
        if not self._available:
            return None
        try:
            doc = self._db.collection("user_preferences").document(user_id).get()
            if doc.exists:
                return doc.to_dict().get("preferences", {})
        except Exception as e:
            logger.warning("Firestore load failed for %s: %s", user_id[:8], e)
        return None


# ─── Singletons ─────────────────────────────────────────────────────

_session_memory = SessionMemory()
_persistent_memory = PersistentMemory()
_firestore_adapter: FirestoreMemoryAdapter | None = None


def get_session_memory() -> SessionMemory:
    return _session_memory


def get_persistent_memory() -> PersistentMemory:
    return _persistent_memory


def get_firestore_adapter() -> FirestoreMemoryAdapter:
    global _firestore_adapter
    if _firestore_adapter is None:
        _firestore_adapter = FirestoreMemoryAdapter()
    return _firestore_adapter
