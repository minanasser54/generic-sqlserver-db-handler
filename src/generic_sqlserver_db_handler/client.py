from functools import partial

from . import ddl, dml, explore
from . import query as q
from .config import load_config
from .pool import ConnectionPool


class _Bound:
    """Calls a module's functions with the pool already filled in."""

    def __init__(self, module, pool):
        self._module, self._pool = module, pool

    def __getattr__(self, name):
        return partial(getattr(self._module, name), self._pool)


class DB:
    def __init__(self, name: str = "DB", size: int = 5):
        self.pool = ConnectionPool(load_config(name), size)
        self.ddl = _Bound(ddl, self.pool)
        self.dml = _Bound(dml, self.pool)
        self.explore = _Bound(explore, self.pool)

    def query(self, sql: str, params: tuple = ()):
        return q.query(self.pool, sql, params)

    def execute(self, sql: str, params: tuple = ()) -> int:
        return q.execute(self.pool, sql, params)
    
    def query_chunks(self, sql: str, params: tuple = (), size: int = 50_000):
        return q.query_chunks(self.pool, sql, params, size)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.pool.close()