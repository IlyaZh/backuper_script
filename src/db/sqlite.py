import os
import sqlite3
from typing import Optional
from urllib.parse import quote

from .base import DatabaseDumper


class SQLiteDumper(DatabaseDumper):
    """Creates consistent online backups of SQLite databases (including WAL mode)."""

    def _resolve_source_path(self) -> str:
        db_path = self._config.db_path or ""
        if os.path.isabs(db_path):
            return db_path
        return os.path.join(self._mount_root, db_path.lstrip("./"))

    def _connect_source(self, source_path: str) -> sqlite3.Connection:
        encoded_path = quote(source_path, safe="/")
        try:
            return sqlite3.connect(
                f"file:{encoded_path}?mode=ro",
                uri=True,
                timeout=30.0,
            )
        except sqlite3.OperationalError as e:
            if "readonly database" not in str(e).lower():
                raise

            # On a :ro mount when the app is stopped (no -shm file), SQLite cannot
            # create -shm for WAL mode. If -wal is absent or empty, all committed
            # data is already in the main DB file and immutable=1 is safe.
            wal_path = f"{source_path}-wal"
            if not os.path.exists(wal_path) or os.path.getsize(wal_path) == 0:
                return sqlite3.connect(
                    f"file:{encoded_path}?immutable=1",
                    uri=True,
                    timeout=30.0,
                )

            raise sqlite3.OperationalError(
                f"Cannot open WAL-mode SQLite database '{source_path}' on a read-only "
                "filesystem while a non-empty -wal file exists without -shm. "
                "Mount the directory as read-write (remove ':ro')."
            ) from e

    def create_dump(self) -> Optional[str]:
        if not self._config.enabled:
            return None

        source_path = self._resolve_source_path()
        if not os.path.exists(source_path):
            raise FileNotFoundError(f"SQLite database not found: {source_path}")

        print(f"SQLite: Creating backup of {source_path}...")
        os.makedirs(self._temp_dir, exist_ok=True)

        dump_filename = self._config.dump_filename or os.path.basename(source_path)
        dump_file = os.path.join(self._temp_dir, dump_filename)

        src_conn: sqlite3.Connection | None = None
        dst_conn: sqlite3.Connection | None = None
        try:
            src_conn = self._connect_source(source_path)
            dst_conn = sqlite3.connect(dump_file)
            src_conn.backup(dst_conn)
            print(f"SQLite: Backup created at {dump_file}")
            return dump_file
        except Exception as e:
            print(f"SQLite Error: {e}")
            if os.path.exists(dump_file):
                os.remove(dump_file)
            raise
        finally:
            if dst_conn is not None:
                dst_conn.close()
            if src_conn is not None:
                src_conn.close()
