import time
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import numpy as np
import pandas as pd

from generic_sqlserver_db_handler import DB


def test_multi_db_large():
    name = f"zz_big_{uuid4().hex[:8]}"
    n = 200_000
    df = pd.DataFrame({"id": np.arange(n), "val": np.random.rand(n)})

    with DB("DWH") as src, DB("TGT") as tgt:
        with ThreadPoolExecutor(2) as ex:
            names = list(ex.map(
                lambda db: db.query("SELECT DB_NAME() AS d").d[0].lower(), (src, tgt)
            ))
        assert names == ["facebook_meta", "tempdb"]

        tgt.ddl.create_table(name, {"id": "INT PRIMARY KEY", "val": "FLOAT"})
        try:
            start = time.perf_counter()
            tgt.dml.insert(df, name)
            print(f"insert: {time.perf_counter() - start:.1f}s")

            start = time.perf_counter()
            assert tgt.dml.upsert(df, name, ["id"]) == {"update": n, "insert": 0}
            print(f"upsert: {time.perf_counter() - start:.1f}s")

            chunks = tgt.query_chunks(f"SELECT * FROM dbo.{name}")
            assert sum(len(c) for c in chunks) == n
        finally:
            tgt.ddl.drop_table(name)