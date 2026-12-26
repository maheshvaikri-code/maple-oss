# Copyright (C) 2025 Mahesh Vaijainthymala Krishnamoorthy (Mahesh Vaikri)

# maple/state/store.py
# Creator: Mahesh Vaikri

# State Storage for MAPLE.
# Provides distributed state management with different storage backends.

import json
import logging
import os
import re
import sqlite3
import tempfile
import threading
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, List, Optional, cast

from .._sqlite_schema import schema
from ..core.result import Result

logger = logging.getLogger(__name__)


class StorageBackend(Enum):
    """Available storage backends."""

    MEMORY = "memory"
    FILE = "file"
    REDIS = "redis"
    DATABASE = "database"


class ConsistencyLevel(Enum):
    """Consistency levels for state operations."""

    EVENTUAL = "eventual"  # Eventually consistent
    STRONG = "strong"  # Strongly consistent
    CAUSAL = "causal"  # Causally consistent


@dataclass
class StateEntry:
    """Represents a state entry."""

    key: str
    value: Any
    version: int
    timestamp: float
    metadata: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "key": self.key,
            "value": self.value,
            "version": self.version,
            "timestamp": self.timestamp,
            "metadata": self.metadata,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "StateEntry":
        """Create from dictionary."""
        return cls(
            key=data["key"],
            value=data["value"],
            version=data["version"],
            timestamp=data["timestamp"],
            metadata=data.get("metadata", {}),
        )


