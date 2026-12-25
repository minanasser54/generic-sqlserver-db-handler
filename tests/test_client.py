from generic_sqlserver_db_handler import DB


def test_live_client():
    with DB("DWH") as db:
        assert not db.explore.tables().empty
        assert db.query("SELECT 1 AS x").x[0] == 1