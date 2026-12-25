from contextlib import contextmanager
from queue import Empty, LifoQueue
from threading import BoundedSemaphore

import pyodbc

from .config import DBConfig
from .logger import get_logger

log = get_logger(__name__)


class ConnectionPool:
    def __init__(self, config: DBConfig, size: int = 5):
        self.config = config
        self._idle: LifoQueue = LifoQueue()
        self._slots = BoundedSemaphore(size)

    def _connect(self):
        log.debug("connecting to %s/%s", self.config.server, self.config.database)
        return pyodbc.connect(self.config.conn_str(), timeout=self.config.timeout)

    def _acquire(self):
        try:
            conn = self._idle.get_nowait()
        except Empty:
            return self._connect()
        try:
            conn.cursor().execute("SELECT 1").close()
            return conn
        except pyodbc.Error:
            conn.close()
            return self._connect()

    @contextmanager
    def connection(self):
        """Commits on success, rolls back on error."""
        with self._slots:
            conn = self._acquire()
            try:
                yield conn
                conn.commit()
            except BaseException:
                try:
                    conn.rollback()
                except pyodbc.Error:
                    conn.close()
                    conn = None
                raise
            finally:
                if conn is not None:
                    self._idle.put(conn)

    def close(self):
        """Closes idle connections."""
        while not self._idle.empty():
            self._idle.get_nowait().close()