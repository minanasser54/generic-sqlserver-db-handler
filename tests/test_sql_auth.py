import pytest
from pydantic import ValidationError

from generic_sqlserver_db_handler import DB


def test_sql_login():
    try:
        db = DB("SQL")
    except ValidationError:
        pytest.skip("SQL_* not set in .env")

    with db:
        row = db.query("SELECT SUSER_SNAME() AS who, DB_NAME() AS db").iloc[0]

    assert row.who == "DataEngineers_ReadOnly"  # change if you use another login
    assert row.db.lower() == "wdaccesscontrol"