class StateStore:
    """
    Distributed state store for MAPLE agents.

    Features:
    - Multiple storage backends (memory, file, SQLite database)
    - Versioning and conflict resolution
    - Consistency guarantees
    - Change notifications
    - Atomic operations
    """

    def __init__(
        self,
        backend: StorageBackend = StorageBackend.MEMORY,
        consistency: ConsistencyLevel = ConsistencyLevel.EVENTUAL,
        config: Optional[Dict[str, Any]] = None,
    ):
        self.backend = backend
        self.consistency = consistency
        self.config = config or {}

        # In-memory storage for MEMORY backend
        self._memory_store: Dict[str, StateEntry] = {}
        self._memory_lock = threading.RLock()

        # Change listeners
        self._listeners: List[Callable[[str, StateEntry], None]] = []
        self._listener_lock = threading.RLock()

        # Version tracking
        self._version_counter = 0
        self._version_lock = threading.Lock()

        # File backend state
        self._file_dir: Optional[str] = None
        if backend == StorageBackend.FILE:
            self._file_dir = self.config.get(
                "directory", os.path.join(tempfile.gettempdir(), "maple_state")
            )
            os.makedirs(self._file_dir, exist_ok=True)

        # Database backend state
        self._db_path: Optional[str] = None
        self._db_lock = threading.RLock()
        if backend == StorageBackend.DATABASE:
            self._db_path = self.config.get(
                "database_path", os.path.join(tempfile.gettempdir(), "maple_state.db")
            )
            self._init_database()

        logger.info(
            f"StateStore initialized with {backend.value} backend, "
            f"{consistency.value} consistency"
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def get(self, key: str) -> Result[Optional[Any], Dict[str, Any]]:
        """Get a value from the state store."""
        try:
            if self.backend == StorageBackend.MEMORY:
                return self._memory_get(key)
            elif self.backend == StorageBackend.FILE:
                return self._file_get(key)
            elif self.backend == StorageBackend.REDIS:
                return self._redis_get(key)
            elif self.backend == StorageBackend.DATABASE:
                return self._database_get(key)
            else:
                return Result.err(
                    {
                        "errorType": "UNSUPPORTED_BACKEND",
                        "message": f"Backend {self.backend.value} not supported",
                    }
                )
        except Exception as e:
            return Result.err(
                {
                    "errorType": "STATE_GET_ERROR",
                    "message": f"Failed to get state for key {key}: {str(e)}",
                    "details": {"key": key},
                }
            )

    def set(
        self,
        key: str,
        value: Any,
        metadata: Optional[Dict[str, Any]] = None,
        expected_version: Optional[int] = None,
    ) -> Result[StateEntry, Dict[str, Any]]:
        """Set a value in the state store."""
        try:
            # SQLite allocates the committed version inside its write transaction.
            new_version = 0
            if self.backend != StorageBackend.DATABASE:
                with self._version_lock:
                    self._version_counter += 1
                    new_version = self._version_counter

            entry = StateEntry(
                key=key,
                value=value,
                version=new_version,
                timestamp=time.time(),
                metadata=metadata or {},
            )

            if self.backend == StorageBackend.MEMORY:
                result = self._memory_set(entry, expected_version)
            elif self.backend == StorageBackend.FILE:
                result = self._file_set(entry, expected_version)
            elif self.backend == StorageBackend.REDIS:
                result = self._redis_set(entry, expected_version)
            elif self.backend == StorageBackend.DATABASE:
                result = self._database_set(entry, expected_version)
            else:
                return Result.err(
                    {
                        "errorType": "UNSUPPORTED_BACKEND",
                        "message": f"Backend {self.backend.value} not supported",
                    }
                )

            if result.is_ok():
                self._notify_listeners(key, entry)

            return result

        except Exception as e:
            return Result.err(
                {
                    "errorType": "STATE_SET_ERROR",
                    "message": f"Failed to set state for key {key}: {str(e)}",
                    "details": {"key": key},
                }
            )

    def delete(
        self, key: str, expected_version: Optional[int] = None
    ) -> Result[bool, Dict[str, Any]]:
        """Delete a key from the state store."""
        try:
            if self.backend == StorageBackend.MEMORY:
                return self._memory_delete(key, expected_version)
            elif self.backend == StorageBackend.FILE:
                return self._file_delete(key, expected_version)
            elif self.backend == StorageBackend.REDIS:
                return self._redis_delete(key, expected_version)
            elif self.backend == StorageBackend.DATABASE:
                return self._database_delete(key, expected_version)
            else:
                return Result.err(
                    {
                        "errorType": "UNSUPPORTED_BACKEND",
                        "message": f"Backend {self.backend.value} not supported",
                    }
                )
        except Exception as e:
            return Result.err(
                {
                    "errorType": "STATE_DELETE_ERROR",
                    "message": f"Failed to delete state for key {key}: {str(e)}",
                    "details": {"key": key},
                }
            )

    def list_keys(
        self, prefix: Optional[str] = None
    ) -> Result[List[str], Dict[str, Any]]:
        """List all keys in the state store."""
        try:
            if self.backend == StorageBackend.MEMORY:
                return self._memory_list_keys(prefix)
            elif self.backend == StorageBackend.FILE:
                return self._file_list_keys(prefix)
            elif self.backend == StorageBackend.DATABASE:
                return self._database_list_keys(prefix)
            else:
                return Result.err(
                    {
                        "errorType": "NOT_IMPLEMENTED",
                        "message": (
                            "list_keys not implemented for "
                            f"{self.backend.value} backend"
                        ),
                    }
                )
        except Exception as e:
            return Result.err(
                {
                    "errorType": "STATE_LIST_ERROR",
                    "message": f"Failed to list keys: {str(e)}",
                }
            )

    def add_listener(self, listener: Callable[[str, StateEntry], None]) -> None:
        """Add a change listener."""
        with self._listener_lock:
            self._listeners.append(listener)

    def remove_listener(self, listener: Callable[[str, StateEntry], None]) -> None:
        """Remove a change listener."""
        with self._listener_lock:
            if listener in self._listeners:
                self._listeners.remove(listener)

    def _notify_listeners(self, key: str, entry: StateEntry) -> None:
        """Notify all listeners of a state change."""
        with self._listener_lock:
            listeners = self._listeners.copy()
        for listener in listeners:
            try:
                listener(key, entry)
            except Exception as e:
                logger.error(f"Error in state change listener: {e}")

    def get_statistics(self) -> Dict[str, Any]:
        """Get state store statistics."""
        stats = {
            "backend": self.backend.value,
            "consistency": self.consistency.value,
            "listeners_count": len(self._listeners),
        }

        if self.backend == StorageBackend.MEMORY:
            with self._memory_lock:
                stats.update(
                    {
                        "keys_count": len(self._memory_store),
                        "total_size_bytes": sum(
                            len(str(entry.value))
                            for entry in self._memory_store.values()
                        ),
                    }
                )
        elif self.backend == StorageBackend.FILE:
            if self._file_dir and os.path.isdir(self._file_dir):
                files = [f for f in os.listdir(self._file_dir) if f.endswith(".json")]
                stats["keys_count"] = len(files)
        elif self.backend == StorageBackend.DATABASE:
            with self._db_lock:
                try:
                    conn = sqlite3.connect(cast(str, self._db_path))
                    cursor = conn.execute("SELECT COUNT(*) FROM state_entries")
                    stats["keys_count"] = cursor.fetchone()[0]
                    conn.close()
                except Exception:
                    stats["keys_count"] = 0

        return stats

    # ------------------------------------------------------------------
    # Memory backend
    # ------------------------------------------------------------------

    def _memory_get(self, key: str) -> Result[Optional[Any], Dict[str, Any]]:
        with self._memory_lock:
            entry = self._memory_store.get(key)
            return Result.ok(entry.value if entry else None)

    def _memory_set(
        self, entry: StateEntry, expected_version: Optional[int]
    ) -> Result[StateEntry, Dict[str, Any]]:
        with self._memory_lock:
            if expected_version is not None:
                existing = self._memory_store.get(entry.key)
                if existing and existing.version != expected_version:
                    return Result.err(
                        {
                            "errorType": "VERSION_MISMATCH",
                            "message": (
                                f"Expected version {expected_version}, found "
                                f"{existing.version}"
                            ),
                            "details": {
                                "key": entry.key,
                                "expected_version": expected_version,
                                "current_version": existing.version,
                            },
                        }
                    )
            self._memory_store[entry.key] = entry
            return Result.ok(entry)

    def _memory_delete(
        self, key: str, expected_version: Optional[int]
    ) -> Result[bool, Dict[str, Any]]:
        with self._memory_lock:
            entry = self._memory_store.get(key)
            if not entry:
                return Result.ok(False)
            if expected_version is not None and entry.version != expected_version:
                return Result.err(
                    {
                        "errorType": "VERSION_MISMATCH",
                        "message": (
                            f"Expected version {expected_version}, found "
                            f"{entry.version}"
                        ),
                        "details": {
                            "key": key,
                            "expected_version": expected_version,
                            "current_version": entry.version,
                        },
                    }
                )
            del self._memory_store[key]
            return Result.ok(True)

    def _memory_list_keys(
        self, prefix: Optional[str]
    ) -> Result[List[str], Dict[str, Any]]:
        with self._memory_lock:
            keys = list(self._memory_store.keys())
            if prefix:
                keys = [k for k in keys if k.startswith(prefix)]
            return Result.ok(keys)

    # ------------------------------------------------------------------
    # File backend
    # ------------------------------------------------------------------

    @staticmethod
    def _sanitize_filename(key: str) -> str:
        """Convert a key to a safe filename."""
        return re.sub(r"[^a-zA-Z0-9_\-]", "_", key) + ".json"

    def _file_path_for(self, key: str) -> str:
        return os.path.join(cast(str, self._file_dir), self._sanitize_filename(key))

    def _file_get(self, key: str) -> Result[Optional[Any], Dict[str, Any]]:
        path = self._file_path_for(key)
        if not os.path.exists(path):
            return Result.ok(None)
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            entry = StateEntry.from_dict(data)
            return Result.ok(entry.value)
        except Exception as e:
            return Result.err(
                {
                    "errorType": "FILE_READ_ERROR",
                    "message": f"Failed to read state file for key {key}: {str(e)}",
                }
            )

    def _file_set(
        self, entry: StateEntry, expected_version: Optional[int]
    ) -> Result[StateEntry, Dict[str, Any]]:
        path = self._file_path_for(entry.key)

        # Check expected version
        if expected_version is not None and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                if existing["version"] != expected_version:
                    return Result.err(
                        {
                            "errorType": "VERSION_MISMATCH",
                            "message": (
                                f"Expected version {expected_version}, found "
                                f"{existing['version']}"
                            ),
                            "details": {
                                "key": entry.key,
                                "expected_version": expected_version,
                                "current_version": existing["version"],
                            },
                        }
                    )
            except Exception:
                pass  # file unreadable, proceed with write

        # Atomic write via temp file + rename
        tmp_fd, tmp_path = tempfile.mkstemp(dir=self._file_dir, suffix=".tmp")
        try:
            with os.fdopen(tmp_fd, "w", encoding="utf-8") as f:
                json.dump(entry.to_dict(), f, default=str)
            # On Windows os.rename fails if destination exists, so remove first
            if os.path.exists(path):
                os.remove(path)
            os.rename(tmp_path, path)
            return Result.ok(entry)
        except Exception as e:
            # Clean up temp file on failure
            try:
                os.unlink(tmp_path)
            except OSError:
                pass
            return Result.err(
                {
                    "errorType": "FILE_WRITE_ERROR",
                    "message": (
                        f"Failed to write state file for key {entry.key}: " f"{str(e)}"
                    ),
                }
            )

    def _file_delete(
        self, key: str, expected_version: Optional[int]
    ) -> Result[bool, Dict[str, Any]]:
        path = self._file_path_for(key)
        if not os.path.exists(path):
            return Result.ok(False)

        if expected_version is not None:
            try:
                with open(path, "r", encoding="utf-8") as f:
                    existing = json.load(f)
                if existing["version"] != expected_version:
                    return Result.err(
                        {
                            "errorType": "VERSION_MISMATCH",
                            "message": (
                                f"Expected version {expected_version}, found "
                                f"{existing['version']}"
                            ),
                            "details": {
                                "key": key,
                                "expected_version": expected_version,
                                "current_version": existing["version"],
                            },
                        }
                    )
            except Exception:
                pass

        try:
            os.remove(path)
            return Result.ok(True)
        except Exception as e:
            return Result.err(
                {
                    "errorType": "FILE_DELETE_ERROR",
                    "message": f"Failed to delete state file for key {key}: {str(e)}",
                }
            )

    def _file_list_keys(
        self, prefix: Optional[str]
    ) -> Result[List[str], Dict[str, Any]]:
        if not self._file_dir or not os.path.isdir(self._file_dir):
            return Result.ok([])

        keys = []
        for filename in os.listdir(self._file_dir):
            if not filename.endswith(".json"):
                continue
            try:
                with open(
                    os.path.join(cast(str, self._file_dir), filename),
                    "r",
                    encoding="utf-8",
                ) as f:
                    data = json.load(f)
                keys.append(data["key"])
            except Exception:
                continue

        if prefix:
            keys = [k for k in keys if k.startswith(prefix)]
        return Result.ok(keys)

    # ------------------------------------------------------------------
    # Redis backend (placeholder - requires external dependency)
    # ------------------------------------------------------------------

    def _redis_get(self, key: str) -> Result[Optional[Any], Dict[str, Any]]:
        return Result.err(
            {
                "errorType": "NOT_IMPLEMENTED",
                "message": (
                    "Redis backend requires the redis library. Install with: "
                    "pip install redis"
                ),
            }
        )

    def _redis_set(
        self, entry: StateEntry, expected_version: Optional[int]
    ) -> Result[StateEntry, Dict[str, Any]]:
        return Result.err(
            {
                "errorType": "NOT_IMPLEMENTED",
                "message": (
                    "Redis backend requires the redis library. Install with: "
                    "pip install redis"
                ),
            }
        )

    def _redis_delete(
        self, key: str, expected_version: Optional[int]
    ) -> Result[bool, Dict[str, Any]]:
        return Result.err(
            {
                "errorType": "NOT_IMPLEMENTED",
                "message": (
                    "Redis backend requires the redis library. Install with: "
                    "pip install redis"
                ),
            }
        )

    # ------------------------------------------------------------------
    # SQLite database backend
    # ------------------------------------------------------------------

    _ENTRIES = """CREATE TABLE state_entries (
        key TEXT PRIMARY KEY, value TEXT NOT NULL, version INTEGER NOT NULL,
        metadata TEXT NOT NULL DEFAULT '{}', updated_at REAL NOT NULL
    )"""
    _CLOCK = """CREATE TABLE maple_state_clock (
        id INTEGER PRIMARY KEY CHECK(id=1),
        revision INTEGER NOT NULL CHECK(typeof(revision)='integer' AND revision>=0)
    )"""

    _VERSION_INDEX = "CREATE INDEX state_revision ON state_entries(version)"

    @staticmethod
    def _check_clock(db: sqlite3.Connection) -> None:
        if not db.execute(
            "SELECT 1 FROM maple_state_clock WHERE id=1 "
            "AND typeof(revision)='integer' AND revision>= "
            "(SELECT coalesce(max(version),0) FROM state_entries)"
        ).fetchone():
            raise ValueError("invalid state clock")

    def _init_database(self) -> None:
        with self._db_lock, closing(
            sqlite3.connect(cast(str, self._db_path))
        ) as db, db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            # Do not adopt legacy write hooks into the new version protocol.
            if (
                version in (0, 1)
                and db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='trigger' LIMIT 1"
                ).fetchone()
            ):
                raise ValueError("unexpected trigger during state migration")
            if version == 0:
                schema(db, self._ENTRIES, create=True)
            elif version == 1:
                schema(db, self._ENTRIES, self._CLOCK, version=1)
            else:
                schema(db, self._ENTRIES, self._CLOCK, self._VERSION_INDEX, version=2)
            if db.execute(
                "SELECT 1 FROM state_entries WHERE key IS NULL OR "
                "typeof(version)!='integer' OR version<=0 LIMIT 1"
            ).fetchone():
                raise ValueError("invalid state version")
            if version == 0:
                db.execute(self._CLOCK)
                db.execute(
                    "INSERT INTO maple_state_clock "
                    "SELECT 1,coalesce(max(version),0) FROM state_entries"
                )
                db.execute("PRAGMA user_version=1")
            if version < 2:
                db.execute(self._VERSION_INDEX)
                db.execute("PRAGMA user_version=2")
            self._check_clock(db)

    @contextmanager
    def _database(self, *, write: bool = False) -> Iterator[sqlite3.Connection]:
        uri = Path(cast(str, self._db_path)).absolute().as_uri() + "?mode=rw"
        with self._db_lock, closing(sqlite3.connect(uri, uri=True)) as db, db:
            db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
            schema(db, self._ENTRIES, self._CLOCK, self._VERSION_INDEX, version=2)
            if write:
                self._check_clock(db)
            yield db

    def _database_get(self, key: str) -> Result[Optional[Any], Dict[str, Any]]:
        try:
            with self._database() as db:
                row = db.execute(
                    "SELECT value FROM state_entries WHERE key=?", (key,)
                ).fetchone()
                return Result.ok(None if row is None else json.loads(row[0]))
        except Exception:
            return Result.err(
                {"errorType": "DATABASE_READ_ERROR", "message": "State read failed."}
            )

    @staticmethod
    def _mismatch(key: str, expected: int, current: int) -> Dict[str, Any]:
        return {
            "errorType": "VERSION_MISMATCH",
            "message": f"Expected version {expected}, found {current}",
            "details": {
                "key": key,
                "expected_version": expected,
                "current_version": current,
            },
        }

    def _database_set(
        self, entry: StateEntry, expected_version: Optional[int]
    ) -> Result[StateEntry, Dict[str, Any]]:
        try:
            value = json.dumps(entry.value, default=str)
            metadata = json.dumps(entry.metadata, default=str)
            with self._database(write=True) as db:
                row = db.execute(
                    "SELECT version FROM state_entries WHERE key=?", (entry.key,)
                ).fetchone()
                current = row[0] if row else 0
                if expected_version is not None and current != expected_version:
                    return Result.err(
                        self._mismatch(entry.key, expected_version, current)
                    )
                if (
                    db.execute(
                        "UPDATE maple_state_clock SET revision=revision+1 "
                        "WHERE id=1 AND revision>=?",
                        (current,),
                    ).rowcount
                    != 1
                ):
                    raise ValueError
                entry.version = db.execute(
                    "SELECT revision FROM maple_state_clock WHERE id=1"
                ).fetchone()[0]
                changed = db.execute(
                    "INSERT INTO state_entries(key,value,version,metadata,updated_at) "
                    "VALUES(?,?,?,?,?) ON CONFLICT(key) DO UPDATE SET "
                    "value=excluded.value,version=excluded.version, "
                    "metadata=excluded.metadata,updated_at=excluded.updated_at",
                    (entry.key, value, entry.version, metadata, entry.timestamp),
                )
                if changed.rowcount != 1 or db.total_changes != 2:
                    raise ValueError
            return Result.ok(entry)
        except Exception:
            return Result.err(
                {"errorType": "DATABASE_WRITE_ERROR", "message": "State write failed."}
            )

    def _database_delete(
        self, key: str, expected_version: Optional[int]
    ) -> Result[bool, Dict[str, Any]]:
        try:
            with self._database(write=True) as db:
                row = db.execute(
                    "SELECT version FROM state_entries WHERE key=?", (key,)
                ).fetchone()
                if row is None:
                    return Result.ok(False)
                if expected_version is not None and row[0] != expected_version:
                    return Result.err(self._mismatch(key, expected_version, row[0]))
                if (
                    db.execute("DELETE FROM state_entries WHERE key=?", (key,)).rowcount
                    != 1
                    or db.total_changes != 1
                ):
                    raise ValueError
            return Result.ok(True)
        except Exception:
            return Result.err(
                {
                    "errorType": "DATABASE_DELETE_ERROR",
                    "message": "State delete failed.",
                }
            )

    def _database_list_keys(
        self, prefix: Optional[str]
    ) -> Result[List[str], Dict[str, Any]]:
        try:
            with self._database() as db:
                cursor = (
                    db.execute(
                        "SELECT key FROM state_entries WHERE key LIKE ?",
                        (prefix + "%",),
                    )
                    if prefix
                    else db.execute("SELECT key FROM state_entries")
                )
                return Result.ok([row[0] for row in cursor])
        except Exception:
            return Result.err(
                {"errorType": "DATABASE_LIST_ERROR", "message": "State list failed."}
            )
