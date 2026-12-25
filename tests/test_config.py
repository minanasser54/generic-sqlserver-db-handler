from generic_sqlserver_db_handler.config import load_config


def test_sql_auth(monkeypatch):
    monkeypatch.setenv("T_SERVER", "srv")
    monkeypatch.setenv("T_AUTH", "sql")
    monkeypatch.setenv("T_USER", "u")
    monkeypatch.setenv("T_PASSWORD", "p;w}d")

    assert "PWD={p;w}}d}" in load_config("T").conn_str()