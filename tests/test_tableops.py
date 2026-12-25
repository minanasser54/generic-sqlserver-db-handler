import pandas as pd

from generic_sqlserver_db_handler import tableops as ops


def test_tableops(db, table, tmp_path):
    db.dml.insert(pd.DataFrame({"id": [1, 2, 3], "note": ["a", "a", None]}), table)
    t = ("dbo", table)

    assert ops.exists(db, *t)
    assert ops.count(db, *t) == 3
    assert len(ops.head(db, *t, 2)) == 2
    assert len(ops.sample(db, *t, 2)) == 2
    assert len(ops.distinct(db, *t, "note")) == 2
    assert [len(c) for c in ops.select_all(db, *t, 2)] == [2, 1]
    assert len(ops.select_where(db, *t, {"note": None})) == 1
    assert sum(len(c) for c in ops.select_since(db, *t, "id", 1)) == 2
    assert ops.max_value(db, *t, "id") == 3
    assert ops.null_counts(db, *t)["note"] == 1
    assert ops.duplicates(db, *t, ["note"]).n[0] == 2
    assert ops.export_csv(db, *t, str(tmp_path / "t.csv")) == 3
    assert ops.dedupe(db, *t, ["note"], "id") == 1
    assert ops.delete_where(db, *t, {"id": 2}) == 1

    copy = f"{table}_copy"
    ops.create_from_df(db, "dbo", copy, pd.DataFrame({"id": [10], "note": ["x"]}))
    try:
        ops.truncate(db, *t)
        assert ops.copy_to(db, "dbo", copy, db, target_table=table) == 1
    finally:
        ops.drop_if_exists(db, "dbo", copy)