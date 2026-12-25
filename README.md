# generic-sqlserver-db-handler

A small SQL Server helper for everyday ETL work: connect, query into pandas, batch load, upsert and explore. It is not an ORM.

## Contents
- [Requirements](#requirements)
- [Install](#install)
- [Configuration](#configuration)
- [Quick start](#quick-start)
- [Query](#query)
- [Load data](#load-data)
- [Explore](#explore)
- [Table operations](#table-operations)
- [Errors](#errors)
- [Examples](#examples)
- [Manage objects](#manage-objects)
- [Multiple and concurrent connections](#multiple-and-concurrent-connections)
- [Logging](#logging)
- [Project layout](#project-layout)
- [Testing](#testing)
- [Limits](#limits)
- [Troubleshooting](#troubleshooting)

## Requirements
- Python 3.12+
- [uv](https://docs.astral.sh/uv/)
- ODBC Driver 18 for SQL Server

## Install
```bash
uv add git+https://github.com/minanasser54/generic-sqlserver-db-handler.git
```
For local development of the library:
```bash
uv add --editable ../generic-sqlserver-db-handler
```

## Configuration
Put a `.env` file in the folder you run your script from. **Never commit it.**

Each connection has a prefix. `DB("DWH")` reads the `DWH_*` variables, and `DB()` reads `DB_*`. Environment variables override `.env`.

| Variable | Default | Meaning |
|---|---|---|
| `_SERVER` | required | Host, `host,port` or `host\instance` |
| `_DATABASE` | `master` | Database name |
| `_AUTH` | `sql` | Authentication type (below) |
| `_USER` | | Login, or client id for a service principal |
| `_PASSWORD` | | Password, or client secret |
| `_DRIVER` | `ODBC Driver 18 for SQL Server` | ODBC driver |
| `_ENCRYPT` | `true` | Encrypt the connection |
| `_TRUST_CERT` | `false` | Skip certificate check (dev servers only) |
| `_TIMEOUT` | `30` | Login timeout in seconds |

| `_AUTH` | Needs |
|---|---|
| `sql` | user, password |
| `windows` | nothing (uses your Windows account) |
| `aad_password` | user, password |
| `aad_interactive` | user (optional) |
| `aad_sp` | user = client id, password = secret |
| `aad_msi` | nothing (user = client id for a user-assigned identity) |

```ini
DWH_SERVER=myserver
DWH_DATABASE=mydb
DWH_AUTH=windows

SRC_SERVER=otherserver,1433
SRC_DATABASE=sales
SRC_AUTH=sql
SRC_USER=etl_user
SRC_PASSWORD='change_me'
```

## Quick start
```python
from generic_sqlserver_db_handler import DB

with DB("DWH") as db:
    df = db.query("SELECT TOP 10 * FROM sys.objects")
    print(df)
```

## Query
```python
df = db.query("SELECT * FROM dbo.orders WHERE country = ?", ("EG",))
n = db.execute("UPDATE dbo.orders SET done = 1 WHERE id = ?", (5,))
```
- Pass values as `?` parameters, never with f-strings.
- `query` returns the first result set as a DataFrame.
- `execute` returns the first row count.
- Each call is its own transaction.

For large results, read in chunks (single `SELECT` only):
```python
for chunk in db.query_chunks("SELECT * FROM dbo.big_table", size=50_000):
    process(chunk)
```
The connection stays busy until the loop ends.

## Load data
DataFrame column names must match the table columns.

```python
db.dml.insert(df, "orders", schema="stg")            # returns row count
db.dml.upsert(df, "orders", ["id"], schema="stg")    # {"update": n, "insert": n}
db.dml.update(df, "orders", ["id"], schema="stg")    # {"update": n}
db.dml.delete(df[["id"]], "orders", ["id"])          # {"delete": n}
```
- `schema` defaults to `dbo`.
- Rows are sent in batches: `batch_size=10_000` by default, adjustable on all four calls.
- Batches share one transaction. For many millions of rows, load in separate calls to limit log growth and locking.
- Keys must be non-null and unique within the DataFrame.
- Each call commits fully or rolls back fully.
- `update` and `upsert` overwrite every non-key column in the DataFrame, including with nulls.

## Explore
```python
db.explore.databases()
db.explore.schemas()
db.explore.tables()            # or tables("stg")
db.explore.columns("orders", "stg")
```

## Table operations
Shortcuts that take `(db, schema, table, ...)`. Note the order: `db.dml` and `db.ddl` take `table` first.

```python
from generic_sqlserver_db_handler import DB, tableops as ops

with DB("DWH") as db:
    for chunk in ops.select_all(db, "stg", "orders", batch_size=50_000):
        ...
    ops.select_where(db, "stg", "orders", {"country": "EG", "deleted_at": None})
```

| Function | Does |
|---|---|
| `select_all(…, batch_size, columns)` | All rows, in chunks |
| `select_where(…, filters, columns)` | Rows matching all filters; `None` means `IS NULL` |
| `select_since(…, column, value)` | Rows above a watermark, in chunks |
| `head(…, n)`, `sample(…, n)` | First or random rows |
| `distinct(…, column)` | Distinct values |
| `exists`, `count`, `max_value(…, column)` | Quick checks |
| `null_counts` | Nulls per column (table must have rows) |
| `duplicates(…, keys)` | Keys that repeat |
| `table_sizes(db, schema)` | Approximate row counts; needs `VIEW DATABASE STATE` |
| `create_from_df(…, df)` | Create a table from a DataFrame and load it |
| `delete_where(…, filters)` | **Deletes** matching rows |
| `dedupe(…, keys, order_by)` | **Deletes** duplicates, keeping the highest `order_by` |
| `truncate`, `drop_if_exists` | **Removes** all rows, or the table |
| `copy_to(source, schema, table, target, …)` | Appends into an existing table, across databases |
| `export_csv(…, path)` | Writes a CSV file |

`copy_to` commits per batch, so a failure leaves a partial copy.

## Errors
Invalid keys in `upsert`, `update` or `delete` raise `KeyValidationError` (a `ValueError`) showing the offending rows.

```python
from generic_sqlserver_db_handler import KeyValidationError

try:
    db.dml.upsert(df, "orders", ["id"])
except KeyValidationError as error:
    print(error)
    df = df.drop_duplicates(subset=["id"], keep="last")
```
Database errors are raised as `pyodbc.Error`.

## Examples
Run from the repo root:
```bash
uv run examples/01_explore.py
uv run examples/02_upsert.py
uv run examples/03_chunked_copy.py
```

## Manage objects
```python
db.ddl.create_database("demo")
db.ddl.create_schema("stg")
db.ddl.create_table("orders", {"id": "INT PRIMARY KEY", "note": "NVARCHAR(50)"}, schema="stg")
db.ddl.add_column("orders", "amount", "FLOAT NULL", schema="stg")
db.ddl.drop_column("orders", "note", schema="stg")
db.ddl.clone_table("orders", "orders_copy", schema="stg")              # with data
db.ddl.clone_table("orders", "orders_empty", schema="stg", data=False) # columns only
db.ddl.backup_database("demo", r"D:\backups\demo.bak")

db.ddl.drop_table("orders_copy", schema="stg")
db.ddl.drop_table("orders_empty", schema="stg")
db.ddl.drop_table("orders", schema="stg")
db.ddl.drop_schema("stg")
db.ddl.drop_database("demo")
```
- **Drops are immediate, with no confirmation.**
- Column types are raw SQL, so never build them from user input.
- The backup path is on the SQL Server machine, and an existing file is overwritten.

## Multiple and concurrent connections
```python
from concurrent.futures import ThreadPoolExecutor

with DB("SRC") as src, DB("DWH", size=8) as dwh:
    df = src.query("SELECT * FROM dbo.customers")
    dwh.dml.upsert(df, "customers", ["id"], schema="stg")

    with ThreadPoolExecutor(8) as ex:
        results = list(ex.map(dwh.explore.columns, ["customers", "orders"], ["stg", "stg"]))
```
`size` caps the connections in use at once. Extra threads wait.

## Logging
The library only emits logs; your project decides where they go.
```python
import logging
logging.basicConfig(level=logging.INFO)   # inside your project
```
For a quick standalone script:
```python
from generic_sqlserver_db_handler import enable_logging
enable_logging()
```
Use `DEBUG` to see query text. Use one of the two options, not both, or lines appear twice.

## Project layout
| File | Role |
|---|---|
| `client.py` | `DB` entry point |
| `config.py` | Settings and authentication |
| `pool.py` | Connection pool |
| `query.py` | Queries to DataFrames |
| `dml.py` | Batch insert, update, delete, upsert |
| `ddl.py` | Create, modify, drop, clone, backup |
| `explore.py` | Metadata exploration |
| `tableops.py` | Table shortcuts |
| `exceptions.py` | Library errors |
| `logger.py` | Logging |

## Testing
```bash
uv run pytest -v
```
Live tests need a `DWH_*` block in `.env` and rights to create tables and schemas. Use a dev database only.

`tests/test_multi_large.py` also needs `TGT_*` (pointing at `tempdb`) and loads 200,000 rows into the `DWH` database. `tests/test_sql_auth.py` needs `SQL_*` and is skipped without it.

Optional: set `RUN_DB_ADMIN=1` to test database create/drop, and `BAK_PATH` to test backup.

## Limits
- `clone_table` copies columns and data, not indexes or constraints.
- `insert` and `upsert` don't set `IDENTITY_INSERT`, so leave identity columns out when inserting.
- `query` loads the whole result into memory; use `query_chunks` for large ones.
- The DataFrame you load must already fit in memory.

## Troubleshooting
| Error | Check |
|---|---|
| Data source name not found | Driver 18 is installed and `_DRIVER` matches |
| Certificate chain not trusted | Install a trusted certificate, or `_TRUST_CERT=true` on dev |
| CREATE TABLE permission denied | Your account lacks that right in the target database |
| Login failed | `_AUTH`, user, password, database access |
| `server` field required | `.env` is in the run folder and the prefix matches |