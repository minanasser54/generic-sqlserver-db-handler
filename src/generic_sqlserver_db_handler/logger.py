import logging

PACKAGE = __name__.rsplit(".", 1)[0]
logging.getLogger(PACKAGE).addHandler(logging.NullHandler())


def get_logger(name: str) -> logging.Logger:
    return logging.getLogger(name)


def enable_logging(level: int = logging.INFO) -> None:
    """Optional, for standalone scripts only."""
    log = logging.getLogger(PACKAGE)
    log.setLevel(level)
    if not any(type(h) is logging.StreamHandler for h in log.handlers):
        handler = logging.StreamHandler()
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
        )
        log.addHandler(handler)