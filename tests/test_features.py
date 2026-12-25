import os
import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pandas as pd
import pyodbc
import pytest
from pydantic import ValidationError

from generic_sqlserver_db_handler.config import load_config


def frame(ids, notes):
    return pd.DataFrame({"id": ids, "note": notes})


@pytest.mark.parametrize("auth, expected", [
    ("windows", "Trusted_Connection=yes"),
    ("aad_password", "ActiveDirectoryPassword"),
    ("aad_interactive", "ActiveDirectoryInteractive"),
    ("aad_sp", "ActiveDirectoryServicePrincipal"),
    ("aad_msi", "ActiveDirectoryMsi"),
])
def test_auth_strings(monkeypatch, auth, expected):
    for key, value in {"SERVER": "s", "AUTH": auth, "USER": "u", "PASSWORD": "p"}.items():
        monkeypatch.setenv(f"T_{key}", value)
    assert expected in load_config("T").conn_str()


def test_missing_password(monkeypatch):
    monkeypatch.setenv("T_SERVER", "s")
    monkeypatch.setenv("T_AUTH", "sql")
    with pytest.raises(ValidationError):
        load_config("T")


def test_update_only_existing(db, table):
    db.dml.insert(frame([1], ["a"]), table)
    assert db.dml.update(frame([1, 9], ["z", "y"]), table, ["id"]) == {"update": 1}
    assert db.query(f"SELECT note FROM dbo.{table}").note.tolist() == ["z"]


def test_duplicate_keys_rejected(db, table):
    with pytest.raises(ValueError):
        db.dml.upsert(frame([1, 1], ["a", "b"]), table, ["id"])


def test_failed_batch_rolls_back(db, table):
    with pytest.raises(pyodbc.Error):
        db.dml.insert(frame([1, 1], ["a", "b"]), table)
    assert db.query(f"SELECT COUNT(*) AS n FROM dbo.{table}").n[0] == 0


def test_concurrent(db):
    sql = "WAITFOR DELAY '00:00:01'; SELECT @@SPID AS spid"
    start = time.perf_counter()
    with ThreadPoolExecutor(3) as ex:
        spids = list(ex.map(lambda _: db.query(sql).spid[0], range(3)))
    assert len(set(spids)) == 3
    assert time.perf_counter() - start < 2.8


def test_schema(db):
    name = f"zz_{uuid4().hex[:8]}"
    db.ddl.create_schema(name)
    try:
        assert name in set(db.explore.schemas()["name"])
    finally:
        db.ddl.drop_schema(name)


@pytest.mark.skipif(not os.getenv("RUN_DB_ADMIN"), reason="needs admin rights")
def test_database(db):
    name = f"zz_{uuid4().hex[:8]}"
    db.ddl.create_database(name)
    try:
        assert name in set(db.explore.databases()["name"])
    finally:
        db.ddl.drop_database(name)


@pytest.mark.skipif(not os.getenv("BAK_PATH"), reason="set BAK_PATH (on the server)")
def test_backup(db):
    db.ddl.backup_database("Facebook_Meta", os.environ["BAK_PATH"])