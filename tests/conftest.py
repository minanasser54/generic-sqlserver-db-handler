from uuid import uuid4

import pytest

from generic_sqlserver_db_handler import DB


@pytest.fixture
def db():
    with DB("DWH") as client:
        yield client


@pytest.fixture
def table(db):
    name = f"zz_test_{uuid4().hex[:8]}"
    db.ddl.create_table(name, {"id": "INT PRIMARY KEY", "note": "NVARCHAR(50) NULL"})
    yield name
    db.ddl.drop_table(name)