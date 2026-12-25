from unittest.mock import MagicMock

import pytest

from generic_sqlserver_db_handler import pool


def test_reuse_and_rollback(monkeypatch):
    connect = MagicMock()
    monkeypatch.setattr(pool.pyodbc, "connect", connect)
    p = pool.ConnectionPool(MagicMock(), size=1)

    with p.connection() as first:
        pass
    with pytest.raises(RuntimeError), p.connection() as second:
        raise RuntimeError

    assert first is second
    assert connect.call_count == 1
    second.rollback.assert_called_once()