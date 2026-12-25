import logging

from generic_sqlserver_db_handler.logger import PACKAGE, get_logger


def test_logs_reach_host(caplog):
    with caplog.at_level(logging.INFO):
        get_logger(f"{PACKAGE}.x").info("hello")

    assert "hello" in caplog.text